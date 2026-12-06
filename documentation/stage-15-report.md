# Stage 15 report — free cloud deployment preparation

**Status:** Complete. The repo is pushed to GitHub and the Render service is live with Supabase PostgreSQL.

## Changes

- Added a PostgreSQL connection path using psycopg, parameter translation, dictionary rows, SSL, and the existing schema. SQLite remains the local default. Production now refuses to start without `DATABASE_URL`.
- Added `render.yaml` for a free Render web service, health checks, Vite production build, and a private Supabase connection variable.
- The FastAPI service serves the built React application and its assets from the same origin, so the existing relative API requests and session cookies work together.
- Added a lean Render dependency set for the URL detector. The much larger message model is not installed on the free tier; message and screenshot routes continue to fail closed.
- Updated setup instructions and `.gitignore` for secrets, local databases, generated frontend output, and dependency folders.

## Verification

- `python -m compileall -q backend/app` completed successfully.
- `npm --prefix frontend run build` completed successfully (TypeScript and Vite; 1,592 modules bundled).
- Git staging contains 87 project files. The staged file scan excluded `.env` files, local databases, raw datasets, `node_modules`, and generated frontend output.

## Deployment follow-through

1. Pushed the repository to `https://github.com/kumarswamyJS/PHISHGUARD.git` on `main`.
2. Connected Render to the repository and configured Supabase's Session Pooler URI as the secret `DATABASE_URL`.
3. Resolved the startup connection issue; the latest logs confirm PostgreSQL connection and startup schema initialization succeeded.
4. Render logs confirm a successful build, application startup, `GET /health` returning 200, and the homepage returning 200. Account registration, login, URL analysis, and history still need user-flow verification.

This is a free-tier demo setup. Render sleeps when idle and has an ephemeral filesystem; Supabase free projects may pause after inactivity and have storage/availability limits. The current URL classifier has documented cross-dataset accuracy limits and must not be marketed as dependable production phishing protection. Password recovery email is not configured because Render's free instance cannot send using standard SMTP ports.
