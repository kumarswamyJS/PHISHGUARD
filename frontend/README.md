# PHISHGUARD frontend

React + TypeScript + Vite interface for PHISHGUARD.

## Run locally

1. Configure `GROQ_API_KEY` and start the FastAPI backend at `http://127.0.0.1:8000`.
2. In a second terminal:

       cd frontend
       npm install
       npm run dev

3. Open `http://localhost:5173`.

Vite proxies `/api` and `/health` to the backend. Set `APP_ORIGIN` to the app origin.

## Analysis pages and privacy

- URL scans send the URL text to Groq and never open it.
- Message scans send the text to Groq for inference.
- Screenshot scans send image bytes to Groq for visual analysis and OCR; QR payloads are decoded separately by the backend and displayed for review.
- PHISHGUARD history stores compact summaries only. The UI tells users that scan content is sent to Groq and not retained in PHISHGUARD history.
