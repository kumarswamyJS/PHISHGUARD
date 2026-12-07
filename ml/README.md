# PHISHGUARD inference

## Active hosted model

Text analysis, screenshot vision, and model-based OCR call Groq's `qwen/qwen3.8-27b`. The model accepts text/images and supports JSON output. This is not the same set of weights as the previously selected local Qwen3-VL-8B. Set `GROQ_API_KEY` server-side; optionally configure `GROQ_MODEL` and `GROQ_TIMEOUT_SECONDS`.

The implementation uses the Groq OpenAI-compatible chat-completions API. Screenshots are validated locally, then sent to Groq as base64 image input. The API key is never sent to the browser. Groq quota exhaustion or service errors fail closed; no mock/placeholder result is returned.

## Task prompts

Distinct prompts are defined in `qwen3_vl_inference.py`: `URL_ANALYSIS_PROMPT`, `MESSAGE_ANALYSIS_PROMPT`, `SCREENSHOT_ANALYSIS_PROMPT`, and `OCR_PROMPT`. The prompt design and full text are also documented in `documentation/model-prompts.md`.

## URL and QR boundaries

- URL input is syntax-validated and analyzed as text. The backend does not fetch, resolve, open, or follow it.
- OpenCV decodes QR payloads from screenshots in the backend. The decoded content is passed to the screenshot prompt as untrusted evidence and shown to the user; the destination is never opened.
- Uploaded PNG/JPEG/WEBP images are validated for type, size, dimensions, and decoding. Temporary files are removed after processing.

## Privacy and evaluation

Groq receives message text, URL strings, and screenshot bytes for inference. The browser discloses hosted processing; PHISHGUARD history does not retain raw inputs, QR data, OCR text, or screenshots. Groq documents no default retention for inference, with limited reliability/abuse monitoring exceptions; review its [data controls](https://console.groq.com/docs/your-data).

Qwen3.8-27B is a general-purpose model, not a PHISHGUARD-trained phishing classifier. Its categories/explanations are uncalibrated and can be wrong. Evaluate held-out URLs, messages, webpage screenshots, text-message screenshots, and QR cases before making accuracy claims. Historical XGBoost scripts/artifacts remain for comparison; Stage 16 found weak transfer so XGBoost is not the active URL predictor.
