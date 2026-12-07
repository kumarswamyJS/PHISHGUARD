# PHISHGUARD backend

FastAPI provides authentication, password recovery, analysis routes, and per-user history. URL and message analysis use Groq's hosted `openai/gpt-oss-120b`; screenshot analysis and visual OCR use Gemini (`gemini-3.1-flash-lite`). Screenshot QR contents are decoded by OpenCV in the API service. PostgreSQL is used when `DATABASE_URL` is set; otherwise development uses SQLite.

## Local setup

From the repository root:

    python -m pip install -r ml/requirements-local.txt
    Copy-Item backend/.env.example backend/.env
    uvicorn backend.app.main:app --reload

Set `GROQ_API_KEY` and `GEMINI_API_KEY` in `backend/.env`. Add the Supabase Session pooler URI as `DATABASE_URL` for cloud PostgreSQL. Local HTTP uses `SESSION_COOKIE_SECURE=false`; use HTTPS and secure cookies for hosted production.

## Analysis routes

- `POST /api/v1/analyze/url`: validates and analyzes the URL string only. It never fetches or follows it.
- `POST /api/v1/analyze/message`: analyzes email/SMS/chat text.
- `POST /api/v1/analyze/screenshot/scan`: sends a bounded image to Gemini, extracts visible text, and decodes QR payloads locally.
- `POST /api/v1/analyze/screenshot/ocr`: sends the image to Gemini for OCR and decodes QR payloads locally.
- `POST /api/v1/analyze/screenshot`: analyzes corrected screenshot text as a message.
- `GET /api/v1/history`, `DELETE /api/v1/history/{analysis_id}`.

Analysis requires an authenticated session and CSRF token on state-changing requests. History stores only classification, risk level, model identifier, and coarse evidence counts. It does not store raw submitted text, URLs, OCR output, QR contents, or screenshot files.

## Hosted inference configuration

Set `GROQ_API_KEY` and `GEMINI_API_KEY` as server-side secrets. Optionally set `GROQ_MODEL`, `GEMINI_MODEL`, and provider timeout variables. Production startup requires the Groq key and `DATABASE_URL`; screenshot routes return a clear configuration message if the Gemini key is missing. Never put keys in frontend variables or source control. Provider free quotas can return HTTP 429 when exhausted; the app fails closed and returns an unavailable response. Gemini free-tier data-use terms apply to submitted screenshots.

If Groq returns a model permission error (HTTP 403), check the model allowlists at both the Groq organization and the API key's project level. Allow `openai/gpt-oss-120b`; organization restrictions override project settings.
