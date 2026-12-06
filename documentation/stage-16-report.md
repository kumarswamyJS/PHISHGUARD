# PHISHGUARD Stage 16 report — independent URL-model transfer evaluation

**Status:** Complete. All five frozen model artifacts were scored; no threshold was changed and no model was promoted.

## Purpose and data

The pending model task from Stage 14 was to test its isolated candidates on a fresh labeled source. Stage 15 instead completed the free cloud deployment. This stage resumes the model evaluation using the *ISCX-URL2016* and *PhishStorm* corpora from the independent [PhishVN URL benchmark transfer bundle](https://zenodo.org/records/23338781), published 13 October 2026 under CC BY 4.0 for the selection/derived feature columns. Its source README retains the original dataset attribution requirements: cite the Canadian Institute for Cybersecurity (ISCX-URL2016) and Aalto University (PhishStorm). The bundle includes a PhiUSIIL sample, but it was deliberately excluded because PhiUSIIL is PHISHGUARD's training source.

Downloaded CSVs are kept under ignored `ml/data/raw/stage16_phishvn_transfer/`. Both files match the bundle's published SHA-256 checksums. Raw strings were parsed locally as inert text; no hosts were resolved and no URLs were fetched. The records are host-only (no scheme, path, or query), so `https://` was added only to let the existing extractor parse a host. The format-neutral model is the most direct comparison for these records; scheme-sensitive candidates receive the same synthetic HTTPS value, and that limitation is recorded in the JSON artifact.

Rows with hosts in the training source or earlier project evaluation cohorts were excluded. Duplicate hosts were reduced to one row; conflicting label hosts were dropped; 68 hostnames shared by the two external corpora were removed from both. The separate `ISCX-URL2016` result retained 3,195 hosts (208 benign, 2,987 phishing). `PhishStorm` retained 10,287 hosts (4,711 benign, 5,576 phishing). The source samples were class-balanced before filtering; the retained cohorts are not balanced, so accuracy/precision are prevalence-sensitive.

## Frozen-threshold results

Metrics use each artifact's recorded threshold. TPR is phishing recall; TNR is benign specificity. ROC-AUC uses raw uncalibrated scores.

| Model | ISCX TPR | ISCX TNR | ISCX balanced accuracy | ISCX AUC | PhishStorm TPR | PhishStorm TNR | PhishStorm balanced accuracy | PhishStorm AUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Deployed v1 | 32.5% | 8.2% | 20.3% | 0.238 | 46.1% | 91.8% | 69.0% | 0.729 |
| Candidate v2 | 27.7% | 99.5% | 63.6% | 0.687 | 11.1% | 94.9% | 53.0% | 0.534 |
| Stage 14 full v2 | 27.8% | 99.5% | 63.6% | 0.689 | 10.6% | 95.2% | 52.9% | 0.539 |
| Stage 14 path neutral | 27.1% | 99.5% | 63.3% | 0.689 | 10.5% | 95.2% | 52.9% | 0.536 |
| Stage 14 format neutral | 27.5% | 99.5% | 63.5% | 0.735 | 10.8% | 95.1% | 52.9% | 0.546 |

The deployed v1 has a 91.8% false-positive rate on the retained ISCX hosts. Stage 14 candidates suppress false positives at their frozen thresholds but miss roughly 72% of ISCX phishing hosts and 89% of PhishStorm phishing hosts. Their PhishStorm ranking performance is close to chance. The format-neutral variant's higher ISCX AUC does not overcome its low phishing recall or poor PhishStorm transfer.

**Decision:** No model is promoted. URL predictions remain experimental; the deployed v1 result is especially unsafe to present as a reliable verdict. This stage does not change the live service.

## Reproducibility and verification

- Added `ml/evaluate_url_stage16.py`; it verifies source checksums, excludes training/previously evaluated host overlap, keeps corpora disjoint, loads frozen JSON artifacts, and never fits or tunes.
- Added full counts, hashes, frozen thresholds, confusion matrices, ROC/PR metrics, model hashes, and preparation rules in `ml/artifacts/url-stage16/external_evaluation.json`.
- `python -m py_compile ml/evaluate_url_stage16.py` completed successfully.
- Evaluation ran with XGBoost 3.4.1 and completed for five artifacts across both sources.
- Raw CSVs remain ignored by Git; only the evaluator and the compact result JSON are intended for the repository.

## Next-stage boundary

Stage 16 is complete. No follow-on work has started. The next development stage should address the model's transfer failure and the live UI's risk wording before any detector is presented as reliable.
