# PHISHGUARD Stage 3 report

**Stage:** Backend foundation  
**Status:** Code foundation implemented; not runtime-verified at this stage. Stage 4 and later stages were completed afterward; see their reports.

## Delivered

- FastAPI health, registration, login, logout, current-user, password-reset request and reset-password routes.
- SQLite tables for users, sessions and one-time reset tokens; foreign keys and indexes included.
- Scrypt password hashes; random session/reset secrets with only SHA-256 digests stored.
- HttpOnly session cookie, CSRF cookie/header validation, origin checks, generic login/reset-request responses, and an in-process rate limiter.
- SMTP password-reset adapter, environment template, setup notes and Git ignores for local secrets/database.

## Limits

- Dependencies are listed but were not installed in the prior restricted ML environment; API was not started and no tests were run.
- SMTP must be configured before password recovery can deliver email.
- The in-process rate limiter is not sufficient for multi-worker production; use a trusted proxy/shared limiter.
- CORS and migrations were not part of this stage. Analysis routes and history were added in Stage 4.
- At the Stage 3 handoff, URL-model training was blocked by Windows Application Control; message-model inference and PaddleOCR were not run. Stage 9 later trained the URL model and verified its API route; message/OCR remain unavailable.

## Files created

- backend/requirements.txt
- backend/.env.example
- backend/app/__init__.py
- backend/app/config.py
- backend/app/database.py
- backend/app/security.py
- backend/app/mailer.py
- backend/app/schemas.py
- backend/app/main.py
- backend/README.md
- documentation/stage-3-report.md

This is the historical Stage 3 handoff; later work is recorded in the subsequent stage reports.
