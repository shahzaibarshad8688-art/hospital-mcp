"""Starts the hospital system: database check, daily backup, MCP server and web app."""
import os
import socket
import subprocess
import sys
import time

import uvicorn

from app.config import settings


def lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "this-computer-ip"


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))  # .env, hospital.db, backups/ live here

    if not settings.SECRET_KEY:
        sys.exit("ERROR: SECRET_KEY is missing in .env (see .env.example)")

    from app import auth
    from app.database import backup_database, get_connection

    get_connection().close()  # create / upgrade database
    auth.ensure_admin()  # first admin account from .env
    saved = backup_database()
    print(f"Backup: {saved}")

    mcp = None
    if settings.AI_ENABLED and settings.GROQ_API_KEY:
        mcp = subprocess.Popen([sys.executable, "-m", "app.mcp_server"])
        time.sleep(2)

    print("\n" + "=" * 60)
    print(f"  {settings.HOSPITAL_NAME} - Patient System is running")
    print(f"  On this computer:  http://127.0.0.1:{settings.API_PORT}")
    if settings.APP_HOST == "0.0.0.0":
        print(f"  Other computers:   http://{lan_ip()}:{settings.API_PORT}")
    print("  Keep this window open. Press Ctrl+C to stop.")
    print("=" * 60 + "\n")

    try:
        uvicorn.run("app.api:app", host=settings.APP_HOST, port=settings.API_PORT, log_level="warning")
    finally:
        if mcp:
            mcp.terminate()
            mcp.wait()


if __name__ == "__main__":
    main()
