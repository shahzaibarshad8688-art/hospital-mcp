"""AI agent: Groq LLM + tools from our MCP server, with a simple tool-calling loop.

No LangChain/LangGraph needed: we talk to the MCP server with the official
`mcp` client and give its tools to Groq (OpenAI-style function calling).
"""
import copy
import json
from datetime import date

from groq import AsyncGroq
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.config import settings

SYSTEM_PROMPT = """You are the patient-records assistant of {hospital}. Today is {today}.
You are talking to staff member "{user}".

You can read and change the hospital's patient records with your tools
(search, view, list, stats, admit, update, discharge) and look up medicines on openFDA.

Rules:
- Be short and factual. Use a small markdown table or bullet list.
- Only report what the tools return. Never invent patient data.
- ADMIT / UPDATE / DISCHARGE change real records. Before calling one of them:
  1. make sure you have the required details (admit needs name, age, gender, department);
     ask for anything missing, never guess or fill in values yourself;
  2. show a short summary of exactly what will be saved and ask "Confirm?";
  3. only call the tool after the user clearly says yes in their next message.
- If a name matches more than one patient, list them and ask which one.
- No diagnosis or treatment advice. Medicine info is from US FDA labels; say so.
- If a tool returns an error, say so plainly.
- Reply in the same language the user writes in (English or Roman Urdu).
"""

MAX_STEPS = 6  # max LLM <-> tool round trips per question
HIDDEN_ARGS = {"performed_by"}  # filled by us with the logged-in user, never by the AI


def _parse(text: str):
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError):
        return text


def _to_groq_tool(tool) -> dict:
    schema = copy.deepcopy(tool.inputSchema)
    for arg in HIDDEN_ARGS:
        schema.get("properties", {}).pop(arg, None)
        if arg in schema.get("required", []):
            schema["required"].remove(arg)
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description or "", "parameters": schema},
    }


async def run_agent(query: str, username: str, history: list[dict] | None = None) -> dict:
    llm = AsyncGroq(api_key=settings.GROQ_API_KEY)
    calls: list[dict] = []

    async with streamablehttp_client(settings.mcp_url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            mcp_tools = (await session.list_tools()).tools
            needs_user = {t.name for t in mcp_tools if "performed_by" in t.inputSchema.get("properties", {})}
            tools = [_to_groq_tool(t) for t in mcp_tools]

            system = SYSTEM_PROMPT.format(
                hospital=settings.HOSPITAL_NAME, today=date.today().isoformat(), user=username)
            messages = [{"role": "system", "content": system}]
            for h in (history or [])[-12:]:  # last few turns so follow-ups like "yes" work
                if h.get("role") in ("user", "assistant") and isinstance(h.get("content"), str):
                    messages.append({"role": h["role"], "content": h["content"][:4000]})
            messages.append({"role": "user", "content": query})

            for _ in range(MAX_STEPS):
                resp = await llm.chat.completions.create(
                    model=settings.GROQ_MODEL, messages=messages, tools=tools, temperature=0.2
                )
                msg = resp.choices[0].message

                if not msg.tool_calls:
                    return {"query": query, "tool_calls": calls, "answer": msg.content or ""}

                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {"id": tc.id, "type": "function",
                         "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                        for tc in msg.tool_calls
                    ],
                })

                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if tc.function.name in needs_user:
                        args["performed_by"] = f"{username} (via AI)"
                    result = await session.call_tool(tc.function.name, args)
                    text = "\n".join(c.text for c in result.content if hasattr(c, "text"))
                    shown = {k: v for k, v in args.items() if k not in HIDDEN_ARGS}
                    calls.append({"tool": tc.function.name, "arguments": shown, "result": _parse(text)})
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": text})

    return {"query": query, "tool_calls": calls, "answer": "Stopped: too many tool steps. Please ask more simply."}
