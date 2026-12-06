# PHISHGUARD project requirements

**Status:** Stage 1 planning; no application implementation has begun.

## Purpose

PHISHGUARD is an AI-assisted cybersecurity awareness platform for cautious analysis of URLs, message text, and text extracted from screenshots. It explains relevant signals and gives practical safety advice. It must not promise that an item is safe or malicious.

## Mandatory requirements

The official synopsis specifies these core technologies and outcomes:

- URL classification using an XGBoost model and URL characteristics.
- SHAP explanations that describe the actual XGBoost prediction.
- BERT-based message analysis for suspicious messages and social-engineering awareness.
- PaddleOCR screenshot text extraction, with a preview/review step before message analysis.
- A React web application and FastAPI backend.
- Evaluation of URL and message classification with precision, recall, F1 and confusion matrices.
- Understandable risk indications, warning signs and recommendations.

The project specification additionally requires registration and sign-in, email/password recovery, protected user data, SQLite history containing summaries only, a dashboard, awareness information, input validation, upload limits, safe errors, and no automatic navigation to submitted URLs.

## Functional requirements by module

### URL analysis

Accept a URL string; validate syntax; do not resolve, fetch, render, or execute it. Extract a versioned vector of lexical and structural features, call XGBoost, and explain the output with SHAP. Return classification, calibrated probability only if calibration is measured, explanation, recommendations, and model version. A single property such as HTTPS is never sufficient to declare a URL safe.

### Message analysis

Accept user-provided text. Run an evaluated pretrained text classifier. Separately run transparent tactic checks for urgency, impersonation, threats, secrecy, payment, requests for credentials or codes, suspicious links, and prize lures. Label findings as model output or rule output; do not claim the classifier predicts each tactic unless its labels establish that capability.

### Screenshot analysis

Accept a bounded image upload after checking file signature, MIME/type, dimensions and size. Run OCR without executing or rendering active content. Return OCR text, status and preview; allow correction before sending text to the message pipeline. Do not silently treat extracted text as correct.

### Accounts, history and awareness

Support registration, secure password hashing, sign-in/out, protected routes and one-time, expiring password reset tokens. Users can view only their own history summaries. Provide dashboard shortcuts and safety awareness information. Do not persist full messages or screenshot files in history.

## Technical boundaries

- Keep model training/evaluation separate from API inference code.
- Separate API routes, validation schemas, services and database entities.
- Persist only minimal summaries, versions and findings needed for history.
- Use environment configuration for secrets; never return them or log full user inputs.
- Do not introduce a third-party phishing lookup API as a replacement for the required XGBoost model.
- Do not fabricate data, confidence, explanations, or evaluation results.

## Recommendations (not yet approved requirements)

- Prefer a same-source grouped split for initial development, then a separate-source temporal or feed-based test for robustness.
- Use an application service layer so each analysis module has its own request/result schema.
- Use secure, HTTP-only, same-site session cookies for a same-origin web app, subject to deployment design.
- Add version identifiers for datasets, feature schema, classifier, OCR pipeline and tactic rules to every stored result.
- Use an uncertainty band only after validation data supports a threshold; define its policy explicitly.
- Treat the attached PHISHGUARD Cybersecurity UI Showcase image as a visual reference for the frontend stage. Its suggested visual language is warm cream surfaces, dark brown sidebar/hero areas, orange primary accents, teal action states, rounded cards, and dashboard plus analysis-result layouts. Adapt its sample figures and certainty displays to real system outputs; do not copy fabricated counts or risk percentages as functional data.

## User selections (interpreted from “yes” to the recommended options)

- URL data plan: UCI PhiUSIIL, UCI Phishing Websites for comparison, and a dated PhishTank feed for independent testing.
- Message model: evaluate Horizon-Labs first.
- History retention: keep result summaries until the user deletes them.
- URL history: store result summaries only; do not retain URL strings or URL parameters.

These selections resolve the Stage 1 approval items. If “yes” meant a different option for any item, the user can correct it before those choices are implemented.

## Remaining approval decisions

1. Approve AURA/Zenodo and the UCI SMS Collection as message evaluation sources, with personal-data review and clear spam-versus-fraud label mapping.
2. Confirm desired deployment platform/email provider before finalizing session and password-reset delivery details.

## Source basis

Official project synopsis: the attached mini-project synopsis presentation (November 2026). Model and dataset references are recorded in `dataset-research.md` and `model-selection.md`.
