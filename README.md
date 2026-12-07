# PHISHGUARD

PHISHGUARD is a phishing-awareness website with URL, email/SMS/chat, screenshot, OCR, and QR analysis. FastAPI calls Groq-hosted `openai/gpt-oss-120b` for URL and message text, and Gemini `gemini-3.1-flash-lite` for screenshot analysis and visual OCR. OpenCV decodes screenshot QR payloads locally. Supabase PostgreSQL stores accounts and compact scan history.

## Run locally

Requirements: Python 3.11 or 3.12, Node.js, a Groq API key, and a Gemini API key for screenshot analysis.

1. Install the Python app dependencies:

       python -m venv .venv
       .venv/Scripts/Activate.ps1
       python -m pip install -r ml/requirements-local.txt

2. Copy `backend/.env.example` to `backend/.env`. Set `GROQ_API_KEY`, `GEMINI_API_KEY`, and `DATABASE_URL` (the Supabase Session pooler URI for cloud data; leave it blank to use local SQLite). Keep all keys private.

3. Start the API:

       uvicorn backend.app.main:app --reload

4. In another terminal, start the website:

       cd frontend
       npm install
       npm run dev

   Open `http://localhost:5173` and register an account.

## Deploy on Render

The repository includes a Render Blueprint. Connect the repository in Render, then provide these secrets in the service environment:

- `GROQ_API_KEY`: create a key in the Groq console; keep it server-side and never put it in frontend code or GitHub.
- `GEMINI_API_KEY`: create a key in Google AI Studio; keep it server-side and never put it in frontend code or GitHub.
- `DATABASE_URL`: Supabase PostgreSQL Session pooler connection string.

Groq handles URL/message text; Gemini handles screenshot image analysis and OCR. Hosted-model free quotas can change or be exhausted; check both provider dashboards before relying on free access for ongoing public traffic.

## Analysis and privacy behavior

- URL analysis sends only the validated URL string to Groq. PHISHGUARD does not fetch, open, or follow it.
- Message text is sent to Groq; screenshot images are sent to Gemini. Models return categorical results and evidence, not calibrated probabilities.
- Screenshot OCR is model-generated and should be checked. OpenCV decodes QR contents locally; links are never opened automatically.
- PHISHGUARD history stores only classification, risk label, model ID, and coarse evidence counts. It does not store submitted URLs/messages, OCR text, QR contents, or screenshot files.
- Disclose that URLs/messages are processed by Groq and screenshots by Gemini. Gemini free-tier content may be used by Google to improve products; review the provider's terms before processing sensitive images.

## Model prompts

Separate prompts for URL, message, screenshot, and OCR analysis are documented in [model-prompts.md](documentation/model-prompts.md) and implemented in the Groq and Gemini inference modules under [ml](ml).
