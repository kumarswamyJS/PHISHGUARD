# Stage 17 — Local Qwen3-VL integration

## Completed

- Routed URL and message analysis through one shared Qwen3-VL 8B model served by Ollama on the local machine.
- Added direct screenshot analysis, model-based text extraction, and local OpenCV QR decoding. Decoded payloads are included as untrusted evidence in screenshot assessment; the scanner never opens the decoded destination.
- Added constrained JSON output, fixed categorical risk mapping, input size/image validation, a single-request model lock, and clear fail-closed errors when Ollama/model setup is missing.
- Updated the screenshot UI to analyze the image itself and display the model findings, extracted text, and decoded QR contents. Users can correct extracted text and analyze it again.
- Kept Supabase PostgreSQL as an optional cloud database. History saves only the category, risk label, model ID, and coarse counts; it does not save raw URLs/messages, quoted evidence, OCR text, QR contents, or images.
- Added local installation configuration and setup documentation. Model weights stay in Ollama's cache, outside Git.
- Updated active requirements and model-selection documentation to reflect the user's later Qwen3-VL/Supabase decision; the initial XGBoost/BERT/PaddleOCR plan is marked superseded.

## Selected runtime

- Ollama model: `qwen3-vl:8b-instruct-q4_K_M`
- Local chat endpoint: `http://127.0.0.1:11434/api/chat`
- Local app dependencies: `ml/requirements-local.txt`
- QR decoder: OpenCV, also local

## Important limits

- This implementation is local inference, not a Render inference deployment. Render cannot reach Ollama running on a user's computer. Run the API and frontend locally; set `DATABASE_URL` to Supabase when cloud history is wanted.
- Model output is an advisory category, not a calibrated probability or guarantee.
- Exact OCR, especially URLs and QR payloads, still needs user review. QR decoding is a separate deterministic step.
- Qwen3-VL has been integrated but has not yet been evaluated against the PHISHGUARD held-out dataset. Do not claim production accuracy until that evaluation is complete.

## Verification status

No automated tests or frontend build were run in this stage. The diffs were reviewed manually. The first local run requires Ollama installed, the model pulled, Python packages installed, and the API/frontend started as described in the root README.

## Next stage

Run the selected model locally through representative URL, message, webpage screenshot, SMS screenshot, and QR examples; compare against held-out PHISHGUARD labels; record false positives and missed threats; then tune or revise prompts before calling the detector production-ready.
