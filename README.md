# PHISHGUARD

PHISHGUARD is a phishing awareness web app with accounts, URL analysis, and a private analysis history. The current URL analysis route runs the included XGBoost model. Message and screenshot model analysis remain unavailable until their model runtimes are ready; these routes do not return fabricated predictions.

## Local development

- Backend: `python -m pip install -r backend/requirements-render.txt` then `uvicorn backend.app.main:app --reload`
- Frontend: `cd frontend`, `npm ci`, `npm run dev`
- Local development uses SQLite unless `DATABASE_URL` is set.

## Free Render + Supabase setup

1. Create a Supabase project and copy its **Session pooler** PostgreSQL connection URI. Use the pooler URI because Render's free instances may not have IPv6 connectivity to Supabase's direct database endpoint. Keep the URI private.
2. Push this repository to GitHub, then create a Render Blueprint from the repository. `render.yaml` builds the Vite frontend and FastAPI backend as one service.
3. In Render, set the service's secret `DATABASE_URL` to the Supabase connection URI. The app requires SSL and creates its tables at startup.
4. After the first deploy, open the Render service URL and register an account. Use that same site for testing.

The free Render service sleeps when idle and has an ephemeral filesystem. Supabase is therefore the persistent database; uploaded screenshots are not retained. Free tier availability and quotas can change. Password reset email is not enabled for Render because its free instances cannot use ordinary SMTP ports; use an account password you can retain while testing.

## Notes on model support

Only URL model inference is included in the lean Render dependency set. URL model evaluation reports in `ml/artifacts/url/` should be reviewed before presenting this as a production security product. A model score is advisory and can be wrong. Message and screenshot analysis are not represented as working features yet.
