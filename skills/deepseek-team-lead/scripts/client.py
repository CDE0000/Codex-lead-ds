"""Call the local MCP service via stdio, including from a pre-existing Codex chat."""
import asyncio
import json
import sys
import os
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def invoke(name, args):
    settings = sys.argv[2:] if __name__=="__main__" else []
    state=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"deepseek-team-lead.json"
    if not settings and state.is_file():
        settings=["--settings",str(state)]
    if settings and (len(settings)!=2 or settings[0]!="--settings"):
        raise ValueError("Expected --settings PATH")
    server=StdioServerParameters(command=sys.executable, args=["-B",str(Path(__file__).with_name("bridge.py")),*settings])
    async with stdio_client(server) as (r,w),ClientSession(r,w) as s:
        await s.initialize()
        listing = await s.list_tools()
        names = [tool.name for tool in listing.tools]
        if name=="list":
            return {"ok":True,"tools":names}
        if name not in names:
            return {"ok":False,"error":"Unknown tool"}
        result=await s.call_tool(name,args)
        if result.isError:
            return {"ok":False,"error":"MCP call failed. Check the argument schema."}
        return result.structuredContent or json.loads(result.content[0].text)

if __name__=="__main__":
    name=sys.argv[1] if len(sys.argv)>1 else "status"
    try:
        args=json.loads(sys.stdin.buffer.read().decode("utf-8-sig")) if name in ("delegate","delegate_parallel") else {}
        data=asyncio.run(invoke(name,args))
    except Exception:
        data={"ok":False,"error":"Invalid input or MCP transport failed"}
    sys.stdout.buffer.write((json.dumps(data,ensure_ascii=False)+"\n").encode("utf-8"))
    sys.exit(0 if data.get("ok") else 1)
