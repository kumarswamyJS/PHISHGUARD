# Model selection and runtime plan

**Stage boundary:** research only. No model weights were downloaded and no training or inference was run.

## URL classification: XGBoost is mandatory

The synopsis selects XGBoost. Train it from allowed labeled data and a feature schema shared by training and inference; do not replace it with a transformer. XGBoost is appropriate for structured URL-derived features and supports TreeSHAP explanations. SHAP must explain the exact loaded model and the feature vector actually submitted. It cannot explain features absent from the live path.

The ready-made [TinyBERT URL Detection model](https://huggingface.co/songhieng/TinyBERT-URL-Detection-1.0) is MIT-licensed and classifies a raw URL string, but is a separate transformer classifier. It is not selected as the production model because the project explicitly requires XGBoost; it could be a comparison baseline only if approved. Its card warns that it can falsely flag less popular benign sites and may miss phishing behind clean-looking URLs.

## Message model candidate comparison

| Candidate | Card facts | Assessment |
|---|---|---|
| [Horizon-Labs/phishing-scam-detector-base](https://huggingface.co/Horizon-Labs/phishing-scam-detector-base) | Apache-2.0; 307M parameters; card describes mmBERT-base-derived multilingual encoder, 37 languages, labels `fraud`, `spam`, `legitimate`; quantized ONNX file is listed as 641 MB. Card reports several held-out phishing/spam/smishing evaluations and documents false-positive limitations. | Preferred candidate to evaluate first: directly targets scams/phishing and handles multiple message languages. It is a sizeable model for an 8 GB laptop, so assess memory/latency with CPU ONNX quantization. It does not return individual social-engineering tactics. Treat the model-card metrics as author-reported benchmark results, not PHISHGUARD results. |
| [ealvaradob/bert-finetuned-phishing](https://huggingface.co/ealvaradob/bert-finetuned-phishing) | Apache-2.0 BERT phishing classifier; model card labels it English and trained/evaluated for phishing. The Horizon model card's comparison table includes this model and cautions about false positives on some non-English smishing tests. | Useful English-only comparison if the primary multilingual model is too large or local evaluation is weaker. Validate exact labels, training data, tokenizer, file size and full model card before deciding. |
| [songhieng/roberta-phishing-content-detector-6.0](https://huggingface.co/songhieng/roberta-phishing-content-detector-6.0) | Existing phishing-content detector surfaced in the URL TinyBERT card as content-based companion. | Investigate only as a content-classification comparison; RoBERTa is not the selected candidate if the specification requires a BERT-based model. Confirm model card/license before use. |

### Recommendation and caveats

Evaluate Horizon-Labs first, subject to a locally runnable smoke test and independent project evaluation; keep the BERT-based stack preference visible and get approval for the card's mmBERT-base-derived architecture if the academic requirement means canonical BERT specifically. The model distinguishes fraud, spam and legitimate content; it does not explicitly classify urgency, authority impersonation, intimidation, secrecy, or payment pressure as independent labels. Implement those as a separately versioned, transparent rule layer unless separately annotated training data is approved. Show `model_findings` and `rule_findings` distinctly.

Pretrained weights are freely downloadable under Apache-2.0 per the card, but compute is not the same as a hosted free inference service. The card provides local Transformers and quantized ONNX usage paths. At 307M parameters, plan for memory and cold-start checks; its quantized ONNX file is 641 MB, aside from runtime, tokenizer and caches. Pin an immutable revision and checksum before later implementation.

## OCR selection

Use the current stable PaddleOCR 3.x general OCR pipeline with a lightweight mobile detector/recognizer for the laptop CPU path; pin an exact compatible PaddleOCR, PaddleX and PaddlePaddle CPU combination during implementation. Official docs state PaddleOCR 3.x requires Python 3.9 or newer and PaddlePaddle 3.0+ for that inference backend. The repo advertises Python 3.8+ for base package in current metadata while optional groups need Python 3.9+; use the project's Python 3.11+ target, then verify actual wheel availability for the chosen OS. [Installation guide](https://www.paddleocr.ai/main/en/version3.x/installation.html) · [CPU quick start](https://www.paddleocr.ai/main/en/quick_start.html)

Use CPU to start; no GPU is required for a mini-project demonstration, though latency will depend on image size and model choice. Accept a small explicit set of raster formats (e.g. JPEG/PNG) after content sniffing and successful decode; normalize orientation and cap dimensions/bytes. Verify exact format behavior in the pinned runtime. OCR may omit tiny, blurred, stylized, rotated, or low-contrast text and may confuse characters in URLs. Always expose extracted text and allow edits. PaddleOCR supports local pretrained models, with model files downloaded/cached on first use unless provisioned locally.

## Evaluation gate before selection

Compare model outputs on held-out and source-separated message samples; track per-class precision, recall, F1, confusion matrix and false-positive rate. Inspect the effect of thresholds and define a caution state. Measure peak RAM, cold start and per-message CPU latency. Do not fine-tune unless a suitable legally reusable labeled set, compute budget and evaluation split are approved.
