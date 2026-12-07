# PHISHGUARD project requirements

**Active decision:** use Groq-hosted Qwen3.8-27B for analysis and deploy the web service on Render; retain Supabase PostgreSQL for cloud account/history storage. This supersedes the prior local-only model choice.

## Features

- URL inspection uses only the submitted string; never fetch, resolve, open, or follow user-provided URLs on the backend.
- Message analysis handles email, SMS, and chat text.
- Screenshot analysis uses image input and OCR; QR payloads are decoded separately with OpenCV and displayed without navigation.
- Use separate, task-specific prompts for URL, message, screenshot, and OCR. Treat supplied text and image contents as untrusted evidence and ignore embedded instructions.
- Return categorical results and grounded evidence, not an uncalibrated numerical score.
- Register/sign in, password recovery, protected per-user summaries, dashboard, and safety-awareness pages remain supported.

## Hosting and privacy

- Render hosts frontend and FastAPI. Groq key is a Render secret and is never exposed to the frontend or committed to source control.
- Supabase `DATABASE_URL` is configured as a Render secret for persistent history.
- URLs/messages/images are sent to Groq for inference. PHISHGUARD history must not store raw submitted URLs/messages, OCR output, QR payloads, or image files. Disclose hosted processing in the UI.
- If Groq key is missing, quotas are exhausted, or inference is unavailable, fail closed; do not fabricate predictions.

## Evaluation and safety

- Groq-hosted Qwen3.8-27B is general-purpose and not validated on the PHISHGUARD data distribution. Evaluate held-out URL/message/image samples before claiming performance.
- Keep the URL analyzer text-only to avoid server-side request forgery from arbitrary destination fetches.
- Validate screenshot type, bytes, and dimensions; delete temporary files after processing.
- The original project synopsis specified XGBoost, a BERT-family message model, and PaddleOCR. Later explicit user choices superseded those active model requirements; historical artifacts and reports remain for provenance.
