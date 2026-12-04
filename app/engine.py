"""방구석 잡동사니 연금술사 - 결정론적 계산 엔진.

LLM은 품목을 뽑아 넘기기만 하고, 수수료 조회·무상수거 판정·세액공제 계산·정산표는
모두 이 모듈이 같은 입력에 같은 출력으로 계산한다.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "data" / "fees.json").read_text(encoding="utf-8"))
REGIONS: dict = DATA["regions"]

# ---------------------------------------------------------------- 지역
SIDO_ALIAS = {
    "서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시",
    "광주": "전남광주통합특별시", "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시",
    "경기": "경기도", "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도",
    "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도", "경남": "경상남도",
    "제주": "제주특별자치도",
}


def resolve_region(region: str | None) -> dict:
    """'서울 관악구', '관악구', '부산광역시 해운대구' 등을 표준데이터 지역 키로 맞춘다."""
    if not region or not region.strip():
        return {"status": "missing", "message": "거주 시·군·구가 입력되지 않았습니다."}
    text = re.sub(r"\s+", " ", region.strip())
    sido = None
    for short, full in SIDO_ALIAS.items():
        if full in text or text.startswith(short):
            sido = full
            break
    tokens = re.findall(r"[가-힣]+(?:시|군|구)", text)
    cands = []
    for key in REGIONS:
        k_sido, k_sgg = key.split("|")
        if sido and k_sido != sido:
            continue
        for t in tokens:
            if t == k_sido:
                continue
            if t == k_sgg or k_sgg.endswith(t) or t in k_sgg.split(" "):
                cands.append(key)
                break
    cands = sorted(set(cands))
    if len(cands) == 1:
        s, g = cands[0].split("|")
        return {"status": "ok", "key": cands[0], "sido": s, "sigungu": g,
                "basis_date": REGIONS[cands[0]]["basis_date"]}
    if len(cands) > 1:
        return {"status": "ambiguous", "candidates": [c.replace("|", " ") for c in cands],
                "message": "같은 이름의 시·군·구가 여러 곳입니다. 시·도를 함께 적어 주세요."}
    same_sido = sorted(k.split("|")[1] for k in REGIONS if sido and k.startswith(sido + "|"))
    return {"status": "not_covered", "input": region, "sido": sido,
            "covered_in_same_sido": same_sido,
            "message": "이 지역은 공공데이터포털 표준데이터(2026-12-04 내려받기본)에 수수료가 등록되어 있지 않습니다. "
                       "해당 시·군·구청 대형폐기물 배출 신고 페이지에서 수수료를 확인해야 합니다."}


# ---------------------------------------------------------------- 품목 사전
# category: appliance(가전) / furniture / clothing / book / misc
# epickup: single(대형·중형, 1개부터) / multi(중소형, 5개 이상) / tiny(초소형, 함께만) / none
# 크기 구분은 15990903.or.kr 이용안내의 크기·무게 기준에 맞춘 '대표 제품' 추정이다.
ITEMS = [
    # name, aliases, category, epickup, fee_keywords, donate_unit_value(정상품 보수 추정, 원)
    ("냉장고", ["김치냉장고", "냉장고"], "appliance", "single", ["냉장고"], 0),
    ("세탁기", ["세탁기", "드럼세탁기", "통돌이"], "appliance", "single", ["세탁기"], 0),
    ("에어컨", ["에어컨"], "appliance", "single", ["에어컨"], 0),
    ("TV(31인치 이상)", ["tv", "티비", "텔레비전"], "appliance", "single", ["tv", "텔레비전", "티브이"], 0),
    ("건조기", ["건조기"], "appliance", "single", ["건조기"], 0),
    ("식기세척기", ["식기세척기"], "appliance", "single", ["식기세척기"], 0),
    ("안마의자", ["안마의자"], "appliance", "single", ["안마의자"], 0),
    ("공기청정기", ["공기청정기"], "appliance", "multi", ["공기청정기"], 0),
    ("전자레인지", ["전자레인지", "레인지"], "appliance", "multi", ["전자레인지"], 5000),
    ("선풍기", ["선풍기"], "appliance", "multi", ["선풍기"], 3000),
    ("토스터기", ["토스터", "토스트기"], "appliance", "multi", ["토스터"], 3000),
    ("가습기", ["가습기"], "appliance", "multi", ["가습기"], 0),
    ("전기밥솥", ["전기밥솥", "밥솥"], "appliance", "multi", ["밥솥"], 5000),
    ("청소기", ["청소기"], "appliance", "multi", ["청소기"], 0),
    ("전기포트", ["전기포트", "커피포트", "주전자"], "appliance", "multi", ["포트"], 2000),
    ("모니터", ["모니터"], "appliance", "multi", ["모니터"], 5000),
    ("컴퓨터 본체", ["컴퓨터", "본체", "데스크탑"], "appliance", "multi", ["컴퓨터"], 0),
    ("프린터", ["프린터", "복합기"], "appliance", "multi", ["프린터"], 0),
    ("오디오", ["오디오", "스피커"], "appliance", "multi", ["오디오"], 0),
    ("드라이기", ["드라이기", "헤어드라이어", "드라이어"], "appliance", "tiny", ["드라이"], 2000),
    ("휴대폰", ["휴대폰", "핸드폰", "스마트폰"], "appliance", "tiny", [], 0),
    ("전동칫솔·면도기", ["전동칫솔", "면도기"], "appliance", "tiny", [], 0),
    ("소파", ["소파", "쇼파"], "furniture", "none", ["소파"], 0),
    ("침대", ["침대", "매트리스"], "furniture", "none", ["침대"], 0),
    ("장롱", ["장롱", "옷장"], "furniture", "none", ["장롱"], 0),
    ("책상", ["책상"], "furniture", "none", ["책상"], 0),
    ("의자", ["의자"], "furniture", "none", ["의자"], 0),
    ("책장", ["책장"], "furniture", "none", ["책장"], 0),
    ("식탁", ["식탁"], "furniture", "none", ["식탁"], 0),
    ("서랍장", ["서랍장"], "furniture", "none", ["서랍장"], 0),
    ("패딩·코트(외투)", ["패딩", "코트", "점퍼", "외투", "겨울옷"], "clothing", "none", [], 10000),
    ("의류", ["옷", "의류", "티셔츠", "바지", "셔츠", "니트", "청바지", "치마", "원피스"], "clothing", "none", [], 3000),
    ("신발", ["신발", "운동화", "구두"], "clothing", "none", [], 3000),
    ("가방", ["가방", "백팩"], "clothing", "none", [], 5000),
    ("만화책·수험서", ["만화책", "만화", "수험서", "문제집", "참고서", "교과서", "전공서적"], "book", "none", [], 0),
    ("도서", ["책", "도서", "소설", "단행본"], "book", "none", [], 1000),
    ("장난감", ["장난감", "인형"], "misc", "none", [], 2000),
    ("주방용품", ["그릇", "냄비", "프라이팬", "컵", "식기"], "misc", "none", [], 1000),
]
NOT_DONATABLE_CATEGORIES = {"furniture"}
BIG_APPLIANCE_NO_DONATE = True  # 굿윌스토어: 중대형 가전·작동 안 되는 제품 기증 불가


def classify(name: str) -> dict:
    n = name.replace(" ", "").lower()
    best = None
    for canon, aliases, cat, ep, fee_kw, val in ITEMS:
        for a in aliases:
            if a.replace(" ", "").lower() in n:
                if best is None or len(a) > best[1]:
                    best = ((canon, cat, ep, fee_kw, val), len(a))
    if best is None:
        return {"canonical": name, "category": "unknown", "epickup": "none", "fee_keywords": [name], "unit_value": 0}
    canon, cat, ep, fee_kw, val = best[0]
    return {"canonical": canon, "category": cat, "epickup": ep, "fee_keywords": fee_kw, "unit_value": val}


# ---------------------------------------------------------------- 1. 수수료 조회
API_URL = "https://api.data.go.kr/openapi/tn_pubr_public_lar_was_fee_api"


def _live_rows(sido: str, sgg: str) -> list | None:
    """DATA_GO_KR_KEY 가 설정돼 있으면 공공데이터포털 API를 먼저 시도한다. 실패하면 None(캐시 사용)."""
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        return None
    try:
        q = urllib.parse.urlencode({"serviceKey": key, "pageNo": 1, "numOfRows": 1000, "type": "json",
                                    "ctpvNm": sido, "sggNm": sgg})
        with urllib.request.urlopen(f"{API_URL}?{q}", timeout=4) as r:
            body = json.loads(r.read().decode("utf-8"))
        items = body["response"]["body"]["items"]
        rows = []
        for it in items:
            rows.append([it.get("larWasNm", ""), it.get("larWasSeNm", ""), it.get("larWasSpcfct", ""),
                         int(float(it.get("fee") or 0)), it.get("paidFreeYn", "")])
        return rows or None
    except Exception:
        return None


SPECIAL_VARIANTS = ["유아", "어린이", "돌", "흙", "스툴", "리클라이너", "카우치", "안마", "전동"]
SEAT_WIDTH_CM = {1: 100, 2: 150, 3: 200}


def lookup_fee_rows(region_key: str, item_name: str, size_hint: str = "") -> dict:
    sido, sgg = region_key.split("|")
    live = _live_rows(sido, sgg)
    rows = live if live else REGIONS[region_key]["rows"]
    source = "공공데이터포털 API(실시간)" if live else "내장 캐시(표준데이터 2026-12-04 내려받기본)"
    c = classify(item_name)
    kws = [k.lower() for k in (c["fee_keywords"] or [item_name])]
    matches = [r for r in rows if r[3] is not None and any(k in r[0].replace(" ", "").lower() for k in kws)]
    if not matches:
        return {"item": item_name, "canonical": c["canonical"], "found": False, "source": source}
    hint = (size_hint or "").replace(" ", "")
    asked = (item_name + hint).replace(" ", "")
    # 유아용·돌흙·스툴 같은 특수 품목 행은 사용자가 그 말을 했을 때만 후보로 둔다.
    pool = [r for r in matches
            if not any(q in r[0] + re.sub(r"\([^()]*별도\)", "", r[2]) and q not in asked
                       for q in SPECIAL_VARIANTS)] or matches
    named = [q for q in SPECIAL_VARIANTS if q in asked]
    pool = [r for r in pool if any(q in r[0] + re.sub(r"\([^()]*별도\)", "", r[2]) for q in named)] or pool
    picked, rule = None, "규격 미지정 시 최저 수수료 적용(보수적)"
    if hint:
        for r in pool:
            if hint in r[2].replace(" ", ""):
                picked, rule = r, "입력 규격과 일치하는 항목 적용"
                break
    if picked is None:
        m = re.search(r"(\d)인용", asked)
        widths = [(int(w.group(1)), r) for r in pool if (w := re.search(r"너비(\d+)", r[2].replace(" ", "")))]
        if m and widths:
            est = SEAT_WIDTH_CM.get(int(m.group(1)), 100 * int(m.group(1)))
            fit = sorted((w, r) for w, r in widths if w >= est) or sorted(widths, reverse=True)
            picked = fit[0][1]
            rule = f"너비 미입력: {m.group(1)}인용을 너비 약 {est}cm로 가정해 해당 구간 적용(실제 너비로 확인 필요)"
    paid = [r for r in pool if r[3] and r[3] > 0]
    fees = sorted({r[3] for r in paid}) or [0]
    if picked is None:
        # 규격을 모르면 '가장 흔한 가정용 규격'을 알 수 없으므로 최저가를 기준(보수적: 절감액 과장 방지)으로 쓴다.
        picked = min(paid, key=lambda r: (r[3], r[2])) if paid else pool[0]
    return {
        "item": item_name, "canonical": c["canonical"], "found": True, "source": source,
        "applied": {"name": picked[0], "spec": picked[2], "fee": picked[3], "paid": picked[4]},
        "fee_min": fees[0], "fee_max": fees[-1],
        "options": [{"name": r[0], "spec": r[2], "fee": r[3]} for r in pool[:12]],
        "rule": rule,
    }


# ---------------------------------------------------------------- 2. 폐가전 무상방문수거
EPICKUP_SOURCE = "https://www.15990903.or.kr/portal/cnts/userGuide.do"


def epickup_check(items: list[dict]) -> dict:
    singles, multis, tinies = [], [], []
    for it in items:
        c = classify(it["name"])
        if c["category"] != "appliance":
            continue
        q = int(it.get("qty", 1) or 1)
        rec = {"name": it["name"], "qty": q}
        {"single": singles, "multi": multis, "tiny": tinies}[c["epickup"]].append(rec)
    n_single = sum(r["qty"] for r in singles)
    n_multi = sum(r["qty"] for r in multis)
    free, pending, notes = [], [], []
    free += singles
    if n_multi >= 5:
        free += multis
    elif n_multi > 0:
        pending += multis
        notes.append(f"중소형 가전이 {n_multi}개라 '다량 품목 5개 이상' 기준에 {5 - n_multi}개 모자랍니다. "
                     f"집에 안 쓰는 소형가전 {5 - n_multi}개를 더 모으면 함께 무상 방문수거를 예약할 수 있습니다.")
        if n_single > 0:
            notes.append("대형 가전과 함께 5개 미만 중소형을 수거하는지는 공식 안내에 적혀 있지 않습니다. "
                         "예약 때 1599-0903에 확인하고, 이 정산표에서는 보수적으로 무상에 넣지 않았습니다.")
    if tinies:
        if n_single > 0 or n_multi >= 5:
            free += tinies
            notes.append("초소형 품목은 '단일·다량 품목과 함께' 수거됩니다(공식 이용안내).")
        else:
            pending += tinies
            notes.append("초소형 품목(드라이기 등)은 단독으로는 방문수거 대상이 아닙니다. 단일·다량 품목과 함께 내거나 "
                         "주민센터 소형폐가전 수거함 등 지자체 배출 방법을 이용하세요.")
    return {
        "free_pickup": free, "not_free_yet": pending,
        "eligible": bool(free), "large_count": n_single, "small_count": n_multi,
        "need_more_small": max(0, 5 - n_multi) if 0 < n_multi < 5 else 0,
        "notes": notes,
        "how_to_apply": "www.15990903.or.kr 또는 1599-0903(평일 08~18시). 에어컨·벽걸이TV 등은 철거된 상태여야 하며, 집안 수거 시 거주자 동행 필요.",
        "source": EPICKUP_SOURCE,
    }


# ---------------------------------------------------------------- 3. 기부 세액공제
def credit_for(amount: int) -> int:
    """소득세법 제59조의4제4항: 1천만원 이하 15%, 초과분 30% (2026년 지급분)."""
    if amount <= 10_000_000:
        return amount * 15 // 100
    return 1_500_000 + (amount - 10_000_000) * 30 // 100


def donation_estimate(items: list[dict]) -> dict:
    rows, total = [], 0
    for it in items:
        c = classify(it["name"])
        q = int(it.get("qty", 1) or 1)
        cond = (it.get("condition") or "모름").strip()
        broken = any(w in cond for w in ["고장", "파손", "안 됨", "안됨", "망가", "작동 안"]) or \
            any(w in it["name"] for w in ["고장", "망가진"])
        reason = None
        if c["category"] in NOT_DONATABLE_CATEGORIES:
            reason = "가구는 기부처 대부분이 받지 않음(굿윌스토어: 대형가구 기증 어려움)"
        elif c["category"] == "appliance" and c["epickup"] == "single":
            reason = "중대형 가전은 기증 불가(굿윌스토어 기준)"
        elif broken:
            reason = "고장·파손 물품은 기증 불가"
        elif c["canonical"] in ("가습기", "청소기", "공기청정기"):
            reason = "사용한 위생가전은 기부 불가(아름다운가게 기부 안내)"
        elif c["canonical"] == "만화책·수험서":
            reason = "만화책·수험서·교과서는 기부 불가(아름다운가게 기부 안내)"
        elif c["unit_value"] <= 0:
            reason = "기부 가치 추정 기준 없음"
        elif cond == "모름" and c["category"] == "appliance":
            reason = "작동 여부를 몰라 기부 대상에서 뺌(작동하면 기부 가능)"
        if reason:
            rows.append({"name": it["name"], "qty": q, "donatable": False, "reason": reason})
            continue
        v = c["unit_value"] * q
        total += v
        rows.append({"name": it["name"], "qty": q, "donatable": True, "unit_value": c["unit_value"], "value": v})
    return {
        "items": rows, "donation_value": total, "tax_credit": credit_for(total),
        "rate_rule": "소득세법 제59조의4제4항: 기부금 1천만원 이하 15%, 초과분 30% (2024년 한시 40% 구간은 2026년에 없음)",
        "limit_rule": "일반기부금은 소득금액의 30%(종교단체 기부가 있으면 별도 산식)까지, 결정세액이 있어야 공제됨",
        "receipt_rule": "굿윌스토어(밀알복지재단): 기부금 코드 40, 품목 평균 판매가 기준 산정, 다음 해 1월 연말정산 간소화 자동 연계. 아름다운가게: 기부 후 알림톡에서 기부금영수증 신청, 재판매가 어려운 물품은 가액에 반영 안 됨. 가전은 제조 7년 이내·작동품만",
        "valuation_note": "품목별 금액은 중고 재판매가를 낮게 잡은 가정치이며 실제 영수증 금액은 기부처 산정에 따름",
    }


# ---------------------------------------------------------------- 4. 최적 처분 정산
def optimize(region: str | None, items: list[dict]) -> dict:
    reg = resolve_region(region)
    norm = [{"name": i["name"], "qty": int(i.get("qty", 1) or 1), "condition": i.get("condition") or "모름",
             "size": i.get("size") or ""} for i in items]
    ep = epickup_check(norm)
    free_names = {r["name"] for r in ep["free_pickup"]}
    don = donation_estimate(norm)
    donate_names = {r["name"] for r in don["items"] if r["donatable"]}

    lines, baseline, optimal = [], 0, 0
    fee_ok = reg["status"] == "ok"
    for it in norm:
        fee = None
        fee_info = lookup_fee_rows(reg["key"], it["name"], it["size"]) if fee_ok else None
        if fee_info and fee_info["found"]:
            fee = fee_info["applied"]["fee"] * it["qty"]
        c = classify(it["name"])
        base_fee = fee or 0
        if it["name"] in donate_names:
            method, cost = "기부(굿윌스토어·아름다운가게 등)", 0
        elif it["name"] in free_names:
            method, cost = "폐가전 무상 방문수거", 0
        elif c["category"] == "appliance" and c["epickup"] in ("multi", "tiny"):
            method, cost = "대형폐기물 스티커 또는 소형가전 5개 모아 무상수거", base_fee
        elif fee is not None:
            method, cost = "대형폐기물 스티커 배출", base_fee
        elif c["category"] in ("clothing", "book", "misc"):
            method, cost = "의류수거함·재활용 분리배출", 0
        else:
            method, cost = "지자체 배출 방법 확인 필요", 0
        baseline += base_fee
        optimal += cost
        lines.append({"name": it["name"], "qty": it["qty"], "condition": it["condition"],
                      "sticker_fee": fee, "fee_basis": (fee_info or {}).get("applied"),
                      "method": method, "cost": cost})
    saving = baseline - optimal
    pending_names = {r["name"] for r in ep["not_free_yet"]}
    bundle_extra = sum(l["cost"] for l in lines if l["name"] in pending_names) if ep["need_more_small"] else 0
    return {
        "region": reg,
        "fee_data_available": fee_ok,
        "lines": lines,
        "summary": {
            "all_sticker_cost": baseline if fee_ok else None,
            "optimal_cost": optimal if fee_ok else None,
            "sticker_saving": saving if fee_ok else None,
            "donation_value": don["donation_value"],
            "expected_tax_credit": don["tax_credit"],
            "net_benefit": (saving + don["tax_credit"]) if fee_ok else None,
            "extra_saving_if_bundle_completed": bundle_extra if fee_ok else None,
            "need_more_small_appliances": ep["need_more_small"],
        },
        "epickup": ep,
        "donation": don,
        "disclaimer": "수수료는 공공데이터포털 표준데이터 기준이며 실제 신고 시점 금액과 다를 수 있습니다. 기부 금액은 보수적 가정치이고 "
                      "실제 공제액은 기부처 영수증 금액, 본인 소득·결정세액, 다른 공제와의 관계에 따라 달라집니다. 세무 상담이 아닙니다.",
    }
