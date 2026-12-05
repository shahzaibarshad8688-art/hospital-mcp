"""AI agent: Groq LLM + tools from our MCP server, with a simple tool-calling loop.

No LangChain/LangGraph needed: we talk to the MCP server with the official
`mcp` client and give its tools to Groq (OpenAI-style function calling).
"""
import json

from groq import AsyncGroq
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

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

MAX_STEPS = 6  # max LLM <-> tool round trips per question


def _parse(text: str):
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError):
        return text


def _to_groq_tool(tool) -> dict:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.inputSchema,
        },
    }


async def run_agent(query: str) -> dict:
    llm = AsyncGroq(api_key=settings.GROQ_API_KEY)
    calls: list[dict] = []

    async with streamablehttp_client(settings.mcp_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [_to_groq_tool(t) for t in (await session.list_tools()).tools]

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ]

            for _ in range(MAX_STEPS):
                resp = await llm.chat.completions.create(
                    model=settings.GROQ_MODEL, messages=messages, tools=tools
                )
                msg = resp.choices[0].message

                if not msg.tool_calls:
                    return {"query": query, "tool_calls": calls, "answer": msg.content or ""}

                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in msg.tool_calls
                    ],
                })

                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments or "{}")
                    result = await session.call_tool(tc.function.name, args)
                    text = "\n".join(c.text for c in result.content if hasattr(c, "text"))
                    calls.append({"tool": tc.function.name, "arguments": args, "result": _parse(text)})
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": text})

    return {"query": query, "tool_calls": calls, "answer": "Stopped: too many tool steps."}
