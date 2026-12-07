# Stage 18 report — Groq-hosted inference for Render

## Completed

- Replaced the active Ollama/local inference path with Groq Chat Completions using `qwen/qwen3.8-27b` for URL text, email/SMS/chat text, screenshot threat analysis, and image OCR.
- Added distinct URL, message, screenshot, and OCR prompts. They ask for evidence-based categorical results, treat all supplied content as untrusted, and do not accept invented reputation or calibrated numeric scores.
- URL analysis accepts only a validated URL string. The backend does not fetch, resolve, open, or follow it.
- Screenshot QR payloads are decoded locally with OpenCV, passed as untrusted text for assessment, and returned separately; the application does not follow those links.
- Added server-side `GROQ_API_KEY`, model and timeout configuration, Render blueprint variables, and deployment documentation. Production startup requires the Groq key and cloud database configuration.
- Updated the UI and docs to disclose that scan input is sent to Groq. PHISHGUARD history stores compact summaries rather than raw input.
- Added full prompt text in [model-prompts.md](model-prompts.md). Updated [project-requirements.md](project-requirements.md) and [model-selection.md](model-selection.md) to record the active deployment decision.
- Made structured response validation tolerate harmless extra JSON fields while rejecting missing required fields, unsupported categories, and malformed evidence.

## Deployment still needs your accounts

1. Create a Groq API key in your Groq account and add it to the Render service as the secret `GROQ_API_KEY`. Do not paste the key into chat or commit it to GitHub.
2. Set `DATABASE_URL` in Render to your Supabase PostgreSQL connection string. Treat that password as secret; if it has been shared publicly or in chat, rotate it in Supabase before deployment.
3. Push this repository to the configured GitHub repository and deploy the Render web service from `render.yaml` (or trigger a deploy if the service is already connected).
4. Confirm `/health`, account registration/sign-in, and each analysis route after deployment.

The model's free quotas and rate limits depend on the current Groq account/model policy; the app returns an unavailable error on quota exhaustion instead of inventing a scan result. Review the Groq console's current limits before relying on it for public traffic.

## Scope and verification

This prepares the code and deployment configuration; it does not publish the site or configure external accounts. No automated tests or frontend build were run in this stage. The Groq model is general-purpose and has not been evaluated on a held-out PHISHGUARD dataset, so its classifications are advisory and can be wrong.
