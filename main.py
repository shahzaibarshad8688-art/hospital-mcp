"""Starts the MCP server (background) and the FastAPI agent API together."""
import subprocess
import sys
import time

import uvicorn

from app.config import settings
from app.database import get_connection


def main():
    get_connection().close()  # create + seed hospital.db if missing
    mcp = subprocess.Popen([sys.executable, "-m", "app.mcp_server"])
    time.sleep(2)
    print(f"\n  Open http://127.0.0.1:{settings.API_PORT} in your browser\n")
    try:
        uvicorn.run("app.api:app", host="127.0.0.1", port=settings.API_PORT)
    finally:
        mcp.terminate()
        mcp.wait()


if __name__ == "__main__":
    main()
