# PHISHGUARD Stage 1 summary

**Stage:** Requirements finalization and dataset/model research  
**Date:** 2026-12-06  
**Status:** Planning documents prepared and the recommended data/model/privacy choices accepted by the user. Stage 2 is authorized to begin.

## Workspace inspection

The project workspace contained no files or folders at inspection time. No README, source code, datasets, notebooks, saved models or existing documentation were found. The only project context was the previously reviewed synopsis and specification in the conversation.

## Findings and recommendations

- Keep the official stack: React/TypeScript, FastAPI, SQLite, XGBoost+SHAP for URL analysis, BERT-based message analysis, and PaddleOCR for screenshot text.
- URL dataset candidates: UCI PhiUSIIL (2024 donation, 235,795 rows, 54 mixed URL/webpage features, CC BY 4.0); UCI Phishing Websites (2015, 11,055 rows, 30 features, CC BY 4.0); and a dated PhishTank verified feed as independent current phishing positives. Exclude unavailable page/reputation features from an URL-only production model.
- Message data candidates: Phishing Email Curated Datasets from Zenodo (CC BY 4.0; its HF mirror reports 112,013 rows across seven files) and UCI SMS Spam Collection (5,574 rows, CC BY 4.0, spam/ham only). Neither consistently annotates social-engineering tactics.
- First message model to evaluate: Horizon-Labs/phishing-scam-detector-base (Apache-2.0, 307M, multilingual, fraud/spam/legitimate labels, reported quantized ONNX option). Evaluate local size/latency and independent data; separate rules identify tactics.
- OCR: pin PaddleOCR 3.x plus a compatible CPU PaddlePaddle 3.x build in a project environment. Verify wheel support on the chosen OS/Python before development. Use synthetic, manually curated screenshot fixtures because no clear, relevant screenshot corpus was verified.
- Use domain/source-aware and time-aware splits, deduplicate and resolve label conflicts, prevent feature/template leakage, and report standard classification metrics with support counts. No performance results were generated.
- Keep message text, complete URLs and screenshots out of permanent history and logs; retain result summaries only.

## Documents created

- `project-requirements.md`
- `dataset-research.md`
- `model-selection.md`
- `url-feature-specification.md`
- `preprocessing-and-evaluation.md`
- `data-privacy-and-retention.md`
- `stage-1-summary.md`

## User-selected planning choices

The user replied “yes” to the set of proposed choices; this is recorded as acceptance of the recommended options:

1. URL sources: UCI PhiUSIIL + UCI Phishing Websites comparison + dated PhishTank independent test.
2. Evaluate Horizon-Labs first for message analysis.
3. Keep summaries until the user deletes them.
4. Store URL analysis summaries only, with no URL string.

The user also designated `PHISHGUARD Cybersecurity UI Showcase.png` as the UI reference. Apply it in the frontend stage for visual direction (cream/brown/orange/teal palette, dashboard navigation, analysis/result panels); treat all numbers shown in the mockup as placeholders, not real results.

## Remaining decisions

1. Approve AURA/Zenodo and UCI SMS as message evaluation sources, with PII review and clear spam-versus-fraud mapping.
2. Confirm deployment/email provider before final auth-session and password-reset design.

## Work boundary

During Stage 1, only documentation was created. After the user accepted the recommended planning choices, Stage 2 was authorized to begin.

## Primary sources

- [UCI PhiUSIIL](https://archive.ics.uci.edu/dataset/967/phiusiil%26)
- [UCI Phishing Websites](https://archive.ics.uci.edu/dataset/327/phishing%20websites)
- [PhishTank developer data](https://phishtank.org/developer_info.php)
- [Zenodo Phishing Email Curated Datasets](https://zenodo.org/records/8339691)
- [AURA corpus mirror/card](https://huggingface.co/datasets/kudzaiprichard/aura-phishing-email-corpus)
- [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms)
- [Horizon-Labs model card](https://huggingface.co/Horizon-Labs/phishing-scam-detector-base)
- [PaddleOCR installation](https://www.paddleocr.ai/main/en/version3.x/installation.html)
