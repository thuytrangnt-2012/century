import asyncio, json, os, sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    p = StdioServerParameters(command=sys.executable, args=["server.py"], env={**os.environ, "TRACKER_SCOPES": "issues:read"})
    async with stdio_client(p, errlog=open(os.devnull, "w")) as (r, w):
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            print("initialize:", init.serverInfo.name, "protocol", init.protocolVersion)
            tools = (await s.list_tools()).tools
            print("tools:", [t.name for t in tools])
            print("resources:", [str(x.uri) for x in (await s.list_resources()).resources])
            for name, args in [("search_issues", {"query": "login"}), ("get_issue_status", {"issue_id": "QA-2"}),
                               ("get_issue_status", {"issue_id": "2"}), ("get_issue_status", {}),
                               ("delete_issue", {"issue_id": "QA-1"}), ("get_issue_status", {"issue_id": "QA-1"})]:
                res = await s.call_tool(name, args)
                print(f"CALL {name} {json.dumps(args)} -> isError={res.isError} {res.content[0].text[:170] if res.content else ''}".replace("\n", " "))
            json.dump([{"name": t.name, "description": t.description, "input_schema": t.inputSchema} for t in tools], open("tools.json", "w"), indent=1)


asyncio.run(main())
