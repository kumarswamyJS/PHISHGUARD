# Dataset research

**Research date:** 2026-12-06. Dataset counts and licenses below are from the linked repository cards/pages and should be rechecked when data is actually acquired. No datasets were downloaded in Stage 1.

## URL datasets

| Dataset | Verified source facts | Fit and caveats |
|---|---|---|
| [UCI Phishing Websites, ID 327](https://archive.ics.uci.edu/dataset/327/phishing%20websites) | Donated 2015; 11,055 rows, 30 integer features, binary phishing/legitimate target; no missing values reported; ARFF; CC BY 4.0. Sources include PhishTank archive, MillerSmiles archive and search operators. | Useful baseline for reproducing a conventional feature-based phishing classifier. It has web/site properties as well as URL lexical fields and is old. It is not a clean raw-URL-only training set; do not train on features that the live pipeline cannot derive without visiting a page. Feature vectors do not provide raw input URLs for exact URL deduplication/domain-held-out testing. |
| [UCI PhiUSIIL Phishing URL (Website), ID 967](https://archive.ics.uci.edu/dataset/967/phiusiil%26) | Donated 2024; 235,795 rows; 54 features; 134,850 legitimate and 100,945 phishing URLs; CSV, no missing values reported; CC BY 4.0. Includes URL and corresponding webpage features; label 1 legitimate, 0 phishing. | Larger and newer candidate. Use only columns available from the submitted URL itself for production parity; webpage-derived and statistical reputation columns can leak unavailable information and inflate evaluation. Inspect raw URL/domain overlap before splitting. |
| [PhishTank verified online feed](https://phishtank.org/developer_info.php) | Official developer page offers CSV, JSON, XML and serialized feeds; verified online data updated hourly. Automated downloads require an application key; without it downloads are limited. | Candidate source of current positive URLs and independent temporal evaluation. It is positive-only, not a balanced train set. The feed is operational data, not a blanket permission to republish; review terms and attribution. Pair only with a documented benign-source sample. Treat URLs as inert strings. |

### URL recommendation

Use UCI PhiUSIIL as the main tabular research candidate after a column-by-column inference-parity audit; use UCI Phishing Websites as a historical benchmark/baseline. For a separate current test, freeze a dated PhishTank verified-positive snapshot and an independently sourced benign set (for example, a dated top-domain list such as Tranco, after checking its terms). Never merge sources blindly: canonicalize URLs for duplicate detection without visiting them, record raw and canonical forms in a secured research workspace, identify label conflicts, check registrable-domain overlap, and report both random-stratified and domain/source-separated results. Train only on features derivable from the URL string if the product will not fetch webpages.

PhishTank feed format and update/access terms are on its official developer page. UCI facts and license are stated on the corresponding repository pages. There is no verified universal license for the feed on the cited developer page; check the current terms before redistributing it.

## Message datasets

| Dataset | Verified source facts | Labels and suitability |
|---|---|---|
| [Phishing Email Curated Datasets (Zenodo DOI 10.5281/zenodo.8339691)](https://zenodo.org/records/8339691) and [AURA Hugging Face mirror/card](https://huggingface.co/datasets/kudzaiprichard/aura-phishing-email-corpus) | Mirror card reports 112,013 rows in seven files, English, CSV, CC BY 4.0; source corpora span historic messages (1995-2022), and the original collection is the Zenodo record. Labels: phishing/legitimate in the listed corpora. | Strong candidate for message-level phishing evaluation and cross-source splits. Corpora are heterogeneous and historic; duplicates and PII (names/addresses) can occur. It does not give standardized labels for urgency, authority, threats, secrecy, or payment pressure. Cite Zenodo as origin and review each constituent source before onward redistribution. |
| [UCI SMS Spam Collection, ID 228](https://archive.ics.uci.edu/dataset/228/sms) | 5,574 SMS texts, donated 2012, CC BY 4.0; public text collection. | Binary spam/ham, not a phishing-versus-legitimate or tactic-labelled dataset. Useful as an out-of-domain spam/no-spam robustness set; do not map all spam to fraud. Some SMS are user/community sourced; review privacy and suitability. |
| [Hugging Face phishing-email-dataset card](https://huggingface.co/datasets/zefang-liu/phishing-email-dataset) | Card identifies an English text-classification dataset, size category 10K-100K and LGPL-3.0, copied from a Kaggle phishing email dataset. | Candidate for additional evaluation after verifying Kaggle provenance, exact files, labels, duplicates and usage terms. Use the card's original Kaggle link and license obligations; do not infer tactic labels. |

### Message recommendation

Start with a source-aware, phishing/legitimate evaluation on permitted curated email corpora. Hold out at least one source (not just random rows) and report spam/ham separately using UCI SMS. Map model outputs to project terms carefully: `fraud` is phishing/scam-like; `spam` is unwanted bulk content, not necessarily malicious; `legitimate` is the model's class, not a safety guarantee. Tactic identification needs its own annotated data or transparent heuristic rules. The candidate corpora above do not supply consistent per-tactic labels.

Do not publish raw message examples in docs or UI. Review PII, sanitize where permitted, store checksums/manifests rather than user content, and keep hostile-looking links inert in notebooks and reports.

## Screenshot and OCR samples

No suitable, clearly licensed public corpus of realistic SMS/email-app screenshots with ground-truth text was verified in this research pass. The PaddleOCR project documents general OCR benchmarks such as ICDAR 2015, but those are not phishing-screenshot datasets and should not be presented as application-level social-engineering test data. [PaddleOCR OCR datasets documentation](https://www.paddleocr.ai/main/en/datasets/ocr_datasets.html)

Recommendation: make a small manually curated set of synthetic, non-branded screens with fictional identities, fictional URLs, and known text. Vary resolution, scaling, light/dark backgrounds, font size, compression, rotation and text density. Store ground-truth text and consent/license provenance; test OCR character/word error rates and downstream classifier behavior separately. Do not use private screenshots or live victims' messages.

## Acquisition controls

Before any later download: recheck availability, terms, license, source/version date, file hashes, label meanings and permitted use. Keep dataset manifests with source URLs, retrieval time, schema version, transformations and counts. Do not visit sample URLs. A dataset being downloadable does not automatically authorize unrestricted redistribution or using real personal data without safeguards.
