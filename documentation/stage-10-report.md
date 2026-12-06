# PHISHGUARD Stage 10 report

**Stage:** Independent URL evaluation and error review  
**Status:** External evaluation completed. The current URL model is not acceptable for user-facing classification at its current 0.5 threshold. No model or threshold was tuned on this independent snapshot.

## What was checked

- Read the Stage 9 report, model inference path, feature extractor, model artifact, and the existing evaluation plan.
- Downloaded the PhishTank verified-online feed and Tranco top 100,000 list on 2026-12-06. Source snapshots are stored under the ignored `ml/data/raw/` directory; SHA-256 hashes and retrieval information are recorded in `ml/artifacts/url/external_evaluation.json`.
- Source documentation: [PhishTank feed information](https://phishtank.org/developer_info.php), [Tranco list](https://tranco-list.eu/), [UCI PhiUSIIL label definition](https://archive.ics.uci.edu/dataset/967/phiusil%2Bphishing%2Burl%2Bdataset), and [IANA reserved example domains](https://www.iana.org/help/example-domains).
- Scored URL strings locally. The evaluator does not resolve, visit, or fetch URLs from either source.
- Excluded exact lowercased hostnames found anywhere in the PhiUSIIL training CSV. Also excluded PhishTank/Tranco hostname overlap and duplicate PhishTank hosts. This reduces exact-host leakage but does not remove related-domain, shared-infrastructure, or source-label risks.
- Added five reserved-domain diagnostic URLs. These are not included in aggregate metrics. IANA describes example.com/.net/.org as reserved for documentation; they should not be live phishing labels.

## Results at the existing 0.5 threshold

| Evaluation slice | Rows | Result |
|---|---:|---|
| Current PhishTank, unique non-training hosts | 13,818 verified and online phishing URLs | 13,492 flagged (97.64% detection on this selected positive-only slice); 326 missed |
| Tranco top 100,000, after exact-host exclusions | 99,850 popular domains used only as a weak benign proxy | 90,327 flagged as phishing (90.46% proxy false-positive rate); 9,523 classified likely legitimate |
| Combined diagnostic set | 113,668 | ROC-AUC 0.954, but only 20.25% accuracy and 90.46% weak-proxy FPR at 0.5; aggregate accuracy is not a real-world estimate because Tranco labels are weak |

The PhishTank slice contains positives only, so it cannot measure false-positive rate, precision, or overall recall over the web. Tranco popularity is not ground truth and a domain can be compromised. These results are diagnostics, not production claims.

All five reserved-domain probes were incorrectly classified as potentially phishing, including `https://example.com/` at 0.999963 and `https://example.com/login` at 0.999956. The source specifies uncalibrated scores, so these values are not confidence probabilities.

The recorded exploratory score profile shows the threshold tradeoff: on these same data, moving the cutoff from 0.5 to 0.999 would reduce the Tranco proxy flagged rate from 90.46% to about 0.006%, while PhishTank detection would fall from 97.64% to 94.20%. These are descriptive post hoc checks only. No cutoff was selected from them, and even the reserved-domain scores remain near 1.0.

## Error review and fixes

The first evaluator draft added `/` to every Tranco domain even though Tranco supplies hostnames only. That representation created an avoidable distribution shift. I corrected the evaluator to use pathless `https://<listed-domain>` strings and reran it. The outcome remains poor: 90.46% of the weak benign proxy is still flagged. A separate paired diagnostic found appending `/` raises the median score from the pathless median to 0.999959 and flags 100% of those hosts. This shows strong representation sensitivity; the slash diagnostic is not a second labeled test.

The evaluator now records source hashes, overlap counts, score profiles, source-separated results, reserved-domain probes, and the slash sensitivity check in `ml/artifacts/url/external_evaluation.json`. It prevents URLs from being fetched and clearly treats Tranco as a weak proxy. The outstanding error is in the model's learned behavior, not the evaluator: high held-out PhiUSIIL metrics do not transfer to these independent hostname strings at the current threshold.

I did not change the model or threshold using these results. Doing that would turn the independent evaluation set into tuning data and invalidate the measurement. The model should be treated as experimental until a separate representative validation set is used to improve the feature/training setup and choose an operating point, followed by a fresh independent test.

## Files added or updated

- `ml/evaluate_url_external.py` — repeatable, URL-string-only external evaluator.
- `ml/artifacts/url/external_evaluation.json` — counts, hashes, metrics, diagnostics, and limitations.
- `documentation/stage-9-report.md` — updated to link this follow-up and clarify deployment readiness.
- `documentation/stage-10-report.md` — this report.

The evaluator was run with `C:\Users\kswam\anaconda3\envs\phishguard-ml\Scripts\python.exe -m ml.evaluate_url_external` using the trained `url-xgb-v1` artifact. The saved output contains both snapshot hashes so the same inputs can be identified later.

## Next stage

Stage 10 is complete. The measured external false-positive behavior blocks calling the URL model reliable. Stage 11 built a canonicalized feature candidate and validation-selected threshold, but its exploratory recheck exposed a recall tradeoff. See [Stage 11 report](stage-11-report.md). A fresh untouched source is still required before promotion.
