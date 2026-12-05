# Hospital MCP Assistant

An AI hospital assistant built on the **Model Context Protocol (MCP)**.

```
Browser chat (/)  â”€â”€â–º  FastAPI (:9000)  â”€â”€â–º  LangGraph agent (Groq LLM)
                                                   â”‚  MCP over HTTP
                                                   â–¼
                                     MCP server (:8000)  â€” 5 tools
                                       â”œâ”€ get_patient      â”€â”
                                       â”œâ”€ list_patients     â”œâ”€ SQLite (hospital.db)
                                       â”œâ”€ hospital_stats   â”€â”˜
                                       â”œâ”€ search_drug      â”€â”€ openFDA API
                                       â””â”€ get_observations â”€â”€ public FHIR R4 server
```

## Setup (Windows / PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate
pip install -r requirements.txt
copy .env.example .env      # then put your GROQ_API_KEY in .env
python main.py
```

Open http://127.0.0.1:9000 and chat. The SQLite database is created and seeded
automatically on first run, so no PostgreSQL or Docker is needed.

## Try asking

- `Show patient MH-103`
- `Which patients are admitted in Cardiology?`
- `Give me hospital stats`
- `Tell me about ibuprofen`
- `Get observations for patient Smith`

## API

`POST /query` with `{"query": "..."}` returns the answer plus every tool call
(name, arguments, result). `GET /health` returns `{"status": "ok"}`.

## Use the MCP server alone

```powershell
python -m app.mcp_server
```

It serves on `http://127.0.0.1:8000/mcp` (streamable HTTP), so you can plug it
into any MCP client, or inspect it with `mcp dev app/mcp_server.py`.

## Project layout

```
app/
  config.py        settings from .env
  database.py      SQLite schema + seed data
  tools/           patients.py, drugs.py, fhir.py (plain Python logic)
  mcp_server.py    FastMCP server that exposes the tools
  agent.py         Groq agent that calls the MCP tools
  api.py           FastAPI endpoints + chat page
static/index.html  chat UI
main.py            starts MCP server + API together
```
