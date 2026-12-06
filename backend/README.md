# PHISHGUARD backend

The backend provides FastAPI, SQLite for local development, PostgreSQL for hosted deployment, account registration/sign-in/out, opaque sessions, CSRF protection, password recovery when SMTP is configured, protected analysis routes, OCR review, and per-user history. The URL route uses the trained XGBoost/SHAP artifact in `ml/artifacts/url/`. Message and screenshot analysis remain fail-closed until their model runtimes and weights are installed.

## Local setup

For backend-only setup, Python 3.11 or 3.12 is recommended:

    python -m venv backend/.venv
    backend/.venv/Scripts/Activate.ps1
    python -m pip install -r backend/requirements.txt
    Copy-Item backend/.env.example backend/.env
    uvicorn backend.app.main:app --reload

For URL inference, install `backend/requirements-render.txt` from the repository root. The deployment dependency list is intentionally lean; it does not install the large message-model runtime.

Set environment values before starting. SQLite is created at backend/phishguard.sqlite3 and ignored by Git unless `DATABASE_URL` is supplied, in which case PostgreSQL is used. Local HTTP uses SESSION_COOKIE_SECURE=false; production must use HTTPS and secure cookies.

Configure SMTP to deliver password resets. Missing or failing SMTP returns the same generic response for existing and unknown accounts, removes the unusable token, and never logs the reset link.

## Routes

- GET /health
- POST /api/v1/auth/register
- POST /api/v1/auth/login
- POST /api/v1/auth/logout (session and X-CSRF-Token required)
- GET /api/v1/me
- POST /api/v1/auth/forgot-password
- POST /api/v1/auth/reset-password
- POST /api/v1/analyze/url
- POST /api/v1/analyze/message
- POST /api/v1/analyze/screenshot/ocr (returns editable OCR text; does not save the image/text)
- POST /api/v1/analyze/screenshot (analyzes user-reviewed OCR text)
- GET /api/v1/history
- DELETE /api/v1/history/{analysis_id}

Registration/login set an HttpOnly session cookie scoped to `/api/v1` and a readable CSRF cookie scoped to `/`. The frontend reads the CSRF value on its pages and sends it in `X-CSRF-Token` for authenticated state-changing requests. Each analysis call requires authentication.

The history table stores only classification, risk label, model version, and a compact feature/tactic summary. It never stores the submitted URL, message, uploaded image, or OCR text.

## Security boundaries

Passwords use Python scrypt. Session/reset secrets use secrets and only SHA-256 digests are stored. SQL uses bound parameters. The in-process rate limiter is only a development safeguard; production needs a trusted proxy or shared limiter. CORS and migrations are deferred. URL analysis returns a real XGBoost/SHAP result when the trained artifact and ML-capable Python environment are present. Message and screenshot analysis return an unavailable error until their real packages and weights are ready; there is no placeholder prediction path.
