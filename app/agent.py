"""LangGraph ReAct agent that uses the MCP server's tools via a Groq LLM."""
import json

from langchain_groq import ChatGroq
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

from app.config import settings

SYSTEM_PROMPT = """You are a hospital assistant. Tools you can use:
- get_patient / list_patients / hospital_stats: our INTERNAL database (IDs like MH-101)
- search_drug: openFDA medicine information
- get_observations: EXTERNAL FHIR test server, looked up by patient name

Rules:
- Be short and factual. Use a small table or bullet list.
- Only report what the tools return. Never invent data.
- No treatment advice unless the user explicitly asks.
- If a tool returns an error, say so plainly.
"""

_client = MultiServerMCPClient(
    {"hospital": {"url": settings.mcp_url, "transport": "streamable_http"}}
)


def _parse(content):
    if isinstance(content, list):
        content = "\n".join(
            b.get("text", "") if isinstance(b, dict) else str(b) for b in content
        )
    try:
        return json.loads(content)
    except (TypeError, json.JSONDecodeError):
        return content


async def run_agent(query: str) -> dict:
    tools = await _client.get_tools()
    llm = ChatGroq(model=settings.GROQ_MODEL, api_key=settings.GROQ_API_KEY)
    agent = create_react_agent(llm, tools, prompt=SYSTEM_PROMPT)
    result = await agent.ainvoke({"messages": [{"role": "user", "content": query}]})

    calls: dict[str, dict] = {}
    answer = ""
    for msg in result["messages"]:
        for tc in getattr(msg, "tool_calls", None) or []:
            calls[tc["id"]] = {"tool": tc["name"], "arguments": tc["args"], "result": None}
        if msg.type == "tool" and msg.tool_call_id in calls:
            calls[msg.tool_call_id]["result"] = _parse(msg.content)
        if msg.type == "ai" and msg.content:
            answer = msg.content

    return {"query": query, "tool_calls": list(calls.values()), "answer": answer}
