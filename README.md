# PHISHGUARD

PHISHGUARD is a phishing-awareness website with URL, email/SMS/chat, screenshot, OCR, and QR analysis. FastAPI calls Groq-hosted Qwen3.8-27B for text and image analysis. OpenCV decodes screenshot QR payloads in the backend. Supabase PostgreSQL stores accounts and compact scan history.

## Run locally

Requirements: Python 3.11 or 3.12, Node.js, and a Groq API key with access to the selected model.

1. Install the Python app dependencies:

       python -m venv .venv
       .venv/Scripts/Activate.ps1
       python -m pip install -r ml/requirements-local.txt

2. Copy `backend/.env.example` to `backend/.env`. Set `GROQ_API_KEY` from your Groq console. Set `DATABASE_URL` to the Supabase Session pooler URI for cloud data; leave it blank to use local SQLite. Keep both values private.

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
- `DATABASE_URL`: Supabase PostgreSQL Session pooler connection string.

The blueprint selects `qwen/qwen3.8-27b`. Hosted-model free quotas can change or be exhausted; check your Groq account limits and pricing before relying on it for ongoing public traffic.

## Analysis and privacy behavior

- URL analysis sends only the validated URL string to Qwen. PHISHGUARD does not fetch, open, or follow it.
- Message and screenshot inputs are sent to Groq for inference. Qwen returns categorical results and evidence, not a calibrated probability.
- Screenshot OCR is model-generated and should be checked. OpenCV decodes QR contents separately; links are never opened automatically.
- PHISHGUARD history stores only classification, risk label, model ID, and coarse evidence counts. It does not store submitted URLs/messages, OCR text, QR contents, or screenshot files.
- Groq says inference inputs are not retained by default, with limited reliability/abuse logging exceptions; configure Groq data controls if needed and disclose hosted processing to users.

## Model prompts

Separate prompts for URL, message, screenshot, and OCR analysis are documented in [model-prompts.md](documentation/model-prompts.md) and implemented in [qwen3_vl_inference.py](ml/qwen3_vl_inference.py).
