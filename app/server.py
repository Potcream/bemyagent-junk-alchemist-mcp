"""방구석 잡동사니 연금술사 MCP 서버 (Streamable HTTP, 포트 8000, 경로 /mcp)."""
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, field_validator

import engine

mcp = FastMCP(
    "junk-alchemist",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


class Item(BaseModel):
    name: str = Field(description="물건 이름. 예: 전자레인지, 2인용 소파, 겨울 패딩")
    qty: int = Field(default=1, description="개수")
    condition: str = Field(default="모름", description="상태: 고장 / 정상 / 모름")
    size: str = Field(default="", description="규격 힌트(선택). 예: 2인용, 10kg 미만")

    # 모델이 모르는 값을 null 로 보내도 오류 없이 기본값으로 받는다.
    @field_validator("qty", mode="before")
    @classmethod
    def _qty(cls, v):
        return 1 if v in (None, "", 0) else v

    @field_validator("condition", "size", mode="before")
    @classmethod
    def _text(cls, v, info):
        return ("모름" if info.field_name == "condition" else "") if v is None else v


@mcp.tool()
def optimize_disposal_plan(items: list[Item], region: str | None = "") -> dict:
    """[주 도구] 거주 시·군·구와 처분할 물건 목록을 받아 '전부 스티커로 버릴 때 비용'과 '최적 처분(폐가전 무상수거·기부·스티커) 비용',
    예상 기부금 세액공제액, 순이익을 결정론적으로 계산해 품목별 정산표를 돌려준다. 처분 상담 요청에는 항상 이 도구를 한 번 부른다.
    region 이 비어 있어도 호출할 수 있다(이때 수수료는 계산하지 않고 무상수거·기부 판단만 한다)."""
    return engine.optimize(region or "", [i.model_dump() for i in items])


@mcp.tool()
def lookup_waste_fee(item_name: str, region: str | None = "", size: str | None = "") -> dict:
    """시·군·구별 대형폐기물 배출 수수료를 공공데이터포털 표준데이터(실패 시 내장 캐시)에서 찾는다.
    한 품목의 규격별 수수료 목록과 적용 수수료를 돌려준다. 지역이 데이터에 없으면 not_covered 를 돌려준다."""
    reg = engine.resolve_region(region or "")
    if reg["status"] != "ok":
        return {"region": reg}
    return {"region": reg, "fee": engine.lookup_fee_rows(reg["key"], item_name, size or "")}


@mcp.tool()
def check_free_epickup(items: list[Item]) -> dict:
    """폐가전 무상 방문수거(1599-0903) 대상인지 판정한다. 대형·중형 가전은 1개부터, 중소형은 5개 이상, 초소형은 다른 품목과 함께.
    5개에 모자라면 몇 개 더 모으면 되는지 알려준다."""
    return engine.epickup_check([i.model_dump() for i in items])


@mcp.tool()
def estimate_donation_tax_benefit(items: list[Item]) -> dict:
    """의류·도서·작동하는 소형가전 등 기부 가능한 물건을 고르고, 보수적 재판매가 기준 기부금액과
    소득세법 제59조의4(15%, 1천만원 초과분 30%)에 따른 예상 세액공제액을 계산한다."""
    return engine.donation_estimate([i.model_dump() for i in items])


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
