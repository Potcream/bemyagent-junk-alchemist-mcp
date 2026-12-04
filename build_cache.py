"""전국대형폐기물수거수수료정보표준데이터 CSV(cp949) -> 서버 내장 캐시(JSON).

사용: python build_cache.py <원본 CSV> <출력 JSON>
"""
import csv, json, sys
from collections import defaultdict

src, dst = sys.argv[1], sys.argv[2]
rows = defaultdict(list)
basis = {}
with open(src, encoding="cp949", newline="") as f:
    for r in csv.DictReader(f):
        sido, sgg = r["시도명"].strip(), r["시군구명"].strip()
        if not sido or not sgg:
            continue
        key = f"{sido}|{sgg}"
        try:
            fee = int(float(r["수수료"] or 0))
        except ValueError:
            fee = None
        rows[key].append([
            r["대형폐기물명"].strip(),
            r["대형폐기물구분명"].strip(),
            r["대형폐기물규격"].strip(),
            fee,
            r["유무료여부"].strip(),
        ])
        d = r.get("데이터기준일자", "").strip()
        if d and d > basis.get(key, ""):
            basis[key] = d

out = {
    "source": "공공데이터포털 전국대형폐기물수거수수료정보표준데이터 (data.go.kr/data/15114146/standard.do)",
    "downloaded": "2026-12-04",
    "regions": {k: {"basis_date": basis.get(k, ""), "rows": v} for k, v in sorted(rows.items())},
}
with open(dst, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print(len(out["regions"]), "regions,", sum(len(v) for v in rows.values()), "rows")
