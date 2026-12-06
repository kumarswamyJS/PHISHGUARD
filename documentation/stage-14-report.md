# PHISHGUARD Stage 14 report

**Stage:** URL-model feature ablation and split-leakage correction  
**Status:** Three isolated candidates trained and compared. The best candidate is selected by validation only, but none is promoted because the Stage 13 cross-dataset results remain poor and no fresh external test has been run for these candidates.

## Errors reviewed and corrected

- Stage 13 showed that v1 and v2 still flag most benign URLs from an independent labeled cohort. Stage 14 tested whether path/lure-word features and scheme features were carrying brittle shortcuts.
- The training split grouped exact hostnames but treated `www.example.com` and `example.com` as different, even though v2 canonicalizes `www.` away in its features. `ml/train_url_model.py` now groups those variants together via the existing no-network evaluation hostname normalizer.
- Inference previously required every model to use all 25 features. It now accepts a validated subset schema, allowing v3 ablation candidates to be loaded and explained while keeping the v1/v2 feature extractors intact.
- The Stage 13 evaluator now selects the feature columns listed in each artifact schema, so it can score a future subset-feature model without silently misaligning columns.

## Training and selection

Reused the UCI PhiUSIIL source and the corrected normalized-host split. All three candidates share the same train/validation/test indices and XGBoost settings. The threshold for each candidate was selected on validation only to maximize phishing recall subject to a 0.5% validation false-positive-rate cap.

| Candidate | Features retained | Validation recall at selected threshold | Validation FPR | Test recall | Test FPR |
|---|---:|---:|---:|---:|---:|
| Full v2 | 25 | 94.11% | 0.486% | 94.35% | 0.473% |
| Path neutral | 22 | 93.86% | 0.477% | 94.12% | 0.451% |
| Format neutral | 20 | 93.44% | 0.500% | 93.75% | 0.473% |

The path-neutral candidate removes `path_length`, `path_segment_count`, and `has_suspicious_keyword`. Format-neutral also removes `uses_http` and `uses_https`. The full v2 feature set narrowly won the validation selection rule, so it is recorded as the internal winner. The test split was not used to choose it.

These results show the ablation does not fix the model’s cross-source failure on its own. A good result on the same source is not enough; Stage 13 already showed that transfer is poor. The existing UI/API default remains the v1 model, and all Stage 14 artifacts remain isolated.

## Artifacts and verification

- `ml/train_url_ablation.py` trains all candidates from the fixed split and records thresholds/metrics.
- `ml/artifacts/url-stage14/ablation_summary.json` records the validation-only winner and all comparisons.
- Candidate model directories: `ml/artifacts/url-stage14/full_v2/`, `path_neutral/`, and `format_neutral/`.
- `python -m py_compile ml/url_inference.py ml/train_url_model.py ml/train_url_ablation.py ml/evaluate_url_stage13.py` completed successfully.
- Inference smoke checks loaded v1 plus both v3 subset candidates, returned the expected version/threshold, and produced eight SHAP contributions for the submitted URL.
- No fresh external source was used for selecting these candidates or thresholds.

## Next stage

Stage 14 is complete. Stage 15 should evaluate the frozen Stage 14 candidates on a genuinely fresh labeled source that has not informed feature or threshold decisions. Do not promote the validation winner until that cross-source check passes the agreed error targets. Stop here and wait for the user's direction before Stage 15.
