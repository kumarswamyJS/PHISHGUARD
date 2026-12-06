"""Evaluate the frozen URL model against dated external URL snapshots.

This script parses URL strings only. It never resolves, opens, or fetches any
URL found in a dataset. Tranco entries are weak benign proxies, not ground truth.
"""

from __future__ import annotations

import argparse
import bz2
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (accuracy_score, average_precision_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)

from ml.url_features import FEATURE_NAMES, extract_url_features, extract_url_features_v1, get_hostname

PHISHTANK_URL = "https://data.phishtank.com/data/online-valid.csv.bz2"
TRANCO_URL = "https://tranco-list.eu/download/Y82ZG/100000"
RESERVED_PROBES = [
    "https://example.com/", "https://example.com/login",
    "https://example.org/login", "https://example.net/account/verify",
    "https://iana.org/domains/reserved",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def training_hosts(path: Path) -> set[str]:
    frame = pd.read_csv(path, usecols=["URL"], dtype={"URL": "string"})
    return {host for host in frame["URL"].dropna().map(get_hostname) if host}


def metrics(y: list[int], scores: np.ndarray, threshold: float = 0.5) -> dict:
    pred = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold), "probability_calibrated": False,
        "accuracy": float(accuracy_score(y, pred)),
        "precision_phishing": float(precision_score(y, pred, zero_division=0)),
        "recall_phishing": float(recall_score(y, pred, zero_division=0)),
        "f1_phishing": float(f1_score(y, pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, scores)) if len(set(y)) == 2 else None,
        "pr_auc_average_precision": float(average_precision_score(y, scores)) if len(set(y)) == 2 else None,
        "false_positive_rate": float(fp / (fp + tn)) if tn + fp else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "confusion_matrix_labels": ["weak_legitimate_proxy", "verified_phishing"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "support": {"weak_legitimate_proxy": int(tn + fp), "verified_phishing": int(fn + tp)},
    }


def score_urls(model: xgb.XGBClassifier, urls: list[str], extractor=extract_url_features) -> np.ndarray:
    rows = [extractor(url) for url in urls]
    frame = pd.DataFrame.from_records(rows, columns=FEATURE_NAMES).astype(np.float32)
    return model.predict_proba(frame)[:, 1]


def score_profile(scores: np.ndarray) -> dict:
    if not len(scores):
        return {"count": 0}
    thresholds = [0.5, 0.9, 0.99, 0.999]
    return {
        "count": int(len(scores)),
        "min": float(np.min(scores)),
        "p10": float(np.quantile(scores, 0.10)),
        "median": float(np.median(scores)),
        "p90": float(np.quantile(scores, 0.90)),
        "max": float(np.max(scores)),
        "phishing_rate_at_diagnostic_thresholds": {
            str(t): float(np.mean(scores >= t)) for t in thresholds
        },
    }


def valid_http_url(value: str) -> bool:
    try:
        parts = urlsplit(value)
        _ = parts.port
        return parts.scheme.lower() in {"http", "https"} and bool(parts.hostname) and not any(c.isspace() or ord(c) < 32 for c in value)
    except ValueError:
        return False


def read_phishtank(path: Path, excluded_hosts: set[str]) -> tuple[list[str], dict]:
    urls, seen, counts = [], set(), {"rows": 0, "invalid": 0, "duplicate_host_or_url": 0, "training_hostname_overlap": 0}
    with bz2.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            counts["rows"] += 1
            url = (row.get("url") or "").strip()
            host = get_hostname(url)
            if row.get("verified") != "yes" or row.get("online") != "yes" or not valid_http_url(url):
                counts["invalid"] += 1
                continue
            if host in excluded_hosts:
                counts["training_hostname_overlap"] += 1
                continue
            if host in seen:
                counts["duplicate_host_or_url"] += 1
                continue
            seen.add(host)
            urls.append(url)
    counts["retained_unique_hosts"] = len(urls)
    return urls, counts


def read_tranco(path: Path, excluded_hosts: set[str], phishing_hosts: set[str]) -> tuple[list[str], dict]:
    urls, seen = [], set()
    counts = {"rows": 0, "invalid": 0, "training_hostname_overlap": 0, "phishing_host_overlap": 0, "duplicate_host": 0}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for rank, domain in csv.reader(stream):
            counts["rows"] += 1
            domain = domain.strip().lower().rstrip(".")
            host = get_hostname("https://" + domain + "/")
            if not host or not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host:
                counts["invalid"] += 1
                continue
            if host in excluded_hosts:
                counts["training_hostname_overlap"] += 1
                continue
            if host in phishing_hosts:
                counts["phishing_host_overlap"] += 1
                continue
            if host in seen:
                counts["duplicate_host"] += 1
                continue
            seen.add(host)
            # Keep a pathless input: the source contains domains, not page URLs.
            urls.append("https://" + host)
    counts["retained_unique_hosts"] = len(urls)
    return urls, counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phishtank", type=Path, default=Path("ml/data/raw/stage10_phishtank_online_valid.csv.bz2"))
    parser.add_argument("--tranco", type=Path, default=Path("ml/data/raw/stage10_tranco_top100000.csv"))
    parser.add_argument("--training", type=Path, default=Path("ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv"))
    parser.add_argument("--model-dir", type=Path, default=Path("ml/artifacts/url"))
    parser.add_argument("--exploratory-reuse", action="store_true", help="Mark the output as a recheck of previously examined snapshots, not an independent test.")
    args = parser.parse_args()
    for path in [args.phishtank, args.tranco, args.training, args.model_dir / "url_xgb.json"]:
        if not path.is_file():
            parser.error(f"Required file not found: {path}")

    trained_hosts = training_hosts(args.training)
    model = xgb.XGBClassifier()
    model.load_model(args.model_dir / "url_xgb.json")
    schema = json.loads((args.model_dir / "feature_schema.json").read_text(encoding="utf-8"))
    if schema.get("features") != FEATURE_NAMES:
        parser.error("Model feature schema does not match this code.")
    if schema.get("name") not in {"url_features_v1", "url_features_v2"}:
        parser.error("Unsupported model feature schema.")
    extractor = extract_url_features_v1 if schema["name"] == "url_features_v1" else extract_url_features
    policy_path = args.model_dir / "inference_policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {"threshold": 0.5, "model_version": "url-xgb-v1"}
    threshold = float(policy["threshold"])

    phish_urls, phish_counts = read_phishtank(args.phishtank, trained_hosts)
    phish_hosts = {get_hostname(url) for url in phish_urls}
    tranco_urls, tranco_counts = read_tranco(args.tranco, trained_hosts, phish_hosts)
    # Known reserved-domain diagnostic probes. They are not added to metrics.
    probes = score_urls(model, RESERVED_PROBES, extractor)

    # Batch scoring keeps memory bounded even for larger snapshots.
    all_urls = tranco_urls + phish_urls
    scores = np.concatenate([score_urls(model, all_urls[start:start + 5000], extractor) for start in range(0, len(all_urls), 5000)]) if all_urls else np.array([])
    labels = [0] * len(tranco_urls) + [1] * len(phish_urls)
    tranco_scores = scores[:len(tranco_urls)]
    phish_scores = scores[len(tranco_urls):]
    slash_urls = [url + "/" for url in tranco_urls]
    slash_scores = np.concatenate([score_urls(model, slash_urls[start:start + 5000], extractor) for start in range(0, len(slash_urls), 5000)]) if slash_urls else np.array([])
    result = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "independence_status": "Exploratory re-evaluation of the Stage 10 snapshots; these data have already been examined and are not a fresh independent test." if args.exploratory_reuse else "One-time external snapshot evaluation; do not tune on these data.",
        "model": {"version": policy.get("model_version", "url-xgb-v1"), "feature_schema": schema["name"], "path": str(args.model_dir / "url_xgb.json"), "sha256": sha256(args.model_dir / "url_xgb.json"), "threshold": threshold, "probability_calibrated": False},
        "training_overlap_policy": "Exclude exact lowercased hostnames present in the full PhiUSIIL source; also exclude hostnames shared by the two current snapshots.",
        "sources": {
            "phishtank": {"url": PHISHTANK_URL, "retrieved_date": "2026-12-06", "file_sha256": sha256(args.phishtank), "license_or_terms": "Public feed; follow PhishTank terms and attribution. Verified and online fields required.", "counts": phish_counts, "score_profile": score_profile(phish_scores), "metrics": metrics([1] * len(phish_urls), phish_scores, threshold)},
            "tranco": {"url": TRANCO_URL, "retrieved_date": "2026-12-06", "list_id": "Y82ZG", "file_sha256": sha256(args.tranco), "license_or_terms": "Tranco aggregate list; upstream providers have varying license/terms.", "counts": tranco_counts, "input_representation": "https:// followed by the listed domain, without a fabricated path; Tranco supplies domains only.", "label_note": "Weak legitimate proxy only; popularity is not proof of benign status.", "score_profile": score_profile(tranco_scores), "metrics": metrics([0] * len(tranco_urls), tranco_scores, threshold), "trailing_slash_diagnostic": {"note": "Same hostnames scored after appending '/'; v2 canonicalizes empty root paths so this should not change features.", "predicted_phishing_count": int((slash_scores >= threshold).sum()), "predicted_phishing_rate": float(np.mean(slash_scores >= threshold)) if len(slash_scores) else None, "median_score_without_slash": float(np.median(tranco_scores)) if len(tranco_scores) else None, "median_score_with_slash": float(np.median(slash_scores)) if len(slash_scores) else None}},
        },
        "combined_proxy_challenge_set": {"label_note": "Diagnostic combined snapshot only. The Tranco class is weakly labeled; do not interpret aggregate precision/accuracy as real-world performance.", "metrics": metrics(labels, scores, threshold)},
        "reserved_domain_probes_not_in_metrics": [
            {"url": url, "phishing_score_uncalibrated": float(score), "classification_at_threshold": "potentially_phishing" if score >= threshold else "likely_legitimate"}
            for url, score in zip(RESERVED_PROBES, probes)
        ],
        "limitations": [
            "One-time public snapshots; no historical trend or repeatability guarantee beyond saved hashes.",
            "PhishTank includes reported, verified, online phishing pages, not all phishing URLs; results are not recall over the web.",
            "Tranco popularity is only a weak benign proxy and may contain malicious or compromised domains.",
            "Exact host exclusion reduces but does not eliminate related-domain or infrastructure leakage.",
            "Scores remain uncalibrated; no threshold or model tuning was performed on these snapshots.",
            "URL strings are treated as inert data and are never fetched or resolved.",
        ],
    }
    output = args.model_dir / ("external_recheck_exploratory.json" if args.exploratory_reuse else "external_evaluation.json")
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"report": str(output), "phishtank": result["sources"]["phishtank"]["metrics"], "tranco": result["sources"]["tranco"]["metrics"], "combined": result["combined_proxy_challenge_set"]["metrics"], "probes": result["reserved_domain_probes_not_in_metrics"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
