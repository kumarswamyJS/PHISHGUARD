# PHISHGUARD Stage 6 report

**Stage:** Frontend/backend integration hardening  
**Status at Stage 6 handoff:** Static integration review only. Stage 7 later added focused checks and completed a local authentication smoke flow; see `stage-7-report.md`.

## Issue found and fixed

The backend set the readable CSRF cookie with `Path=/api/v1`, while the React app reads `document.cookie` from pages such as `/dashboard`. Browsers do not expose that cookie on those page paths, so authenticated state-changing requests could omit `X-CSRF-Token` and be rejected with 403. The CSRF cookie now uses `Path=/`, allowing the UI to read it and send the header to `/api/v1`; logout clears the cookie at that same path. The HttpOnly session cookie remains scoped to `/api/v1`.

## Report and setup corrections

- Updated the backend README to describe the routes that now exist and document cookie scopes.
- Updated older stage reports that incorrectly said later stages had not started or that Stage 4 routes/history did not exist. They now retain their historical status while pointing to later work.
- Clarified that frontend source was implemented, but not installed, built, or runtime-verified.

## Current limits

- This was a source-level review only. The cookie behavior has not been exercised in a browser, and the API/frontend have not been run together.
- At the Stage 6 handoff, the URL artifact was absent. Stage 9 subsequently trained it and verified the URL route. Message-model/OCR runtime paths remain unconfirmed and unavailable.
- SMTP delivery requires configuration. CORS and database migrations remain deployment work.

## Files changed

- `backend/app/main.py`
- `backend/README.md`
- `documentation/stage-2-report.md`
- `documentation/stage-3-report.md`
- `documentation/stage-4-report.md`
- `documentation/stage-5-report.md`
- `documentation/stage-6-report.md`

This report records the Stage 6 handoff. The final evaluation and project limits are recorded in Stage 7.
