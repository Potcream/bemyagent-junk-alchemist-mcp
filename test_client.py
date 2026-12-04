"""MCP 서버 HTTP 시험: python test_client.py http://127.0.0.1:8765/mcp"""
import asyncio, json, sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

CASES = {
    "A": {"region": "서울 관악구", "items": [
        {"name": "전자레인지", "condition": "고장"}, {"name": "선풍기", "condition": "고장"},
        {"name": "토스터기"}, {"name": "미니 가습기"},
        {"name": "겨울 패딩", "qty": 3, "condition": "정상"}, {"name": "2인용 소파", "size": "150"}]},
    "B": {"region": "부산 해운대구", "items": [
        {"name": "세탁기", "condition": "고장"}, {"name": "전기밥솥", "condition": "고장"}, {"name": "드라이기"}]},
    "C": {"region": "", "items": [{"name": "안 쓰는 옷", "qty": 10, "condition": "정상"},
                                  {"name": "책", "qty": 20, "condition": "정상"}]},
}


async def main(url):
    async with streamablehttp_client(url) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("tools:", [t.name for t in tools.tools])
            for k, args in CASES.items():
                res = await s.call_tool("optimize_disposal_plan", args)
                data = json.loads(res.content[0].text)
                print(k, json.dumps(data["summary"], ensure_ascii=False))


asyncio.run(main(sys.argv[1]))
