# PHISHGUARD Stage 2 ML components

This folder contains real model pipelines, not placeholder or random predictions.

## URL model

The URL model is trained from the UCI PhiUSIIL CSV. The production feature vector is computed only from the submitted URL string; the source dataset contains page-derived columns that are intentionally ignored. Train with:

```powershell
python -m pip install -r ml/requirements-stage2.txt
python -m zipfile -e ml/datasets/phiusiil.zip ml/data/raw
python -m ml.train_url_model --input ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv
```

Training writes a small XGBoost JSON model, a feature schema, metrics, and provenance under `ml/artifacts/url/`. No probabilities are described as calibrated. The test split groups URLs by exact hostname; this is a useful first defense against same-host leakage but is not full registrable-domain grouping for every public suffix. The final report must preserve this limitation.

The v1 artifact was trained with XGBoost 3.4.1 in an Anaconda-backed Python 3.13.9 environment after the project venv's pandas native module was blocked by Windows Application Control. Stages 10–13 found poor cross-dataset transfer. Stage 14 trained isolated path-neutral and format-neutral feature ablations; Stage 16 evaluated those candidates on host-disjoint ISCX-URL2016 and PhishStorm corpora and found poor transfer/recall. None is promoted. Keep URL analysis experimental and do not present it as a reliable phishing verdict. See `documentation/stage-10-report.md` through `documentation/stage-16-report.md`.

Reproduce the frozen Stage 16 transfer evaluation after downloading the CC BY 4.0 source bundle files into the ignored `ml/data/raw/stage16_phishvn_transfer/` directory:

```powershell
python -m ml.evaluate_url_stage16
```

## Inference modules

- `ml/url_inference.py`: loads the trained XGBoost artifact and matching feature schema, then returns classification plus SHAP contributions. It selects the matching v1/v2 extractor and reads a validation-selected threshold when the model directory includes `inference_policy.json`.
- `ml/message_inference.py`: loads the public Horizon-Labs checkpoint through Hugging Face Transformers on CPU. The checkpoint has `fraud`, `spam`, and `legitimate` classes; it does not output tactic labels. English tactic rules are separate, explicit findings.
- `ml/screenshot_ocr.py`: validates a local raster image and runs PaddleOCR 3.x CPU inference. OCR is extraction only; the extracted text must be reviewed before message analysis.

## Model/data notes

The URL dataset archive was downloaded from UCI for the approved Stage 2 work and is excluded from Git. Its source, CC BY 4.0 attribution, and SHA-256 are recorded in `artifacts/url/evaluation.json` after training. Avoid distributing raw CSVs or user input. The message model's weights are not bundled; first inference requires approved dependencies and a Hugging Face download/cache. For reproducible deployment, set and record an immutable model revision before release.

## Limits

The PhiUSIIL source comprises URL and corresponding webpage features, while this inference path deliberately uses URL-only features. It must be evaluated as its own model pipeline; source-reported accuracy does not apply. See the Stage 9 through Stage 11 reports for source-separated results and remaining deployment limits.
