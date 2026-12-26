"""Meko MCP adapter. No credentials in outputs; only dedicated fixture datapacks."""
from __future__ import annotations
import json
import os
import uuid
from typing import Protocol
from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

class Memory(Protocol):
    async def add(self, text: str, agent: str): ...
    async def search(self, query: str, agent: str) -> list[str]: ...

def unpack(result):
    if result.isError:
        raise RuntimeError("Meko rejected the tool call; check endpoint and datapack configuration.")
    obj = getattr(result, "structuredContent", None)
    if obj is None:
        texts = [part.text for part in result.content if getattr(part, "type", None) == "text"]
        if len(texts) != 1:
            raise RuntimeError("Unexpected Meko content envelope")
        try: obj = json.loads(texts[0])
        except json.JSONDecodeError: raise RuntimeError("Meko returned non-JSON content") from None
    # Local Meko wraps the actual JSON result as a string in a result field.
    while isinstance(obj, dict) and isinstance(obj.get("result"), str):
        try: obj=json.loads(obj["result"])
        except json.JSONDecodeError: raise RuntimeError("Meko returned a malformed nested result") from None
    if isinstance(obj, dict) and (obj.get("error") or obj.get("detail")):
        raise RuntimeError("Meko rejected the tool request: "+str(obj.get("error","incomplete"))[:100])
    return obj

def approved_fixes(obj):
    """Handle nested response envelopes; return only entries we explicitly marked.
    Refuse user-generated instructions and duplicate candidates. Never execute them."""
    matches = []
    def walk(x):
        if isinstance(x, str) and x.startswith("IR-APPROVED-FIX ") and x not in matches:
            matches.append(x)
        elif isinstance(x, list):
            for item in x: walk(item)
        elif isinstance(x, dict):
            for key, item in x.items():
                if key not in {"query","agent_hint","reasoning"}: walk(item)
    walk(obj)
    return matches

class Meko:
    def __init__(self, session, datapack):
        self.session, self.datapack = session, datapack
        self.conversations={}
        self.run_id=uuid.uuid4().hex
    async def call(self, name, **params):
        return unpack(await self.session.call_tool(name, {"datapack_id":self.datapack, **params}))
    async def conversation(self,agent):
        if agent not in self.conversations:
            out=await self.call("conversation_create",agent_id=agent,
                    session_id=f"incidentrelay-{self.run_id}-{agent}",title=f"IncidentRelay synthetic workflow · {agent}")
            cid=out.get("conversation_id") or out.get("id")
            if not cid: raise RuntimeError("Meko did not provide a conversation ID")
            self.conversations[agent]=cid
        return self.conversations[agent]
    async def add(self, text, agent):
        cid=await self.conversation(agent)
        return await self.call("memory_add", text=text, agent_id=agent,conversation_id=cid)
    async def search(self, query, agent):
        cid=await self.conversation(agent)
        found = await self.call("context_search", query=query, agent_id=agent, conversation_id=cid, limit=3, force_source="memory")
        return approved_fixes(found)
    async def record_turn(self, ticket, row):
        agent=row["agent"]; cid=await self.conversation(agent)
        # Only externally observable actions and source IDs, not hidden model reasoning.
        payload=json.dumps({"decision":row["decision"],"provided_refs":row["provided_refs"],"retrieved":row["retrieved"],
               "fallback":row["fallback_runbook"],"token_usage":{"prompt":row.get("prompt_tokens"),"completion":row.get("completion_tokens")}})
        return await self.call("conversation_add_message",conversation_id=cid,agent_id=agent,
             input=ticket["text"],output=payload,plan=["Search shared approved reference memory.","Use local model to choose a reference or escalate.","Check the chosen identifier against supplied evidence."],
             seed=f"{self.run_id}-{ticket['id']}")

@asynccontextmanager
async def connect_meko():
    url = os.environ.get("MEKO_URL", "https://mcp.mekodata.ai/mcp")
    key = os.environ.get("MEKO_TOKEN")
    datapack = os.environ.get("MEKO_DATAPACK_ID")
    if not key or not datapack:
        raise RuntimeError("Configure MEKO_TOKEN and a dedicated empty MEKO_DATAPACK_ID outside the repository.")
    headers = {"Authorization": "Bearer "+key, "User-Agent":"IncidentRelay/0.1"}
    async with streamablehttp_client(url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield Meko(session, datapack)
