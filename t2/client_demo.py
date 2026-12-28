"""Call the same server over stdio and over Streamable HTTP."""
import asyncio, os, socket, subprocess, sys, time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client


async def use(session):
    init = await session.initialize()
    print("  server   :", init.serverInfo.name, "| protocol", init.protocolVersion)
    print("  tools    :", [t.name for t in (await session.list_tools()).tools])
    print("  resources:", [str(r.uri) for r in (await session.list_resources()).resources])
    print("  prompts  :", [p.name for p in (await session.list_prompts()).prompts])
    res = await session.call_tool("get_issue_status", {"issue_id": "QA-2"})
    print("  tool     : isError =", res.isError, res.content[0].text.replace("\n", " "))
    doc = await session.read_resource("tracker://statuses")
    print("  resource :", doc.contents[0].text)
    prompt = await session.get_prompt("triage_issue", {"issue_id": "QA-2"})
    print("  prompt   :", prompt.messages[0].content.text)


async def over_stdio():
    print("== stdio: client starts the server as a child process")
    params = StdioServerParameters(command=sys.executable, args=["server.py"], env={**os.environ})
    with open(os.devnull, "w") as quiet:
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as session:
                await use(session)


async def over_http():
    print("== Streamable HTTP: server runs on its own at http://127.0.0.1:8000/mcp")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8000)) == 0:
            raise SystemExit("port 8000 is already in use")
    server = subprocess.Popen([sys.executable, "server.py"], env={**os.environ, "TRACKER_TRANSPORT": "streamable-http"},
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            time.sleep(0.2)
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", 8000)) == 0:
                    break
        async with streamablehttp_client("http://127.0.0.1:8000/mcp") as (read, write, _):
            async with ClientSession(read, write) as session:
                await use(session)
    finally:
        server.terminate()
        server.wait()


async def main():
    await over_stdio()
    await over_http()


asyncio.run(main())
