# 방구석 잡동사니 연금술사 MCP 서버

2026 비 마이 에이전트 공모전 출품작의 도구 서버입니다. Be My Agent Builder의 「MCP Server → Git 소스 빌드」로 띄웁니다.

- 전송: MCP Streamable HTTP, 컨테이너 포트 `8000`, 경로 `/mcp`
- 도구
  - `optimize_disposal_plan(region, items)`: 수수료 조회 + 무상수거 판정 + 기부 세액공제 + 정산표를 한 번에 결정론적으로 계산(주 도구)
  - `lookup_waste_fee(region, item_name, size)`: 시·군·구별 대형폐기물 수수료
  - `check_free_epickup(items)`: 폐가전 무상 방문수거(1599-0903) 대상 판정과 5개 묶음 안내
  - `estimate_donation_tax_benefit(items)`: 기부 가능 품목, 보수적 기부금액, 소득세법 제59조의4 세액공제
- 데이터: 공공데이터포털 「전국대형폐기물수거수수료정보표준데이터」(https://www.data.go.kr/data/15114146/standard.do, 2026-12-04 내려받기본, 143개 기관 23,498행)를 `app/data/fees.json`에 내장. 환경 변수 `DATA_GO_KR_KEY`가 있으면 공공데이터포털 API(`tn_pubr_public_lar_was_fee_api`)를 먼저 부르고, 실패하면 내장 캐시를 씁니다.
- 규칙 출처: 폐가전 배출 기준 https://www.15990903.or.kr/portal/cnts/userGuide.do , 소득세법 제59조의4, 굿윌스토어·아름다운가게 기부 안내.
- 비밀 값은 저장소에 넣지 않습니다.

로컬 시험: `pip install -r requirements.txt && cd app && PORT=8765 python server.py`, 다른 창에서 `python test_client.py http://127.0.0.1:8765/mcp`.

## 데이터 출처와 이용조건
- 원 출처: 공공데이터포털(data.go.kr) 「전국대형폐기물수거수수료정보표준데이터」, 제공 지방자치단체(143개 기관), publicDataPk 15114146, 수정일 2026-12-01, 비용 무료.
- 이용조건: 데이터 상세 페이지에 공공누리 유형 표기는 없고, 라이선스로 공공데이터포털 이용정책(https://www.data.go.kr/ugs/selectPortalPolicyView.do)을 가리킵니다(페이지 schema.org `license` 항목). 이 정책에 따라 출처를 표시해 이용합니다.
- 가공: `build_cache.py`로 시도·시군구별로 묶어 `app/data/fees.json`으로 바꿨습니다(값 변경 없음).

## 라이선스
코드: MIT. 데이터: 위 원 출처의 이용조건을 따릅니다.
