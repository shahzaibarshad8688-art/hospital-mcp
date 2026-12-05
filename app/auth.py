"""Staff accounts and login cookies (no extra libraries: hashlib + hmac)."""
import base64
import hashlib
import hmac
import os
import time

from app.config import settings
from app.database import audit, get_connection

ROLES = {"admin", "staff"}
_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, digest = stored.split("$")
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(test.hex(), digest)
    except ValueError:
        return False


def _secret() -> bytes:
    if not settings.SECRET_KEY:
        raise RuntimeError("SECRET_KEY is not set in .env")
    return settings.SECRET_KEY.encode()


def make_token(username: str) -> str:
    expires = int(time.time()) + settings.SESSION_HOURS * 3600
    payload = f"{username}|{expires}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}|{sig}".encode()).decode()


def read_token(token: str | None) -> dict | None:
    """Return the active user for a cookie token, or None."""
    if not token:
        return None
    try:
        username, expires, sig = base64.urlsafe_b64decode(token.encode()).decode().rsplit("|", 2)
    except Exception:
        return None
    good = hmac.new(_secret(), f"{username}|{expires}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, good) or int(expires) < time.time():
        return None
    user = get_user(username)
    return user if user and user["active"] else None


def get_user(username: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT username, full_name, role, active, created_at FROM users WHERE username = ?",
            (username.strip().lower(),),
        ).fetchone()
    return dict(row) if row else None


def login(username: str, password: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? AND active = 1", (username.strip().lower(),)
        ).fetchone()
        ok = bool(row) and verify_password(password, row["password_hash"])
        audit(conn, username.strip().lower(), "login" if ok else "login_failed", None, "")
        conn.commit()
    return get_user(username) if ok else None


def list_users() -> list[dict]:
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT username, full_name, role, active, created_at FROM users ORDER BY username")]


def create_user(username: str, full_name: str, password: str, role: str, by: str) -> dict:
    username = username.strip().lower()
    if not username.isalnum() or len(username) < 3:
        return {"error": "Username: at least 3 letters/numbers, no spaces"}
    if len(password) < 8:
        return {"error": "Password must be at least 8 characters"}
    if role not in ROLES:
        return {"error": "Role must be admin or staff"}
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            return {"error": f"User {username} already exists"}
        conn.execute(
            "INSERT INTO users (username, full_name, password_hash, role) VALUES (?,?,?,?)",
            (username, full_name.strip(), hash_password(password), role),
        )
        audit(conn, by, "user_created", None, f"{username} ({role})")
        conn.commit()
    return {"success": True, "message": f"User {username} created"}


def set_password(username: str, password: str, by: str) -> dict:
    if len(password) < 8:
        return {"error": "Password must be at least 8 characters"}
    with get_connection() as conn:
        cur = conn.execute("UPDATE users SET password_hash = ? WHERE username = ?",
                           (hash_password(password), username.strip().lower()))
        if not cur.rowcount:
            return {"error": "User not found"}
        audit(conn, by, "password_changed", None, username)
        conn.commit()
    return {"success": True, "message": "Password changed"}


def set_active(username: str, active: bool, by: str) -> dict:
    username = username.strip().lower()
    if username == by:
        return {"error": "You cannot disable your own account"}
    with get_connection() as conn:
        cur = conn.execute("UPDATE users SET active = ? WHERE username = ?", (int(active), username))
        if not cur.rowcount:
            return {"error": "User not found"}
        audit(conn, by, "user_enabled" if active else "user_disabled", None, username)
        conn.commit()
    return {"success": True}


def ensure_admin() -> None:
    """Create the first admin from .env if there are no users yet."""
    with get_connection() as conn:
        has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0
    if has_users:
        return
    if not settings.ADMIN_PASSWORD:
        raise RuntimeError("No users yet: set ADMIN_PASSWORD in .env to create the first admin")
    create_user(settings.ADMIN_USERNAME, "Administrator", settings.ADMIN_PASSWORD, "admin", "setup")
