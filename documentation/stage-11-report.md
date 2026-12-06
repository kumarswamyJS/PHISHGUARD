# PHISHGUARD Stage 11 report

**Stage:** URL feature parity and operating-point remediation  
**Status:** Experimental v2 candidate built and evaluated. It is not promoted to the application's default model because the tradeoff still needs a fresh independent evaluation.

## Error addressed

Stage 10 showed that the v1 URL-only model flagged 90.46% of a weak popular-domain proxy and every reserved-domain probe. Review identified strong dependence on common spelling differences: a leading `www.` and a terminal slash changed the feature vector even though those variants often represent the same host/root URL. The model also overreacted to some path-bearing benign examples.

## Changes built

- Added `url_features_v2`, which canonicalizes one leading `www.` and an empty root slash for URL/host/path counts. Direct checks confirmed these pairs now produce identical feature vectors.
- Kept the original v1 feature extractor available so existing v1 model artifacts continue to receive their original feature semantics.
- Updated inference to read the model's feature schema and validation-selected threshold from `inference_policy.json`.
- Updated training to select the threshold with the highest phishing recall subject to a 0.5% false-positive cap on validation data only. The internal test split was not used to select the threshold.
- Trained the v2 candidate in `ml/artifacts/url-candidate-v2/`. The current default model under `ml/artifacts/url/` remains v1.

## Candidate results

The v2 validation-selected threshold is **0.64250** (uncalibrated score). On the internal hostname-held-out test split:

| Metric | v1 at 0.5 | v2 at selected threshold |
|---|---:|---:|
| False-positive rate | 0.078% | 0.466% |
| Phishing recall | 99.185% | 94.495% |
| Accuracy | 99.604% | 97.361% |

The model score remains uncalibrated. Validation achieved 0.483% FPR and 94.152% phishing recall at the selected threshold.

## Exploratory regression check

I rescored the **same Stage 10 snapshots** after changing the extractor. This is explicitly an exploratory recheck, not a new independent evaluation, because Stage 10 results had already informed the change.

- On the weak Tranco proxy, 772 of 99,850 hosts were flagged (0.773%); v1 flagged 90,327 (90.46%).
- On the PhishTank positive-only slice, v2 detected 10,970 of 13,818 URLs (79.39%); v1 detected 13,492 (97.64%).
- The reserved root `https://example.com/` now scores 0.025934 and is labeled likely legitimate. The path-bearing reserved-domain probes still score as phishing. They remain useful counterexamples, not a standalone measure of the product.

This materially reduces the proxy false-positive rate but also misses more phishing URLs at the selected operating point. Since the data were previously inspected and the tradeoff is significant, I did not replace the application's default model. A fresh source and an explicit product risk target are needed before promotion.

## Verification

- `python -m py_compile ml/url_features.py ml/train_url_model.py ml/url_inference.py ml/evaluate_url_external.py` completed successfully.
- Inference smoke checks loaded both the existing v1 artifact and isolated v2 candidate. V1 reported threshold 0.5 and kept its old reserved-domain false positive; v2 reported version `url-xgb-v2`, threshold 0.64250, and classified the reserved root as likely legitimate.
- The v2 home URL feature invariance checks passed for `www` and trailing-slash variants.
- Raw PhishTank and Tranco inputs remain in the ignored `ml/data/raw/` directory. The candidate remains isolated; no existing API default was switched.

## Files added or updated

- `ml/url_features.py`
- `ml/train_url_model.py`
- `ml/url_inference.py`
- `ml/evaluate_url_external.py`
- `ml/artifacts/url-candidate-v2/*`
- `documentation/url-feature-specification.md`
- `ml/README.md`
- `documentation/stage-11-report.md`

## Next stage

Stage 11 is complete. Stage 12 compared both frozen candidates on a separate published dataset. Its host-disjoint portion had only 147 legitimate hosts, and v2 still had a 77.55% false-positive rate there. See [Stage 12 report](stage-12-report.md). Keep both models experimental pending a larger unseen-host benign cohort.
