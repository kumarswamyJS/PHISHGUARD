"""Stage 13: compare frozen URL models on URL-Phish and Majestic snapshots.

All inputs are treated as inert strings. No URL is resolved, opened, or fetched.
Majestic ranks domains and is only a weak benign proxy, not ground truth.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (accuracy_score, average_precision_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)

from ml.evaluate_url_external import valid_http_url
from ml.url_features import (FEATURE_NAMES, extract_url_features,
                             extract_url_features_v1,
                             get_evaluation_hostname)

URLPHISH_PAGE = "https://data.mendeley.com/datasets/65z9twcx3r/2"
URLPHISH_FILE = "https://data.mendeley.com/public-files/datasets/65z9twcx3r/files/0e9c55e4-9adb-43f5-8403-1bbd143ebdb6/file_downloaded"
URLPHISH_SHA256 = "d68b3cd0648dcf9c775347416ad1a8995e8a025921fbe3871ca6158d4db3c3a1"
MAJESTIC_URL = "https://downloads.majestic.com/majestic_million.csv"
PHISHTANK_SHA256_STAGE10 = "067ac92bc3d8d520a7883e088bd3462ff3327c4824f1e0d964f8d05f21512aa6"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def training_hosts(path: Path) -> set[str]:
    frame = pd.read_csv(path, usecols=["URL"], dtype={"URL": "string"})
    return {host for host in frame["URL"].dropna().map(get_evaluation_hostname) if host}


def load_urlphish(path: Path, train_hosts: set[str]) -> tuple[list[str], list[int], dict]:
    counts = {
        "data_rows": 0, "invalid_label": 0, "invalid_url": 0,
        "training_host_overlap": 0, "duplicate_url_rows": 0,
        "conflicting_label_hosts": 0,
        "rows_by_label": {"benign_0": 0, "phishing_1": 0},
        "training_overlap_by_label": {"benign_0": 0, "phishing_1": 0},
        "invalid_url_by_label": {"benign_0": 0, "phishing_1": 0},
    }
    host_labels: dict[str, set[int]] = {}
    host_url: dict[str, str] = {}
    seen_urls: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"url", "label"}.issubset(reader.fieldnames or []):
            raise ValueError("URL-Phish CSV must contain url and label columns.")
        for row in reader:
            counts["data_rows"] += 1
            url = (row.get("url") or "").strip()
            label_text = (row.get("label") or "").strip()
            if label_text not in {"0", "1"}:
                counts["invalid_label"] += 1
                continue
            kind = "benign_0" if label_text == "0" else "phishing_1"
            counts["rows_by_label"][kind] += 1
            if not valid_http_url(url):
                counts["invalid_url"] += 1
                counts["invalid_url_by_label"][kind] += 1
                continue
            host = get_evaluation_hostname(url)
            if host in train_hosts:
                counts["training_host_overlap"] += 1
                counts["training_overlap_by_label"][kind] += 1
                continue
            y = int(label_text == "1")
            host_labels.setdefault(host, set()).add(y)
            host_url.setdefault(host, url)
            if url in seen_urls:
                counts["duplicate_url_rows"] += 1
                continue
            seen_urls.add(url)

    conflicts = {host for host, labels in host_labels.items() if len(labels) != 1}
    counts["conflicting_label_hosts"] = len(conflicts)
    retained = [host for host, labels in host_labels.items() if len(labels) == 1]
    urls = [host_url[host] for host in retained]
    labels = [next(iter(host_labels[host])) for host in retained]
    counts["retained_unique_nontraining_hosts"] = len(urls)
    counts["retained_benign_hosts"] = int(sum(y == 0 for y in labels))
    counts["retained_phishing_hosts"] = int(sum(y == 1 for y in labels))
    return urls, labels, counts


def load_majestic(path: Path, train_hosts: set[str], phish_hosts: set[str]) -> tuple[list[str], dict]:
    counts = {"rows": 0, "invalid_domain": 0, "training_host_overlap": 0,
              "known_phishing_host_overlap": 0, "duplicate_host": 0}
    urls, seen = [], set()
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"Domain", "GlobalRank"}.issubset(reader.fieldnames or []):
            raise ValueError("Majestic CSV must contain Domain and GlobalRank columns.")
        for row in reader:
            counts["rows"] += 1
            domain = (row.get("Domain") or "").strip().lower().rstrip(".")
            if not domain or not re.fullmatch(r"[a-z0-9.-]+", domain) or "." not in domain:
                counts["invalid_domain"] += 1
                continue
            host = get_evaluation_hostname("https://" + domain)
            if host in train_hosts:
                counts["training_host_overlap"] += 1
                continue
            if host in phish_hosts:
                counts["known_phishing_host_overlap"] += 1
                continue
            if host in seen:
                counts["duplicate_host"] += 1
                continue
            seen.add(host)
            urls.append("https://" + host)
    counts["retained_unique_weak_proxy_hosts"] = len(urls)
    return urls, counts


def metric_summary(y: list[int], scores: np.ndarray, threshold: float) -> dict:
    actual = np.asarray(y, dtype=np.int8)
    predicted = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(actual, predicted, labels=[0, 1]).ravel()
    specificity = float(tn / (tn + fp)) if tn + fp else None
    sensitivity = float(tp / (tp + fn)) if tp + fn else None
    return {
        "threshold": threshold, "probability_calibrated": False,
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": float((specificity + sensitivity) / 2) if specificity is not None and sensitivity is not None else None,
        "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0)),
        "precision_phishing": float(precision_score(actual, predicted, zero_division=0)),
        "recall_phishing": sensitivity,
        "specificity_legitimate": specificity,
        "roc_auc": float(roc_auc_score(actual, scores)) if len(np.unique(actual)) == 2 else None,
        "pr_auc_average_precision": float(average_precision_score(actual, scores)) if len(np.unique(actual)) == 2 else None,
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "confusion_matrix_labels": ["benign", "phishing"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "support": {"benign": int(tn + fp), "phishing": int(fn + tp)},
    }


def load_model(model_dir: Path) -> tuple[xgb.XGBClassifier, callable, list[str], dict]:
    schema = json.loads((model_dir / "feature_schema.json").read_text(encoding="utf-8"))
    feature_names = schema.get("features")
    if (not isinstance(feature_names, list) or not feature_names
            or len(set(feature_names)) != len(feature_names)
            or any(name not in FEATURE_NAMES for name in feature_names)
            or schema.get("name") not in {"url_features_v1", "url_features_v2", "url_features_v3"}):
        raise ValueError(f"Unsupported feature schema in {model_dir}.")
    policy_path = model_dir / "inference_policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {"model_version": "url-xgb-v1", "threshold": 0.5}
    extractor = extract_url_features_v1 if schema["name"] == "url_features_v1" else extract_url_features
    model = xgb.XGBClassifier()
    model.load_model(model_dir / "url_xgb.json")
    return model, extractor, feature_names, {"version": policy.get("model_version", "url-xgb-v1"),
                              "schema": schema["name"], "threshold": float(policy["threshold"]),
                              "sha256": sha256(model_dir / "url_xgb.json")}


def score_urls(model: xgb.XGBClassifier, extractor, feature_names: list[str], urls: list[str], batch_size: int = 5000) -> np.ndarray:
    outputs = []
    for start in range(0, len(urls), batch_size):
        batch = urls[start:start + batch_size]
        rows = [extractor(url) for url in batch]
        matrix = pd.DataFrame.from_records(rows, columns=feature_names).astype(np.float32)
        outputs.append(model.predict_proba(matrix)[:, 1])
    return np.concatenate(outputs) if outputs else np.array([], dtype=np.float32)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("ml/data/raw/stage13_urlphish_v2.csv"))
    parser.add_argument("--majestic", type=Path, default=Path("ml/data/raw/stage13_majestic_million.csv"))
    parser.add_argument("--training", type=Path, default=Path("ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv"))
    parser.add_argument("--phishtank", type=Path, default=Path("ml/data/raw/stage13_phishtank_online_valid.csv.bz2"))
    parser.add_argument("--v1", type=Path, default=Path("ml/artifacts/url"))
    parser.add_argument("--v2", type=Path, default=Path("ml/artifacts/url-candidate-v2"))
    parser.add_argument("--output", type=Path, default=Path("ml/artifacts/url-candidate-v2/stage13_evaluation.json"))
    args = parser.parse_args()
    for path in (args.dataset, args.majestic, args.training, args.phishtank,
                 args.v1 / "url_xgb.json", args.v2 / "url_xgb.json"):
        if not path.is_file():
            parser.error(f"Required file not found: {path}")
    data_hash = sha256(args.dataset)
    if data_hash != URLPHISH_SHA256:
        parser.error("URL-Phish file hash does not match the versioned source metadata.")

    train_hosts = training_hosts(args.training)
    test_urls, labels, dataset_counts = load_urlphish(args.dataset, train_hosts)
    phish_hosts = {get_evaluation_hostname(url) for url, y in zip(test_urls, labels) if y == 1}
    majestic_urls, majestic_counts = load_majestic(args.majestic, train_hosts, phish_hosts)
    phishtank_hash = sha256(args.phishtank)

    rng = np.random.default_rng(42)
    y_array = np.asarray(labels, dtype=np.int8)
    benign_indices = np.flatnonzero(y_array == 0)
    phish_indices = np.flatnonzero(y_array == 1)
    balanced_benign = rng.choice(benign_indices, size=min(len(benign_indices), len(phish_indices)), replace=False)
    balanced_indices = np.concatenate([balanced_benign, phish_indices])
    balanced_urls = [test_urls[int(i)] for i in balanced_indices]
    balanced_labels = y_array[balanced_indices].tolist()

    models = {}
    for name, model_dir in (("v1", args.v1), ("v2", args.v2)):
        model, extractor, feature_names, info = load_model(model_dir)
        scores = score_urls(model, extractor, feature_names, test_urls)
        balanced_scores = scores[balanced_indices]
        proxy_scores = score_urls(model, extractor, feature_names, majestic_urls)
        threshold = info["threshold"]
        models[name] = {
            **info,
            "urlphish_full_host_disjoint_metrics": metric_summary(labels, scores, threshold),
            "urlphish_balanced_seed42_metrics": metric_summary(balanced_labels, balanced_scores, threshold),
            "majestic_weak_benign_proxy": {
                "note": "Popularity is only a weak benign proxy and not verified ground truth.",
                "rows": len(majestic_urls),
                "predicted_phishing_count": int((proxy_scores >= threshold).sum()),
                "predicted_phishing_rate": float(np.mean(proxy_scores >= threshold)) if len(proxy_scores) else None,
                "median_uncalibrated_score": float(np.median(proxy_scores)) if len(proxy_scores) else None,
            },
        }

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_type": "one-time cross-dataset comparison; frozen models and thresholds; no tuning",
        "urlphish": {
            "name": "URL-Phish, Mendeley Data version 2",
            "source": URLPHISH_PAGE, "file_source": URLPHISH_FILE,
            "doi": "10.17632/65z9twcx3r.2", "published": "2026-03-09",
            "license": "CC BY 4.0", "sha256": data_hash,
            "label_mapping": "0=benign, 1=phishing",
            "author_reported_collection": "100,000 benign URLs from ROR/educational/government/top-ranked sources; 16,600 phishing URLs from PhishTank between 2024-11 and 2025-09.",
            "counts": dataset_counts,
        },
        "majestic": {
            "source": MAJESTIC_URL, "retrieved_date": "2026-12-06",
            "license": "CC BY 3.0", "sha256": sha256(args.majestic),
            "author_reported_collection": "Top million domains ranked by referring subnets.",
            "counts": majestic_counts,
        },
        "fresh_feed_check": {
            "phishtank_retrieved_file_sha256": phishtank_hash,
            "matches_stage10_snapshot": phishtank_hash == PHISHTANK_SHA256_STAGE10,
            "note": "This retrieval was not treated as fresh positives when its hash matched the Stage 10 file; positive labels come from the versioned URL-Phish dataset.",
        },
        "overlap_policy": "For training exclusion and evaluation grouping, remove a leading www. from the exact hostname; exclude all host groups present in PhiUSIIL training; keep one deterministic row per remaining normalized host; exclude conflicting-label hosts. This does not implement full registrable-domain grouping.",
        "balanced_subset_policy": "For equal-class metrics only, retain every phishing host and draw an equal-size benign host sample with NumPy seed 42. Full-cohort metrics are also reported.",
        "models": models,
        "limitations": [
            "URL-Phish includes PhishTank-derived positives and is a dated cross-dataset cohort, not a live temporal sample.",
            "Dataset source labels are used as supplied and are not independently re-adjudicated.",
            "Majestic rankings do not prove a hostname is safe; those outcomes are reported only as a weak proxy rate.",
            "The strict host-disjoint sample may have fewer than the source counts after overlap removal.",
            "Exact normalized-host exclusion does not guarantee registrable-domain, organization, or campaign disjointness.",
            "All URLs are inert strings; none are resolved, visited, or fetched.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "urlphish_counts": dataset_counts,
                      "majestic_counts": majestic_counts,
                      "models": {k: {"full": v["urlphish_full_host_disjoint_metrics"],
                                     "balanced": v["urlphish_balanced_seed42_metrics"],
                                     "majestic_proxy": v["majestic_weak_benign_proxy"]}
                                 for k, v in models.items()}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
