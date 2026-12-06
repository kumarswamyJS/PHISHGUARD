# PHISHGUARD Stage 13 report

**Stage:** Larger host-disjoint URL evaluation  
**Status:** Complete. The larger independent cohort confirms the URL classifiers are not reliable enough for user-facing phishing verdicts. No model or threshold was changed.

## Source and cohort

Used [URL-Phish, Mendeley Data version 2](https://data.mendeley.com/datasets/65z9twcx3r/2), DOI `10.17632/65z9twcx3r.2`, published 2026-03-09 under CC BY 4.0. The authors report 100,000 benign URLs from ROR/educational/government/top-ranked sources and 16,600 phishing URLs collected from PhishTank during 2024-11 through 2025-09. The CSV includes raw URL strings and labels (`0=benign`, `1=phishing`).

- Downloaded file: `ml/data/raw/stage13_urlphish_v2.csv` (ignored by Git)
- SHA-256: `d68b3cd0648dcf9c775347416ad1a8995e8a025921fbe3871ca6158d4db3c3a1` (matches Mendeley version 2 metadata)
- Excluded hostnames in the PhiUSIIL training source, after canonicalizing one leading `www.`; retained one URL per normalized hostname and removed conflicting-label hosts.
- From 116,600 source rows, 85,698 benign and 10,418 phishing hosts remained. The filter removed 8,609 benign and 3,960 phishing rows for training-host overlap; one phishing URL was rejected by the accepted HTTP/HTTPS input rules; three hosts had conflicting labels; and 1,052 duplicate URL rows were counted after overlap filtering.
- A deterministic seed-42 balanced subset used all 10,418 phishing hosts plus 10,418 sampled benign hosts. Full-cohort metrics are also in the JSON artifact.

As an additional check, scored the current [Majestic Million](https://majestic.com/reports/majestic-million) domain ranking. It is licensed CC BY 3.0, but popularity does not prove a host is safe; results are only a weak benign proxy. Of 1,000,000 entries, 943,046 remained after invalid-row, training-host, known-phishing-host, and duplicate filters.

The separately downloaded Stage 13 PhishTank file had the same SHA-256 as the Stage 10 snapshot, so it was not treated as a fresh positive sample. The primary positive cohort is the versioned URL-Phish dataset instead. All URL strings were handled as inert data; none were resolved, opened, or fetched.

## Frozen model results

Metrics below use the balanced URL-Phish subset and each artifact's existing threshold. Neither model was tuned on this source.

| Model | Balanced accuracy | Macro-F1 | Phishing recall | Benign specificity | ROC-AUC | False-positive rate |
|---|---:|---:|---:|---:|---:|---:|
| v1, threshold 0.5 | 52.51% | 40.06% | 98.07% | 6.94% | 0.568 | 93.06% |
| v2, threshold 0.64250 | 53.06% | 49.87% | 78.28% | 27.85% | 0.551 | 72.15% |

On the full host-disjoint URL-Phish cohort, v2 specificity was 27.54% and phishing recall 78.28%. On the 943,046-domain Majestic weak proxy, v1 flagged 89.83% of domains and v2 flagged 1.16%. That gap shows how strongly the outcome depends on URL representation and cohort construction; the Majestic rate is not a ground-truth false-positive rate.

The large labeled cohort confirms the central problem: both models classify too many benign URLs as phishing. V2 trades lower phishing recall for fewer false alarms, but still misses the benign class by a wide margin. Its strong PhiUSIIL internal scores do not transfer to these sources.

## Review fixes

- Detected that the previous host-overlap filter treated `www.example.com` and `example.com` as different even though v2 intentionally maps them to identical features. Added a normalized evaluation hostname and reran the Stage 12 report/artifact with the stricter exclusion.
- Detected that the newly downloaded PhishTank snapshot was byte-identical to Stage 10. Recorded that fact and used a separate, versioned dataset for the positive cohort.
- Kept full-cohort and balanced-cohort metrics distinct, and kept Majestic separate as a weak proxy. This avoids presenting class-skewed accuracy or popularity as proof of reliable detection.
- Left both deployed and candidate model artifacts unchanged; selecting a threshold on this test would invalidate the comparison.

## Files added or updated

- `ml/evaluate_url_stage13.py`
- `ml/url_features.py` — added normalized evaluation hostname helper
- `ml/evaluate_url_cross_dataset.py` — corrected Stage 12 hostname-overlap policy
- `ml/data/raw/stage13_urlphish_v2.csv` and `ml/data/raw/stage13_majestic_million.csv` (ignored by Git)
- `ml/artifacts/url-candidate-v2/stage13_evaluation.json`
- `ml/artifacts/url-candidate-v2/stage12_legitphish_evaluation.json` — recomputed with the corrected overlap policy
- `documentation/stage-12-report.md`
- `documentation/stage-13-report.md`

## Verification and next stage

`python -m py_compile ml/evaluate_url_stage13.py` completed successfully. Both frozen models scored all retained labeled URLs and the filtered 943,046-domain weak proxy in bounded batches. The output file records dataset/model hashes, thresholds, source counts, overlap rules, and class-balanced metrics.

Stage 13 is complete. Stage 14 trained path-neutral and format-neutral ablation candidates on a corrected hostname-grouped split; the full feature set narrowly won validation selection, but external transfer is still unresolved. See [Stage 14 report](stage-14-report.md). Keep the URL detector experimental and do not promote any candidate before a fresh external evaluation.
