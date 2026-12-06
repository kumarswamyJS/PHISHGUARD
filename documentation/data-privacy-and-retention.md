# Data privacy and retention plan

## Principles

- Submitted URLs, message text and screenshots are untrusted and may contain private information.
- Do not visit URLs, execute files, load remote email resources or render user-controlled HTML.
- Keep message and image content transient. Save history summaries only.
- Do not expose submitted content in logs, analytics, exception traces or user history.
- State clearly that OCR and model predictions can be wrong and are not safety guarantees.

## Proposed handling

| Data | Processing | Persistence/retention recommendation |
|---|---|---|
| Password | Hash using a current, slow password-hashing scheme with per-password salt; never log | Store only hash and required account metadata until account deletion |
| Password reset token | Generate high-entropy random token; persist only hash; single-use and expiry | Delete/expire promptly after use or expiry |
| URL request | Parse and derive features in memory; redact query values from diagnostics | Do not store raw full URL. If history needs identification, store an approved sanitized host/path or a one-way digest with clear limitations |
| Message text | Classify in memory; avoid request-body logging | Do not store in history. Clear transient buffers after response; keep only output summary and model/rule versions |
| Screenshot upload | Validate/decode, run OCR, return preview/result | Process in a temporary location with restrictive permissions; delete immediately after OCR/result or within a short, documented maximum TTL if async processing is required |
| OCR extracted text | Return for user review; analyze reviewed text | Keep transient; do not persist raw OCR text. Persist only result summary |
| Analysis history | Store classification, risk band, compact explanation/recommendations and versions | User-owned rows only; provide deletion; choose a bounded account-history retention period before deployment |
| Security logs | Record timestamps, request IDs, result status, timing and safe error codes | Retain only as long as needed for operations; never include raw URLs/messages/image bytes or passwords/tokens |

## Application controls

- Verify file signature and decode with a safe image library; allow only required raster formats; impose byte/pixel limits; randomize temporary filenames and keep files outside the public web root.
- Authenticate every history request and include the authenticated user ID in every database predicate. Enforce foreign keys and least-privilege database access.
- Use HTTPS, secure HTTP-only same-site cookies or another reviewed session design, CSRF protection as appropriate, rate limits, CORS allow-list, generic auth errors and secret environment configuration.
- Do not include original inputs in API analytics or frontend error telemetry. Redact query parameters and PII from diagnostics.
- Set a retention window for accounts/history and temporary processing in product documentation; implement a deletion path and confirm backups/logs follow equivalent limits.

## Decisions still needed

**User-selected:** retain analysis summaries until the user deletes them; store summaries only for URL history (no domain/path or full URL). The application should provide an accessible delete control. Confirm the email delivery provider before designing password-reset delivery. These choices do not change the no-raw-content principle.
