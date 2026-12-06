# PHISHGUARD Stage 9 report

**Stage:** URL model training and API integration  
**Status:** A real URL model was trained, its SHAP output was generated, and an authenticated API smoke flow returned and saved a real result. This does not complete the independent evaluation, message/OCR models, browser visual QA, or deployment.

## Review corrections

- Stage 8's report was accurate at its handoff but no longer reflected current model status. It now distinguishes the URL model work completed here from the still-open message/OCR and visual QA work.
- Older stage reports that said no URL artifact existed now point to this later update instead of presenting the historical state as current.
- `ml/url_inference.py` and `ml/train_url_model.py` imported `url_features` as a top-level module. FastAPI imports the inference code as `ml.url_inference`, so that import failed. Both now import `ml.url_features` consistently. The training command in `ml/README.md` now uses module invocation.
- The training report wrote a placeholder string instead of the number of conflicting URL strings excluded. The pipeline now records `excluded_conflicting_url_strings`; a standard-library recount of the downloaded CSV confirmed the stored value of zero. The model metrics are unchanged.
- The staged project `.venv` could import NumPy but Windows Application Control blocked pandas' native extension. An existing Anaconda Python 3.13.9 install successfully imported pandas, NumPy, and scikit-learn. An Anaconda-backed venv was created for the model/server dependencies; no security controls were changed.

## Model and evaluation

- Dataset: UCI PhiUSIIL, CC BY 4.0, using URL strings and labels only.
- CSV SHA-256: `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`.
- Rows after URL duplicate/conflict cleanup: 235,370 (134,850 legitimate; 100,520 phishing).
- Split grouping: exact lowercased hostname, with 150,173 training, 37,683 validation, and 47,514 test rows. This is not full registrable-domain or independent-source grouping.
- Model: XGBoost 3.4.1, 400 trees, maximum depth 6, seed 42. The same URL-only feature extractor is used at train and inference time.
- Scores are uncalibrated at threshold 0.5; they are not confidence guarantees.

| Metric | Validation | Held-out test |
|---|---:|---:|
| Accuracy | 0.99509 | 0.99604 |
| Precision (phishing) | 0.99925 | 0.99897 |
| Recall (phishing) | 0.98928 | 0.99185 |
| F1 (phishing) | 0.99424 | 0.99540 |
| ROC-AUC | 0.99763 | 0.99797 |
| PR-AUC (average precision) | 0.99806 | 0.99845 |
| False positive rate | 0.00056 | 0.00078 |
| False negative rate | 0.01072 | 0.00815 |

Held-out confusion matrix (rows: actual legitimate/phishing; columns: predicted legitimate/phishing): `[[27001, 21], [167, 20325]]`. These are within-source hostname-held-out results, not evidence of performance on current or independent traffic.

## Artifacts created

- `ml/artifacts/url/url_xgb.json` — trained model (~1.02 MB)
- `ml/artifacts/url/feature_schema.json` — ordered inference feature schema
- `ml/artifacts/url/evaluation.json` — dataset provenance, split counts, limitations, and measured metrics
- `ml/artifacts/url/shap_global.json` — mean absolute SHAP contributions on 1,000 held-out examples
- `ml/artifacts/url/shap_example.json` — SHAP contributions for one held-out row, with its URL omitted

## Integration smoke result

The backend was started locally with the ML-capable environment. A temporary account registered successfully (201); authenticated URL analysis returned 200 with `url-xgb-v1`, eight SHAP feature contributions, and a `potentially_phishing` result; history returned one summary without the original URL/message fields; logout returned 200. The temporary smoke database was removed.

The synthetic probe `https://example.com/login` was classified `potentially_phishing` with raw score `0.999956` (uncalibrated). This is a warning that the model can overreact to lexical features on a benign-looking example. The result is not treated as a verified malicious URL. The false-positive case should be included in independent evaluation and threshold review before relying on this model.

## Remaining work

1. **Stage 10 follow-up:** independent source evaluation found a 90.46% false-positive rate on the weak Tranco benign proxy at threshold 0.5 and false positives on reserved example domains. See [Stage 10 report](stage-10-report.md). Treat this model as experimental until corrected and freshly tested.
2. Load and evaluate the pretrained message classifier; keep model classifications separate from tactic rules.
3. Install and exercise PaddleOCR on approved sample images.
4. Finish browser visual QA and run full frontend/backend flows after the model runtimes are available.
5. Prepare a reproducible combined environment and deployment settings; configure SMTP, HTTPS origin, production rate limiting, and database operations.

## Files changed or created

- `ml/train_url_model.py`
- `ml/url_inference.py`
- `ml/README.md`
- `backend/README.md`
- `ml/artifacts/url/*`
- `documentation/stage-2-report.md`
- `documentation/stage-4-report.md`
- `documentation/stage-5-report.md`
- `documentation/stage-6-report.md`
- `documentation/stage-7-report.md`
- `documentation/stage-8-report.md`
- `documentation/stage-9-report.md`

Stage 9 completed URL model training and API integration. Its original handoff requested a pause before Stage 10; Stage 10 has since been completed and its independent evaluation is documented in [Stage 10 report](stage-10-report.md).
