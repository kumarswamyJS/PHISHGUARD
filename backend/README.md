# PHISHGUARD backend

FastAPI provides authentication, password recovery, analysis routes, and per-user history. URL, message, and screenshot inference calls Groq's hosted `qwen/qwen3.8-27b` model. Screenshot QR contents are decoded by OpenCV in the API service. PostgreSQL is used when `DATABASE_URL` is set; otherwise development uses SQLite.

## Local setup

From the repository root:

    python -m pip install -r ml/requirements-local.txt
    Copy-Item backend/.env.example backend/.env
    uvicorn backend.app.main:app --reload

Set `GROQ_API_KEY` in `backend/.env`. Add the Supabase Session pooler URI as `DATABASE_URL` for cloud PostgreSQL. Local HTTP uses `SESSION_COOKIE_SECURE=false`; use HTTPS and secure cookies for hosted production.

## Analysis routes

- `POST /api/v1/analyze/url`: validates and analyzes the URL string only. It never fetches or follows it.
- `POST /api/v1/analyze/message`: analyzes email/SMS/chat text.
- `POST /api/v1/analyze/screenshot/scan`: sends a bounded image to Groq, extracts visible text, and decodes QR payloads locally.
- `POST /api/v1/analyze/screenshot/ocr`: extracts image text and decodes QR payloads for review.
- `POST /api/v1/analyze/screenshot`: analyzes corrected screenshot text as a message.
- `GET /api/v1/history`, `DELETE /api/v1/history/{analysis_id}`.

Analysis requires an authenticated session and CSRF token on state-changing requests. History stores only classification, risk level, model identifier, and coarse evidence counts. It does not store raw submitted text, URLs, OCR output, QR contents, or screenshot files.

## Hosted inference configuration

Set `GROQ_API_KEY` as a server-side secret and optionally set `GROQ_MODEL` or `GROQ_TIMEOUT_SECONDS`. Production startup fails if the Groq key or `DATABASE_URL` is missing. Never put the key in frontend variables, source control, or a user-visible response. Groq free quotas can return HTTP 429 when exhausted; the app fails closed and returns an unavailable response.
