"""FastAPI app: POST /query for the agent, plus a small chat page at /."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.agent import run_agent
from app.config import settings

app = FastAPI(title="Hospital MCP Agent")
STATIC = Path(__file__).resolve().parent.parent / "static"


class QueryRequest(BaseModel):
    query: str


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query")
async def query(req: QueryRequest):
    if not settings.GROQ_API_KEY:
        raise HTTPException(500, "GROQ_API_KEY is not set. Add it to your .env file.")
    try:
        return await run_agent(req.query)
    except Exception as e:  # show the error in the UI instead of a bare 500
        raise HTTPException(500, f"Agent error: {e}")
