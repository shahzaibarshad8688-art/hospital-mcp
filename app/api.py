"""FastAPI app: login, patient records API, admin API, AI chat, and the web pages."""
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from app import auth
from app.config import settings
from app.database import backup_database
from app.tools import patients

app = FastAPI(title=f"{settings.HOSPITAL_NAME} - Patient System", docs_url=None, redoc_url=None)
STATIC = Path(__file__).resolve().parent.parent / "static"
COOKIE = "hms_session"


# ---------------- auth helpers ----------------

def current_user(request: Request) -> dict:
    user = auth.read_token(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "Please log in")
    return user


def admin_user(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admin only")
    return user


def _result(r: dict):
    if "error" in r:
        raise HTTPException(400, r["error"])
    return r


@app.middleware("http")
async def no_cache(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


# ---------------- pages ----------------

@app.get("/")
def home(request: Request):
    if not auth.read_token(request.cookies.get(COOKIE)):
        return RedirectResponse("/login")
    return FileResponse(STATIC / "index.html")


@app.get("/login")
def login_page():
    return FileResponse(STATIC / "login.html")


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------- login ----------------

class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def do_login(req: LoginRequest):
    user = auth.login(req.username, req.password)
    if not user:
        raise HTTPException(401, "Wrong username or password")
    resp = JSONResponse({"success": True, "user": user})
    resp.set_cookie(COOKIE, auth.make_token(user["username"]), httponly=True,
                    samesite="strict", max_age=settings.SESSION_HOURS * 3600)
    return resp


@app.post("/api/logout")
def do_logout():
    resp = JSONResponse({"success": True})
    resp.delete_cookie(COOKIE)
    return resp


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return {"user": user, "hospital": settings.HOSPITAL_NAME,
            "ai_enabled": settings.AI_ENABLED and bool(settings.GROQ_API_KEY)}


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


@app.post("/api/me/password")
def change_my_password(req: PasswordChange, user: dict = Depends(current_user)):
    if not auth.login(user["username"], req.old_password):
        raise HTTPException(400, "Old password is wrong")
    return _result(auth.set_password(user["username"], req.new_password, user["username"]))


# ---------------- patients ----------------

class AdmitRequest(BaseModel):
    name: str
    age: int
    gender: str
    department: str
    blood_group: str | None = None
    doctor: str | None = None
    ward: str | None = None
    bed: str | None = None
    diagnosis: str | None = None
    phone: str | None = None
    cnic: str | None = None
    address: str | None = None
    attendant_name: str | None = None
    attendant_phone: str | None = None
    notes: str | None = None
    admission_date: str | None = None


class DischargeRequest(BaseModel):
    notes: str | None = None


@app.get("/api/stats")
def stats(user: dict = Depends(current_user)):
    return patients.hospital_stats()


@app.get("/api/patients")
def list_or_search(q: str | None = None, status: str | None = None, department: str | None = None,
                   user: dict = Depends(current_user)):
    if q:
        return patients.search_patients(q)
    return patients.list_patients(department, status)


@app.get("/api/patients/{patient_id}")
def one_patient(patient_id: str, user: dict = Depends(current_user)):
    r = patients.get_patient(patient_id)
    if "error" in r:
        raise HTTPException(404, r["error"])
    return r


@app.post("/api/patients")
def admit(req: AdmitRequest, user: dict = Depends(current_user)):
    return _result(patients.admit_patient(**req.model_dump(), performed_by=user["username"]))


@app.patch("/api/patients/{patient_id}")
def update(patient_id: str, changes: dict, user: dict = Depends(current_user)):
    return _result(patients.update_patient(patient_id, changes, user["username"]))


@app.post("/api/patients/{patient_id}/discharge")
def discharge(patient_id: str, req: DischargeRequest, user: dict = Depends(current_user)):
    return _result(patients.discharge_patient(patient_id, req.notes, user["username"]))


# ---------------- admin ----------------

class NewUser(BaseModel):
    username: str
    full_name: str
    password: str
    role: str = "staff"


class ResetPassword(BaseModel):
    password: str


class SetActive(BaseModel):
    active: bool


@app.get("/api/users")
def users(admin: dict = Depends(admin_user)):
    return {"users": auth.list_users()}


@app.post("/api/users")
def add_user(req: NewUser, admin: dict = Depends(admin_user)):
    return _result(auth.create_user(req.username, req.full_name, req.password, req.role, admin["username"]))


@app.post("/api/users/{username}/password")
def reset_password(username: str, req: ResetPassword, admin: dict = Depends(admin_user)):
    return _result(auth.set_password(username, req.password, admin["username"]))


@app.post("/api/users/{username}/active")
def set_active(username: str, req: SetActive, admin: dict = Depends(admin_user)):
    return _result(auth.set_active(username, req.active, admin["username"]))


@app.get("/api/activity")
def activity(admin: dict = Depends(admin_user)):
    return patients.recent_activity(200)


@app.post("/api/backup")
def backup_now(admin: dict = Depends(admin_user)):
    path = backup_database()
    return {"success": True, "message": f"Backup saved: {path}"}


# ---------------- AI chat ----------------

class QueryRequest(BaseModel):
    query: str
    history: list[dict] = []


@app.post("/query")
async def query(req: QueryRequest, user: dict = Depends(current_user)):
    if not (settings.AI_ENABLED and settings.GROQ_API_KEY):
        raise HTTPException(400, "AI assistant is turned off. Set AI_ENABLED=true and GROQ_API_KEY in .env.")
    from app.agent import run_agent  # imported here so the app runs even without the AI library
    try:
        return await run_agent(req.query, user["username"], req.history)
    except Exception as e:  # show the error in the UI instead of a bare 500
        raise HTTPException(500, f"AI error: {e}")
