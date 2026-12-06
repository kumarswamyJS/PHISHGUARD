"""One-time cross-dataset evaluation on the CC BY 4.0 LegitPhish URL corpus.

URLs are parsed as inert strings only. This script does not resolve or fetch URLs.
It evaluates frozen artifacts and never fits a model or selects a threshold.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (accuracy_score, average_precision_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)

from ml.url_features import (FEATURE_NAMES, extract_url_features,
                             extract_url_features_v1, get_evaluation_hostname)
from ml.evaluate_url_external import valid_http_url

SOURCE_URL = "https://data.mendeley.com/datasets/hx4m73v2sf/2"
SOURCE_FILE_URL = "https://data.mendeley.com/public-files/datasets/hx4m73v2sf/files/0ed51e4d-d160-4047-b650-3f0801eea4aa/file_downloaded"
EXPECTED_SHA256 = "8685e7901c3b4e73eb43c106cb166cc932dd14f76960a032c713c2c32f09dbcd"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_training_hosts(path: Path) -> set[str]:
    frame = pd.read_csv(path, usecols=["URL"], dtype={"URL": "string"})
    return {host for host in frame["URL"].dropna().map(get_evaluation_hostname) if host}


def load_external(path: Path, training_hosts: set[str]) -> tuple[list[str], list[int], dict]:
    counts = {
        "data_rows": 0, "missing_or_unknown_label": 0,
        "invalid_url": 0, "training_hostname_overlap": 0,
        "duplicate_url_rows": 0, "conflicting_label_hosts": 0,
        "rows_by_source_label": {"phishing_0": 0, "legitimate_1": 0},
        "training_overlap_by_source_label": {"phishing_0": 0, "legitimate_1": 0},
        "invalid_url_by_source_label": {"phishing_0": 0, "legitimate_1": 0},
    }
    seen_urls: set[str] = set()
    host_labels: dict[str, set[int]] = {}
    host_first_url: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"URL", "ClassLabel"}.issubset(reader.fieldnames or []):
            raise ValueError("LegitPhish CSV must include URL and ClassLabel columns.")
        for row in reader:
            counts["data_rows"] += 1
            url = (row.get("URL") or "").strip()
            label_text = (row.get("ClassLabel") or "").strip()
            if label_text not in {"0", "1"}:
                counts["missing_or_unknown_label"] += 1
                continue
            source_label_name = "phishing_0" if label_text == "0" else "legitimate_1"
            counts["rows_by_source_label"][source_label_name] += 1
            if not valid_http_url(url):
                counts["invalid_url"] += 1
                counts["invalid_url_by_source_label"][source_label_name] += 1
                continue
            host = get_evaluation_hostname(url)
            if host in training_hosts:
                counts["training_hostname_overlap"] += 1
                counts["training_overlap_by_source_label"][source_label_name] += 1
                continue
            # LegitPhish: 0=phishing, 1=legitimate; normalize to phishing=1.
            host_labels.setdefault(host, set()).add(1 if label_text == "0" else 0)
            host_first_url.setdefault(host, url)
            if url in seen_urls:
                counts["duplicate_url_rows"] += 1
                continue
            seen_urls.add(url)

    counts["conflicting_label_hosts"] = sum(len(labels) != 1 for labels in host_labels.values())
    retained_hosts = [host for host, labels in host_labels.items() if len(labels) == 1]
    urls = [host_first_url[host] for host in retained_hosts]
    labels = [next(iter(host_labels[host])) for host in retained_hosts]
    counts["retained_unique_nontraining_hosts"] = len(urls)
    counts["retained_phishing_hosts"] = int(sum(labels))
    counts["retained_legitimate_hosts"] = int(len(labels) - sum(labels))
    return urls, labels, counts


def compute_metrics(labels: list[int], scores: np.ndarray, threshold: float) -> dict:
    y = np.asarray(labels, dtype=np.int8)
    predictions = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y, predictions, labels=[0, 1]).ravel()
    legitimate_f1 = float(f1_score(1 - y, 1 - predictions, zero_division=0))
    phishing_f1 = float(f1_score(y, predictions, zero_division=0))
    legitimate_recall = float(tn / (tn + fp)) if tn + fp else None
    phishing_recall = float(tp / (tp + fn)) if tp + fn else None
    return {
        "threshold": float(threshold), "probability_calibrated": False,
        "accuracy": float(accuracy_score(y, predictions)),
        "balanced_accuracy": float((legitimate_recall + phishing_recall) / 2) if legitimate_recall is not None and phishing_recall is not None else None,
        "macro_f1": float((legitimate_f1 + phishing_f1) / 2),
        "precision_phishing": float(precision_score(y, predictions, zero_division=0)),
        "recall_phishing": phishing_recall,
        "f1_phishing": phishing_f1,
        "recall_legitimate_specificity": legitimate_recall,
        "f1_legitimate": legitimate_f1,
        "roc_auc": float(roc_auc_score(y, scores)) if len(np.unique(y)) == 2 else None,
        "pr_auc_average_precision": float(average_precision_score(y, scores)) if len(np.unique(y)) == 2 else None,
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "confusion_matrix_labels": ["legitimate", "phishing"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "support": {"legitimate": int(tn + fp), "phishing": int(fn + tp)},
    }


def score(model_dir: Path, urls: list[str], batch_size: int = 5000) -> tuple[np.ndarray, dict]:
    schema = json.loads((model_dir / "feature_schema.json").read_text(encoding="utf-8"))
    if schema.get("features") != FEATURE_NAMES or schema.get("name") not in {"url_features_v1", "url_features_v2"}:
        raise ValueError(f"Unsupported model feature schema in {model_dir}.")
    policy_path = model_dir / "inference_policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {"model_version": "url-xgb-v1", "threshold": 0.5}
    threshold = float(policy["threshold"])
    model = xgb.XGBClassifier()
    model.load_model(model_dir / "url_xgb.json")
    extractor = extract_url_features_v1 if schema["name"] == "url_features_v1" else extract_url_features
    results = []
    for start in range(0, len(urls), batch_size):
        rows = [extractor(url) for url in urls[start:start + batch_size]]
        matrix = pd.DataFrame.from_records(rows, columns=FEATURE_NAMES).astype(np.float32)
        results.append(model.predict_proba(matrix)[:, 1])
    return (np.concatenate(results) if results else np.array([], dtype=np.float32)), {
        "version": policy.get("model_version", "url-xgb-v1"),
        "schema": schema["name"], "threshold": threshold,
        "model_sha256": sha256(model_dir / "url_xgb.json"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=Path("ml/data/raw/stage12_legitphish_v2.csv"))
    parser.add_argument("--training", type=Path, default=Path("ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv"))
    parser.add_argument("--v1", type=Path, default=Path("ml/artifacts/url"))
    parser.add_argument("--v2", type=Path, default=Path("ml/artifacts/url-candidate-v2"))
    parser.add_argument("--output", type=Path, default=Path("ml/artifacts/url-candidate-v2/stage12_legitphish_evaluation.json"))
    args = parser.parse_args()
    for path in (args.dataset, args.training, args.v1 / "url_xgb.json", args.v2 / "url_xgb.json"):
        if not path.is_file():
            parser.error(f"Required file not found: {path}")

    dataset_hash = sha256(args.dataset)
    if dataset_hash != EXPECTED_SHA256:
        parser.error("Dataset hash differs from the retrieved Mendeley version 2 file; inspect it before scoring.")
    urls, labels, counts = load_external(args.dataset, read_training_hosts(args.training))
    results = {}
    for name, model_dir in (("v1", args.v1), ("v2", args.v2)):
        probabilities, model_info = score(model_dir, urls)
        results[name] = {**model_info, "metrics": compute_metrics(labels, probabilities, model_info["threshold"])}

    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_type": "one-time, cross-dataset evaluation; no fitting or threshold selection performed",
        "dataset": {
            "name": "LegitPhish Dataset, Mendeley Data version 2",
            "doi": "10.17632/hx4m73v2sf.2", "source": SOURCE_URL,
            "file_source": SOURCE_FILE_URL, "retrieved_date": "2026-12-06",
            "license": "CC BY 4.0", "file_sha256": dataset_hash,
            "expected_repository_sha256": EXPECTED_SHA256,
            "label_mapping": "ClassLabel 0=phishing, 1=legitimate; normalized to phishing=1",
            "provenance_note": "Dataset authors report phishing URLs sourced from URLhaus and other repositories and legitimate URLs from sources such as Wikipedia and Stack Overflow. Labels and coverage are accepted as supplied; they are not independently re-adjudicated here.",
            "counts": counts,
        },
        "overlap_policy": "Remove evaluation hostnames found anywhere in the PhiUSIIL training source after stripping a leading www.; collapse to one deterministic URL per remaining normalized hostname; remove hosts with conflicting labels. This is still not full registrable-domain grouping.",
        "models": results,
        "limitations": [
            "The model thresholds were frozen before this dataset was scored.",
            "This is a cross-dataset test, not a temporal live-web test; dataset publication is 2025.",
            "Exact hostname exclusion does not eliminate registrable-domain, organization, or campaign overlap.",
            "The dataset label row count differs from its description by one: the CSV includes one blank ClassLabel row, which was excluded and counted.",
            "No URL is resolved, opened, or fetched; URL strings are treated as inert data.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "dataset_counts": counts, "models": {name: value["metrics"] for name, value in results.items()}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
