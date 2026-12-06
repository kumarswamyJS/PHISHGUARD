# PHISHGUARD Stage 12 report

**Stage:** Fresh cross-dataset URL evaluation  
**Status:** Complete. Neither candidate is ready to become the default detector. No model or threshold was changed using this evaluation.

## Dataset and handling

Used [LegitPhish Dataset, Mendeley Data version 2](https://data.mendeley.com/datasets/hx4m73v2sf/2), DOI `10.17632/hx4m73v2sf.2`, published 2025-05-22 under CC BY 4.0. The dataset authors report that phishing URLs come from URLhaus and other threat sources and legitimate URLs come from sites such as Wikipedia and Stack Overflow. The CSV contains raw URL strings and `ClassLabel` (`0=phishing`, `1=legitimate`).

- Downloaded file: `ml/data/raw/stage12_legitphish_v2.csv` (ignored by Git)
- SHA-256: `8685e7901c3b4e73eb43c106cb166cc932dd14f76960a032c713c2c32f09dbcd` (matches the file hash in Mendeley’s versioned metadata)
- CSV contains 101,219 data rows: 63,678 phishing labels, 37,540 legitimate labels, and one row with a blank label. This explains the one-row difference from the published class-count sum.
- The evaluator rejects URLs outside the URL API’s accepted HTTP/HTTPS format, excludes training hostnames after removing a leading `www.`, collapses retained data to one URL per normalized hostname, and excludes conflicting-label hosts.
- 1,301 rows were rejected as invalid URLs (all labeled phishing); 312 duplicate URL rows were removed; 37,237 rows overlapped a training hostname after removing a leading `www.` (120 phishing, 37,117 legitimate); one remaining host had conflicting labels and was excluded.
- Revised host-disjoint test support: 26,055 phishing hosts and only 142 legitimate hosts. This severe imbalance limits how precisely the false-positive rate can be estimated.

URL values were parsed as inert strings. The evaluation did not resolve, visit, or fetch any dataset URL. Model versions and thresholds were frozen before scoring.

## Cross-dataset results

| Model and fixed threshold | Accuracy | Balanced accuracy | Phishing recall | Legitimate specificity | ROC-AUC | False-positive rate |
|---|---:|---:|---:|---:|---:|---:|
| v1, 0.5 | 99.46% | 50.00% | 100.00% | 0.00% | 0.290 | 100.00% |
| v2, 0.64250 | 99.46% | 60.51% | 99.89% | 21.13% | 0.715 | 78.87% |

The headline accuracy is misleading: the retained dataset is 99.46% phishing, so a model that predicts phishing for every URL reaches 99.46% accuracy. Balanced accuracy, specificity, and class support expose the failure. V2 ranks better than v1 on this dataset, but still flags 112 of only 142 legitimate hosts. The small legitimate sample and extensive training-host overlap mean these results are a warning, not a deployment benchmark.

## Error review and fixes

- Added `ml/evaluate_url_cross_dataset.py` to validate the repository file hash, normalize label polarity, exclude training-host overlap, report per-class and balanced metrics, and compare frozen v1/v2 artifacts without fitting or threshold tuning.
- The published counts summed to 101,218 while the downloaded CSV had 101,219 rows. Inspection found one blank-label row; it is now counted and excluded instead of silently misclassified.
- Added per-class overlap and invalid-row counts. This exposed why the independent set is weak after strict host exclusion: almost all retained legitimate examples share hostnames with the original training data.
- A Stage 13 audit found the host filter also needed to collapse a leading `www.` because v2 intentionally maps that variant to the same feature vector. The Stage 12 evaluator and artifact were rerun with that stricter overlap rule. Revised support is 26,055 phishing and 142 legitimate hosts; the revised v2 false-positive rate is 78.87%.
- The independent comparison confirms both current URL models are unsuitable for a real-world phishing verdict. V2 is a candidate for further research, not a validated fix.

## Files added

- `ml/evaluate_url_cross_dataset.py`
- `ml/data/raw/stage12_legitphish_v2.csv` (ignored by Git)
- `ml/artifacts/url-candidate-v2/stage12_legitphish_evaluation.json`
- `documentation/stage-12-report.md`

## Verification and next stage

`python -m py_compile ml/evaluate_url_cross_dataset.py` completed successfully, and the cross-dataset evaluation completed for both frozen models.

Stage 12 is complete. Stage 13 completed the larger URL-Phish cross-dataset comparison; it found poor transfer on both models. See [Stage 13 report](stage-13-report.md). Neither candidate is ready for promotion.
