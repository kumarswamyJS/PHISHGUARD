from __future__ import annotations

import logging
import json
import sqlite3
import tempfile
import time
import uuid
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .config import settings, validate_settings
from .database import connection, initialize_database
from .mailer import MailDeliveryUnavailable, send_reset_email
from .schemas import (AnalysisRecord, Credentials, EmailBody, LoginBody, Message,
                      MessageAnalysisRequest, ResetBody, URLAnalysisRequest, User)
from .security import digest, hash_password, now, secret, verify_password

log = logging.getLogger("phishguard.auth")
app = FastAPI(title="PHISHGUARD API", version="0.3.0", docs_url="/docs" if settings.env == "development" else None, redoc_url=None)
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")
SESSION, CSRF = "phishguard_session", "phishguard_csrf"
_limits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_dummy_hash = hash_password("not-a-real-account-password")


@app.on_event("startup")
def startup() -> None:
    validate_settings()
    initialize_database()


def _limit(request: Request, action: str, maximum: int = 10, seconds: int = 300) -> None:
    key = (request.client.host if request.client else "unknown", action)
    current = time.monotonic()
    bucket = _limits[key]
    while bucket and bucket[0] <= current - seconds:
        bucket.popleft()
    if len(_limits) > 5000:
        for old in list(_limits):
            if not _limits[old] or _limits[old][0] <= current - seconds:
                _limits.pop(old, None)
    if len(bucket) >= maximum:
        raise HTTPException(429, "Too many requests. Try again later.")
    bucket.append(current)


def _origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != settings.app_origin:
        raise HTTPException(403, "Request origin is not allowed.")


def _email(value: str) -> str:
    return value.strip().lower()


def _set_cookies(response: Response, session: str, csrf: str) -> None:
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(SESSION, session, max_age=max_age, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/api/v1")
    # The frontend reads this token on its app routes (for example /dashboard),
    # then sends it as a header to /api/v1. The cookie must cover both paths.
    response.set_cookie(CSRF, csrf, max_age=max_age, httponly=False, secure=settings.cookie_secure, samesite="strict", path="/")


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(SESSION, path="/api/v1", secure=settings.cookie_secure, httponly=True, samesite="lax")
    response.delete_cookie(CSRF, path="/", secure=settings.cookie_secure, httponly=False, samesite="strict")


def current_session(request: Request) -> sqlite3.Row:
    raw = request.cookies.get(SESSION, "")
    if not raw:
        raise HTTPException(401, "Sign in to continue.")
    with connection() as db:
        row = db.execute(
            """SELECT s.id AS session_id,s.user_id,s.csrf_hash,s.expires_at,
                      u.email,u.created_at,u.is_active
               FROM auth_sessions s JOIN users u ON u.id=s.user_id
               WHERE s.token_hash=? AND s.revoked_at IS NULL AND s.expires_at>?""",
            (digest(raw), now()),
        ).fetchone()
    if not row or not row["is_active"]:
        raise HTTPException(401, "Sign in to continue.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        _origin(request)
        cookie = request.cookies.get(CSRF, "")
        header = request.headers.get("x-csrf-token", "")
        if not cookie or cookie != header or digest(header) != row["csrf_hash"]:
            raise HTTPException(403, "CSRF validation failed.")
    return row


@app.get("/health", response_model=Message)
def health() -> Message:
    return Message(message="PHISHGUARD API is running.")


@app.post("/api/v1/auth/register", response_model=User, status_code=201)
def register(body: Credentials, request: Request, response: Response) -> User:
    _limit(request, "register", 5)
    _origin(request)
    email, timestamp, user_id = _email(str(body.email)), now(), str(uuid.uuid4())
    session, csrf = secret(), secret()
    try:
        with connection() as db:
            db.execute("INSERT INTO users(id,email,password_hash,created_at,updated_at) VALUES(?,?,?,?,?)",
                       (user_id, email, hash_password(body.password), timestamp, timestamp))
            db.execute("INSERT INTO auth_sessions(id,user_id,token_hash,csrf_hash,created_at,expires_at) VALUES(?,?,?,?,?,?)",
                       (str(uuid.uuid4()), user_id, digest(session), digest(csrf), timestamp, timestamp + settings.session_ttl_hours * 3600))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "An account with this email already exists.") from exc
    _set_cookies(response, session, csrf)
    return User(id=user_id, email=email, created_at=timestamp)


@app.post("/api/v1/auth/login", response_model=User)
def login(body: LoginBody, request: Request, response: Response) -> User:
    _limit(request, "login")
    _origin(request)
    email = _email(str(body.email))
    with connection() as db:
        user = db.execute("SELECT id,email,password_hash,created_at,is_active FROM users WHERE email=?", (email,)).fetchone()
    valid = verify_password(body.password, user["password_hash"] if user else _dummy_hash)
    if not user or not valid or not user["is_active"]:
        raise HTTPException(401, "Email or password is incorrect.")
    timestamp, session, csrf = now(), secret(), secret()
    with connection() as db:
        db.execute("INSERT INTO auth_sessions(id,user_id,token_hash,csrf_hash,created_at,expires_at) VALUES(?,?,?,?,?,?)",
                   (str(uuid.uuid4()), user["id"], digest(session), digest(csrf), timestamp, timestamp + settings.session_ttl_hours * 3600))
    _set_cookies(response, session, csrf)
    return User(id=user["id"], email=user["email"], created_at=user["created_at"])


@app.post("/api/v1/auth/logout", response_model=Message)
def logout(request: Request, response: Response, session: sqlite3.Row = Depends(current_session)) -> Message:
    with connection() as db:
        db.execute("UPDATE auth_sessions SET revoked_at=? WHERE id=? AND revoked_at IS NULL", (now(), session["session_id"]))
    _clear_cookies(response)
    return Message(message="Signed out.")


@app.get("/api/v1/me", response_model=User)
def me(session: sqlite3.Row = Depends(current_session)) -> User:
    return User(id=session["user_id"], email=session["email"], created_at=session["created_at"])


@app.post("/api/v1/auth/forgot-password", response_model=Message, status_code=202)
def forgot_password(body: EmailBody, request: Request) -> Message:
    _limit(request, "forgot-password", 5)
    _origin(request)
    email = _email(str(body.email))
    with connection() as db:
        user = db.execute("SELECT id FROM users WHERE email=? AND is_active=1", (email,)).fetchone()
    if user:
        timestamp, token, reset_id = now(), secret(), str(uuid.uuid4())
        with connection() as db:
            db.execute("DELETE FROM password_reset_tokens WHERE user_id=?", (user["id"],))
            db.execute("INSERT INTO password_reset_tokens(id,user_id,token_hash,created_at,expires_at) VALUES(?,?,?,?,?)",
                       (reset_id, user["id"], digest(token), timestamp, timestamp + settings.reset_ttl_minutes * 60))
        try:
            send_reset_email(email, token)
        except MailDeliveryUnavailable:
            with connection() as db:
                db.execute("DELETE FROM password_reset_tokens WHERE id=? AND used_at IS NULL", (reset_id,))
            log.warning("Password-reset email delivery unavailable; no token was logged.")
    return Message(message="If an active account matches and email delivery is configured, reset instructions will be sent.")


@app.post("/api/v1/auth/reset-password", response_model=Message)
def reset_password(body: ResetBody, request: Request) -> Message:
    _limit(request, "reset-password", 5)
    _origin(request)
    timestamp, email, token_hash = now(), _email(str(body.email)), digest(body.token)
    with connection() as db:
        reset = db.execute(
            """SELECT t.id,t.user_id FROM password_reset_tokens t JOIN users u ON u.id=t.user_id
               WHERE u.email=? AND t.token_hash=? AND t.used_at IS NULL AND t.expires_at>? AND u.is_active=1""",
            (email, token_hash, timestamp),
        ).fetchone()
        if not reset:
            raise HTTPException(400, "The reset link is invalid or expired.")
        db.execute("UPDATE users SET password_hash=?,updated_at=? WHERE id=?",
                   (hash_password(body.new_password), timestamp, reset["user_id"]))
        db.execute("UPDATE password_reset_tokens SET used_at=? WHERE id=?", (timestamp, reset["id"]))
        db.execute("UPDATE auth_sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                   (timestamp, reset["user_id"]))
    return Message(message="Password reset. Sign in with your new password.")


@lru_cache(maxsize=1)
def _url_detector():
    from ml.url_inference import URLDetector
    return URLDetector()


def _persist_analysis(user_id: str, analysis_type: str, result: dict) -> dict:
    response_result = dict(result)
    response_result["type"] = analysis_type
    classification = result["classification"]
    risk = result.get("risk_level", "needs_review")
    if risk not in {"high", "needs_review", "low"}:
        risk = "needs_review"
    findings = result.get("model_findings", {})
    # Persist categories/counts only. Model evidence may quote private user content.
    summary = {
        "finding_count": len(findings.get("evidence", [])) if isinstance(findings, dict) else 0,
        "has_decoded_qr": bool(result.get("decoded_qr_contents")),
        "model_id": result.get("model_id", "unknown"),
    }
    model_version = result.get("model_id", "unknown") + "@" + result.get("model_revision", "unknown")
    record_id, created = str(uuid.uuid4()), now()
    with connection() as db:
        db.execute(
            """INSERT INTO analysis_history
               (id,user_id,analysis_type,classification,risk_level,model_version,summary_json,created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (record_id, user_id, analysis_type, classification, risk, model_version, json.dumps(summary), created),
        )
    return {**response_result, "analysis_id": record_id, "risk_level": risk, "created_at": created}


def _run_model(callable_, *args):
    try:
        return callable_(*args)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise _inference_unavailable(exc, "Analysis") from None


def _inference_unavailable(exc: Exception, operation: str) -> HTTPException:
    # Only log our allowlisted diagnostic code. Provider bodies, credentials,
    # submitted URLs/messages, and image bytes must never reach application logs.
    code = getattr(exc, "diagnostic_code", None)
    if isinstance(code, str) and code.replace("_", "").replace("-", "").isalnum():
        log.error("%s unavailable (diagnostic_code=%s).", operation, code)
    else:
        log.error("%s unavailable (%s).", operation, type(exc).__name__)

    details = {
        "missing_api_key": "The analysis service is not configured. Contact the site administrator.",
        "groq_unauthorized": "Groq rejected the configured API key. Check the GROQ_API_KEY secret in Render.",
        "groq_billing_required": "Groq requires available credits or billing for this model.",
        "groq_model_forbidden": "This Groq account or API key does not have access to the selected model.",
        "groq_model_blocked_org": "Groq organization settings block this model. In Groq Console, go to Settings → Organization → Limits and allow openai/gpt-oss-120b.",
        "groq_model_blocked_project": "Groq project settings block this model. In Groq Console, open the API key's project, go to Settings → Projects → Limits, and allow openai/gpt-oss-120b.",
        "groq_model_not_found": "The configured Groq model is unavailable. Check GROQ_MODEL in Render.",
        "groq_quota_or_rate_limit": "The Groq quota or rate limit was reached. Check your Groq limits or try again later.",
        "groq_network_or_timeout": "Groq could not be reached in time. Please retry shortly.",
        "inference_busy": "The analysis service is busy. Please retry shortly.",
        "invalid_model_response": "The analysis provider returned an unreadable response. Please retry shortly.",
        "invalid_analysis_schema": "The analysis provider returned an unsupported response format. Please retry shortly.",
        "gemini_missing_api_key": "Screenshot analysis is not configured. The administrator must add GEMINI_API_KEY in Render.",
        "gemini_unauthorized": "Gemini rejected the configured API key. Check the GEMINI_API_KEY secret in Render.",
        "gemini_forbidden": "This Google AI Studio key or project does not have access to Gemini image analysis.",
        "gemini_bad_request": "Gemini could not process this screenshot request. Check the image and retry.",
        "gemini_model_not_found": "The configured Gemini model is unavailable. Check GEMINI_MODEL in Render.",
        "gemini_quota_or_rate_limit": "The Gemini free quota or rate limit was reached. Check your AI Studio limits or retry later.",
        "gemini_network_or_timeout": "Gemini could not be reached in time. Please retry shortly.",
        "gemini_server_error": "Gemini is temporarily unavailable. Please retry shortly.",
    }
    detail = details.get(code, "The analysis model is unavailable. See the Render application logs for its diagnostic code.")
    return HTTPException(503, detail)


@app.post("/api/v1/analyze/url")
def analyze_url(body: URLAnalysisRequest, request: Request, session: sqlite3.Row = Depends(current_session)) -> dict:
    _limit(request, "analyze-url", 20)
    result = _run_model(lambda: _url_detector().analyze(body.url))
    return _persist_analysis(session["user_id"], "url", result)


@app.post("/api/v1/analyze/message")
def analyze_message(body: MessageAnalysisRequest, request: Request, session: sqlite3.Row = Depends(current_session)) -> dict:
    _limit(request, "analyze-message", 20)
    from ml.message_inference import analyze_message as model_analyze
    result = _run_model(model_analyze, body.text)
    return _persist_analysis(session["user_id"], "message", result)


@app.post("/api/v1/analyze/screenshot/ocr")
async def analyze_screenshot_ocr(
    request: Request,
    file: UploadFile = File(...),
    session: sqlite3.Row = Depends(current_session),
) -> dict:
    _limit(request, "analyze-screenshot", 10)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(415, "Upload a PNG, JPEG, or WEBP screenshot.")
    contents = await file.read(8 * 1024 * 1024 + 1)
    await file.close()
    if not contents or len(contents) > 8 * 1024 * 1024:
        raise HTTPException(413, "Screenshot must be smaller than 8 MB.")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="phishguard-", suffix=suffix, delete=False) as temp:
            temp.write(contents)
            temp_path = Path(temp.name)
        from ml.screenshot_ocr import extract_screenshot_text
        result = await run_in_threadpool(extract_screenshot_text, temp_path)
        # OCR text/QR payloads are returned for review and never persisted.
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise _inference_unavailable(exc, "Screenshot OCR") from None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@app.post("/api/v1/analyze/screenshot/scan")
async def analyze_screenshot_image(
    request: Request,
    file: UploadFile = File(...),
    session: sqlite3.Row = Depends(current_session),
) -> dict:
    """Analyze screenshot pixels and extract text with hosted Gemini vision."""
    _limit(request, "analyze-screenshot-scan", 10)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(415, "Upload a PNG, JPEG, or WEBP screenshot.")
    contents = await file.read(8 * 1024 * 1024 + 1)
    await file.close()
    if not contents or len(contents) > 8 * 1024 * 1024:
        raise HTTPException(413, "Screenshot must be smaller than 8 MB.")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="phishguard-", suffix=suffix, delete=False) as temp:
            temp.write(contents)
            temp_path = Path(temp.name)
        from ml.gemini_image_inference import analyze_screenshot
        result = await run_in_threadpool(analyze_screenshot, temp_path)
        return _persist_analysis(session["user_id"], "screenshot", result)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise _inference_unavailable(exc, "Screenshot analysis") from None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@app.post("/api/v1/analyze/screenshot")
def analyze_reviewed_screenshot_text(
    body: MessageAnalysisRequest,
    request: Request,
    session: sqlite3.Row = Depends(current_session),
) -> dict:
    """Analyze user-reviewed OCR text; do not accept or save the original screenshot."""
    _limit(request, "analyze-screenshot-text", 20)
    from ml.message_inference import analyze_message as model_analyze
    result = _run_model(model_analyze, body.text)
    return _persist_analysis(session["user_id"], "screenshot", result)


def _history_row(row: sqlite3.Row) -> AnalysisRecord:
    return AnalysisRecord(
        id=row["id"], analysis_type=row["analysis_type"],
        classification=row["classification"], risk_level=row["risk_level"],
        model_version=row["model_version"], summary=json.loads(row["summary_json"]),
        created_at=row["created_at"],
    )


@app.get("/api/v1/history", response_model=list[AnalysisRecord])
def get_history(
    limit: int = 25,
    offset: int = 0,
    session: sqlite3.Row = Depends(current_session),
) -> list[AnalysisRecord]:
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(422, "Use a limit from 1 to 100 and a non-negative offset.")
    with connection() as db:
        rows = db.execute(
            """SELECT id,analysis_type,classification,risk_level,model_version,summary_json,created_at
               FROM analysis_history WHERE user_id=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?""",
            (session["user_id"], limit, offset),
        ).fetchall()
    return [_history_row(row) for row in rows]


@app.delete("/api/v1/history/{analysis_id}", response_model=Message)
def delete_history(
    analysis_id: str,
    session: sqlite3.Row = Depends(current_session),
) -> Message:
    with connection() as db:
        cursor = db.execute("DELETE FROM analysis_history WHERE id=? AND user_id=?", (analysis_id, session["user_id"]))
    if cursor.rowcount == 0:
        raise HTTPException(404, "Analysis record not found.")
    return Message(message="Analysis summary deleted.")


@app.get("/{frontend_path:path}", include_in_schema=False)
def frontend_fallback(frontend_path: str) -> Response:
    if frontend_path.startswith("api/") or frontend_path == "health":
        raise HTTPException(404, "Not found.")
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    raise HTTPException(404, "Frontend build is not installed.")
