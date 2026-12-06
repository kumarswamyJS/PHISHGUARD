# PHISHGUARD Stage 2 report

**Stage:** AI/ML foundations and URL-model development  
**Status:** Partial; model training and inference remain incomplete. Stage 3 and later stages were subsequently implemented; see their reports.  
**Date:** 2026-12-06

## Work completed

- Added the XGBoost training/evaluation pipeline, deterministic URL-string-only feature extraction, SHAP explanation artifact generation, and strict URL inference loader.
- Added a real pretrained Horizon-Labs message-classifier adapter with separate transparent English tactic rules. It loads the real public model and reports an error if dependencies/model access are unavailable; it has no random or fixed-result fallback.
- Added a bounded screenshot-image validator and PaddleOCR 3.x CPU adapter. OCR output is marked for user review before message analysis.
- Added Stage 2 dependency notes and Git ignore rules for local dataset archives, raw data, environments and large model weights.
- Downloaded the UCI PhiUSIIL archive from the official UCI dataset page. Dataset archive SHA-256: `0A639FD03AEA6308C5B1C10C92AA23C2CE1505447A9137271865CD0BADC9A59A`.
- Extracted the CSV to `ml/data/raw/`, excluded from Git. A standard-library-only inventory confirmed 235,795 rows: 134,850 legitimate (`label=1`) and 100,945 phishing (`label=0`); 425 duplicate URL rows, 0 same-URL label conflicts, and 220,077 distinct lowercased hostnames. CSV SHA-256: `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`.
- Created a project-local Python 3.12 virtual environment and installed the required CPU training libraries.

## Blocker: model training did not run

The first training attempt stopped before data parsing or model fitting: Windows Application Control blocked the downloaded pandas native extension (`pandas._libs.offsets`) when imported from the project-local virtual environment (`ImportError: DLL load failed ... An Application Control policy has blocked this file`). No model artifact or evaluation metrics were produced. I did not try to bypass that operating-system policy.

The bundled pretrained message weights and PaddleOCR runtime were not downloaded or exercised. Their adapters are implemented, but those paths are not yet runtime-verified. The current message model is 307M parameters and needs a substantial local download/cache; an actual prediction must be confirmed after the environment issue and dependency setup are resolved.

## Files created in Stage 2

- `.gitignore`
- `ml/requirements-stage2.txt`
- `ml/README.md`
- `ml/url_features.py`
- `ml/train_url_model.py`
- `ml/url_inference.py`
- `ml/message_inference.py`
- `ml/screenshot_ocr.py`
- `documentation/stage-2-report.md`

## Important limitations

- The XGBoost training pipeline uses the same URL-only feature extractor at training and inference. It deliberately ignores the page-derived fields in PhiUSIIL. Because the source CSV provides labels/features from webpage collection, this URL-only model must be evaluated and is not assumed to match the dataset authors' results.
- The first planned split groups on exact hostname, not full registrable domain across every public suffix. The report must disclose this limitation until a vetted suffix parser or equivalent is added.
- No PhishTank temporal snapshot, second-dataset independent test, or message evaluation dataset was acquired in this stage.
- Model outputs are uncalibrated. The code marks them as such; do not present the scores as calibrated confidence.
- No fabricated or random predictions were introduced.

## Review follow-up

A static review after the first handoff tightened URL inference to reject whitespace/control characters, malformed URLs, non-HTTP(S) schemes, and missing hosts. The result also identifies SHAP contributions as raw model-margin (log-odds) values, not percentage points. Stage 9 later trained the URL model and verified inference; the current metrics and integration results are recorded in `stage-9-report.md`.

## Remaining Stage 2 work

URL model training, evaluation, SHAP artifacts, and URL API inference are now complete in Stage 9. Remaining ML work is to evaluate with independent temporal/domain data, load and evaluate the pretrained message checkpoint, and exercise OCR on approved synthetic samples.
