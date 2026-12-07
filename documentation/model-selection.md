# PHISHGUARD model selection

**Active deployment decision:** Groq-hosted `qwen/qwen3.8-27b` for URL text, message text, screenshot analysis, and OCR. Use OpenCV in the backend for QR decoding. Use Render for the FastAPI/frontend service and Supabase PostgreSQL for account/history data.

## Why this runtime

- Groq documents Qwen3.8-27B as accepting text and image inputs with OCR and JSON output. [Vision docs](https://console.groq.com/docs/vision) · [Model details](https://console.groq.com/docs/model/qwen/qwen3.8-27b)
- Render can call Groq's HTTPS API; it does not need to load multi-billion-parameter weights onto its web instance.
- The hosted model is a different model/weight set from the previously selected local Qwen3-VL-8B. Free-tier limits and model pricing/access can change; check the Groq account's Limits/Billing pages before launch. [Rate limits](https://console.groq.com/docs/rate-limits)
- Inference content is sent to Groq. Groq says it does not retain inference inputs by default, with limited reliability/abuse-monitoring exceptions, and offers data-control settings. [Groq data controls](https://console.groq.com/docs/your-data)

## Task-specific model prompts

Four separate prompts target URL strings, received messages, screenshot threat analysis, and OCR transcription. They are defined in `ml/qwen3_vl_inference.py` and recorded in `documentation/model-prompts.md`.

## Boundaries and evaluation

- URL analysis is string-only. Do not fetch user-provided URLs from the Render backend; this avoids an SSRF path into private/internal network services.
- Screenshot analysis validates and uploads image bytes to Groq. OCR output and QR text are untrusted and user-reviewable. QR destinations are never opened.
- Responses use categorical risk only, not generated numerical confidence/probability.
- Qwen3.8-27B is general purpose, not trained on PHISHGUARD's own threat distribution. Benchmark on held-out examples and track precision/recall, false alarms, and missed threats before making accuracy claims.
- Historical XGBoost training remains for research; Stage 16 found weak cross-source transfer, so it is not used for active URL inference.
