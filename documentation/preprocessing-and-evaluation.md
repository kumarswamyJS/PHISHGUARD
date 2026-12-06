# Preprocessing and evaluation plan

**Stage 1 only:** no data was acquired and no metric has been computed.

## Dataset manifest and reproducibility

For each source, record official URL/DOI, license, retrieval date, version/snapshot, source file hashes, schema, label mapping, row counts before/after cleaning and transformation code revision. Fix and record Python/library versions and random seeds. Keep raw source data immutable and separate from derived data. Do not commit large or sensitive datasets without a deliberate license/privacy review.

## URL preparation

1. Parse label definitions and normalize to `phishing=1`, `legitimate=0`; reject unknown or contradictory labels.
2. Preserve the original input in a restricted research copy only if terms allow. Create a canonical URL for exact/near duplicate analysis: normalize scheme/host case, IDNA consistently, default ports and fragment policy; do not erase meaningful path/query differences indiscriminately.
3. Remove exact duplicates; flag canonical collisions and label disagreements for manual resolution rather than majority-voting silently.
4. Build only the approved URL-only feature vector. No missing-value imputation should be necessary for deterministic lexical fields; reject malformed inputs or encode genuinely missing fields consistently. Record UCI columns excluded due to page fetch/reputation dependence.
5. Report class counts and domain overlap. The same registrable domain can occur with multiple paths; group split by domain for generalization testing. Also keep a random stratified benchmark split for comparison, clearly marked as easier and potentially leaky.
6. Keep the dynamic, date-frozen phishing feed and a separately sourced benign set as independent temporal/source test data; no fitting or threshold tuning on this test.

## Message preparation

1. Normalize dataset-specific labels into explicit classes (`fraud/phishing`, `spam`, `legitimate`, `unknown`) without mapping spam to phishing by default.
2. Remove exact and near duplicate text across train/validation/test; group by source/campaign where identifiable to reduce template leakage.
3. Treat email HTML safely: extract visible text in a non-executing parser; never load remote resources or render HTML. Keep URLs inert. Strip or mask PII only through documented transformations that preserve labels.
4. Use source-separated evaluation and an untouched test set. For UCI SMS, evaluate spam-vs-ham as a separate task and report that it is not a phishing tactic dataset.
5. Tactic rules require a small annotation protocol and adjudicated examples for each tactic plus negative/ambiguous examples. If no suitable tactic labels are available, report rule coverage qualitatively and do not present it as a measured classifier.

## Imbalance and leakage

First measure class balance by source. Prefer class weights and threshold selection on validation data over naive oversampling. If resampling is studied, do so only inside training folds. Fit vocabularies, scalers, feature selection, calibration and thresholds using training/validation only. Never select models based on final test metrics. Check duplicates, domains, message templates, sender/campaign and time period across all splits.

## Metrics and reporting

Report accuracy, per-class precision/recall/F1, macro-F1, confusion matrix and support counts. Also report ROC-AUC, PR-AUC and false-positive/false-negative rates where meaningful. State positive class, threshold, data source, sample size and split method. For calibrated probabilities report calibration method and validation evidence. For URL SHAP, inspect explanation stability and verify sum/additivity for supported explainer settings. For OCR report text-level character and word error rates against curated ground truth; separately report downstream message-classification results on exact ground-truth text versus OCR output.

No claim such as a fixed accuracy percentage is permitted until the exact model is evaluated on a documented test split. Model-card benchmarks must not be relabeled as PHISHGUARD results.
