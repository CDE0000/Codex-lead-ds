"""Offline checks. No network or API key needed."""
import asyncio
import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import httpx
import bridge

async def fake_post(self, url, *, json: dict, headers):
    import json as codec
    assert json["model"]=="deepseek-flash"
    assert json["thinking"]=={"type":"enabled"} and json["reasoning_effort"]=="high"
    assert "context_length" not in json
    req=httpx.Request("POST",url)
    packet=codec.loads(json["messages"][-1]["content"])
    if packet["task"]=="bad":
        started.set()
        return httpx.Response(429,request=req)
    if packet["task"]=="good":
        await asyncio.wait_for(started.wait(),timeout=3)
    return httpx.Response(200,request=req,json={"model":"deepseek-flash","choices":[
        {"message":{"content":str(len(packet["context"]))+"-"+packet["context"][-1:],"reasoning_content":"PRIVATE_MARKER"},
         "finish_reason":"stop"}]})

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_long_input_via_mcp(self):
        server=StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve()),"mock"])
        async with stdio_client(server) as (r,w),ClientSession(r,w) as s:
            await s.initialize()
            for n in (120000,120001,1048576):
                args={"task":"measure","acceptance":"check length","context":"中"*(n-1)+"末"}
                out=await s.call_tool("delegate",args)
                data=out.structuredContent or json.loads(out.content[0].text)
                self.assertEqual(data["draft"],str(n)+"-末")
                self.assertNotIn("PRIVATE_MARKER",str(out))
    async def test_parallel(self):
        global started
        started=asyncio.Event()
        with patch.object(bridge,"credential",return_value="dummy-secret"), patch.object(httpx.AsyncClient,"post",fake_post):
            jobs=[bridge.Assignment(task=t,acceptance="test") for t in ["good","bad"]]
            out=await bridge.delegate_parallel(jobs)
            self.assertFalse(out["ok"])
            self.assertTrue(out["results"][0]["ok"])
            self.assertIn("429",out["results"][1]["error"])
            self.assertNotIn("PRIVATE_MARKER",str(out))
    async def test_pause_and_live_settings(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import AsyncMock
        with TemporaryDirectory() as tmp:
            settings=Path(tmp)/"options.json"
            with patch.object(bridge,"SETTINGS",settings), patch.object(bridge,"credential",return_value="dummy-secret"),patch.object(httpx.AsyncClient,"post",new_callable=AsyncMock) as post:
                settings.write_text(json.dumps(dict(mode="paused",effort="high",budget=4096)))
                self.assertFalse((await bridge.delegate("test","check"))["ok"])
                post.assert_not_called()
                settings.write_text(json.dumps(dict(mode="project",effort="low",budget=8192)))
                post.return_value=httpx.Response(200,request=httpx.Request("POST","https://example.org"),json={"choices":[{"message":{"content":"result"},"finish_reason":"stop"}]})
                self.assertTrue((await bridge.delegate("test","check"))["ok"])
                payload=post.call_args.kwargs["json"]
                self.assertEqual(payload["reasoning_effort"],"low")
                self.assertEqual(payload["max_tokens"],8192)
                self.assertEqual(payload["model"],"deepseek-flash")
                settings.unlink()
                self.assertFalse((await bridge.delegate("test","check"))["ok"])
                self.assertEqual(post.call_count,1)

    async def test_redaction(self):
        with patch.object(bridge,"credential",return_value="dummy-secret"), patch.object(httpx.AsyncClient,"post",fake_post):
            for t in ("dummy-secret","sk-"+"0"*16):
                out=await bridge.delegate(t,"test")
                self.assertFalse(out["ok"])
                self.assertNotIn(t,str(out))

if __name__=="__main__":
    if sys.argv[-1]=="mock":
        with patch.object(bridge,"credential",return_value="dummy-secret"), patch.object(httpx.AsyncClient,"post",fake_post):
            bridge.mcp.run(transport="stdio")
    else:
        unittest.main()
