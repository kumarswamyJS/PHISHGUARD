# PHISHGUARD frontend — Stage 5

React + TypeScript + Vite + Tailwind CSS. The interface follows the supplied showcase: warm cream surfaces, dark-brown navigation and hero, orange primary actions, teal active states, rounded analysis cards, dashboard and result panels.

## Start locally

1. Start the backend from the repository root at http://127.0.0.1:8000.
2. In a second terminal, run:

       cd frontend
       npm install
       npm run dev

Vite proxies /api and /health to the backend. The API origin should match APP_ORIGIN in the backend environment (default http://localhost:5173).

## Real-data behavior

- Dashboard counters and history come from the authenticated API; there are no sample counts.
- URL/message/screenshot forms call the Stage 4 endpoints. A model-not-ready response is displayed as an error, never as a guessed result.
- Screenshot OCR text is editable and is submitted to analysis only after review.
- User history displays and deletes the backend's compact summaries.
- SMTP recovery follows the backend's generic response and only sends email when SMTP is configured.

The browser app source is not runtime-verified yet. Stage 2's trained URL artifact and message/OCR model runtimes are still unavailable, so corresponding analysis calls will return the backend's service-unavailable response until those real models are ready.

## Build and preview checks

- `npm run build` performs the TypeScript check and creates the production bundle.
- `npm run dev` starts the local preview.
- This workspace pins the official `@rollup/wasm-node` package under Rollup's dependency name so Vite can bundle without Rollup's native Windows module. The WASM build is slower than native Rollup.
