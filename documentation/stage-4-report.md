# PHISHGUARD Stage 4 report

**Stage:** Analysis services and history integration  
**Status:** Routes and service wiring implemented; runtime use is gated by actual model availability. Stage 5 frontend was subsequently completed, and Stage 6 integration review found and fixed the CSRF cookie path described in the Stage 6 report.

## Delivered

- Authenticated URL analysis route wired to the XGBoost/SHAP inference adapter. It returns service unavailable while the trained artifact is absent.
- Authenticated message route wired to the pretrained Horizon-Labs model adapter. It returns service unavailable when model packages or weights are unavailable.
- Screenshot OCR upload route with 8 MB limit, file signature/image validation, temporary-file cleanup, and user review requirement.
- Separate screenshot analysis route that accepts user-reviewed OCR text and sends it through message analysis.
- User-scoped SQLite analysis history list and delete routes.
- History stores classification, risk, model version, and compact feature/tactic labels only; it does not store URLs, message text, screenshot bytes, or OCR text.
- Model errors return a clear service-unavailable response. No fixed/random predictions are generated.

## Limits

- At this Stage 4 handoff, Windows Application Control had blocked URL-model training, so URL analysis returned 503. Stage 9 later trained the model and verified the authenticated URL-analysis API; see `stage-9-report.md`.
- Horizon-Labs weights/dependencies and PaddleOCR have not been installed or run, so message/OCR routes are also not runtime-confirmed. They return an unavailable response if the required runtime is missing.
- The API and routes were not started and no tests were run in this stage.
- SMTP still requires configuration for password-reset delivery. CORS and database migrations remain future integration/deployment work.
- The risk label is intentionally cautious: predicted legitimate content maps to needs_review, not a guarantee of safety. Model score values are explicitly uncalibrated.

## Files changed or created

- backend/requirements.txt (added multipart dependency)
- backend/app/database.py (analysis history table)
- backend/app/schemas.py (analysis request/history contracts)
- backend/app/main.py (analysis, OCR, and history routes)
- backend/README.md (Stage 4 API/data handling notes)
- ml/__init__.py
- documentation/stage-4-report.md

At the Stage 4 handoff, model runtime and API behavior were still unverified. Later-stage progress is recorded in the corresponding reports.
