"""Frozen cross-corpus evaluation on independent ISCX and PhishStorm URL sets.

Only inert URL strings are parsed. No DNS lookup, HTTP request, model fit, or
threshold selection occurs. These sources are host-only; a neutral HTTPS prefix
is used for parsing, and the format-neutral candidate is the primary result.
"""

from __future__ import annotations

import argparse
import bz2
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (accuracy_score, average_precision_score,
                             confusion_matrix, f1_score, precision_score,
                             roc_auc_score)

from ml.url_features import (FEATURE_NAMES, extract_url_features,
                             extract_url_features_v1, get_evaluation_hostname)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "ml/data/raw/stage16_phishvn_transfer"
SOURCE = {
    "iscx_url2016": {
        "file": "iscx_compphish.csv",
        "source": "ISCX-URL2016, Canadian Institute for Cybersecurity, redistributed in PhishVN URL benchmark",
        "rows_expected": 15894,
        "sha256": "262cda62f9206b5782f69938b961e11b374581c5d67ac43b0c7f06b26007c2af",
    },
    "phishstorm": {
        "file": "phishstorm_compphish.csv",
        "source": "PhishStorm, Aalto University, redistributed in PhishVN URL benchmark",
        "rows_expected": 20000,
        "sha256": "549e19137753b5cecf9506fb13e9b9aa3776d09270f2ccb5dc9c29b1222cd07e",
    },
}
MODELS = {
    "deployed_v1": ROOT / "ml/artifacts/url",
    "candidate_v2": ROOT / "ml/artifacts/url-candidate-v2",
    "stage14_full_v2": ROOT / "ml/artifacts/url-stage14/full_v2",
    "stage14_path_neutral": ROOT / "ml/artifacts/url-stage14/path_neutral",
    "stage14_format_neutral": ROOT / "ml/artifacts/url-stage14/format_neutral",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def parseable_url(value: str) -> str:
    value = value.strip()
    parts = urlsplit(value if "://" in value else "https://" + value)
    if not parts.hostname:
        return ""
    return value if "://" in value else "https://" + value


def url_column_hosts(path: Path, url_column: str, compressed: bool = False) -> set[str]:
    opener = bz2.open if compressed else open
    mode = "rt" if compressed else "r"
    hosts: set[str] = set()
    try:
        with opener(path, mode, encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if url_column not in (reader.fieldnames or []):
                return hosts
            for row in reader:
                url = parseable_url(row.get(url_column) or "")
                host = get_evaluation_hostname(url) if url else ""
                if host:
                    hosts.add(host)
    except FileNotFoundError:
        pass
    return hosts


def prior_hosts(training_path: Path) -> set[str]:
    known = url_column_hosts(training_path, "URL")
    # Also exclude every host used in earlier labeled cross-source reports.
    for name, col in (("stage12_legitphish_v2.csv", "URL"), ("stage13_urlphish_v2.csv", "url")):
        known |= url_column_hosts(ROOT / "ml/data/raw" / name, col)
    known |= url_column_hosts(ROOT / "ml/data/raw/stage13_phishtank_online_valid.csv.bz2", "url", compressed=True)
    return known


def read_corpus(path: Path, source_name: str, excluded_hosts: set[str]) -> tuple[list[tuple[str, str, int]], dict]:
    counts = {"rows": 0, "invalid": 0, "unknown_label": 0, "excluded_prior_host_overlap": 0}
    labels_by_host: dict[str, set[int]] = defaultdict(set)
    first_url: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"url", "label"}.issubset(reader.fieldnames or []):
            raise ValueError(f"{path.name} needs url and label columns")
        for row in reader:
            counts["rows"] += 1
            text = (row.get("label") or "").strip()
            if text not in {"0", "1"}:
                counts["unknown_label"] += 1
                continue
            url = parseable_url(row.get("url") or "")
            if not url:
                counts["invalid"] += 1
                continue
            host = get_evaluation_hostname(url)
            if host in excluded_hosts:
                counts["excluded_prior_host_overlap"] += 1
                continue
            # Benchmark sources consistently encode 1=phishing, 0=benign.
            labels_by_host[host].add(int(text))
            first_url.setdefault(host, url)

    conflicts = {host for host, ys in labels_by_host.items() if len(ys) != 1}
    rows = [(host, first_url[host], next(iter(labels_by_host[host])))
            for host in first_url if host not in conflicts]
    counts.update({
        "duplicate_rows_collapsed_to_host": counts["rows"] - counts["invalid"] - counts["unknown_label"] - counts["excluded_prior_host_overlap"] - len(first_url),
        "conflicting_label_hosts_removed": len(conflicts),
        "retained_unique_hosts": len(rows),
        "retained_benign_hosts": sum(y == 0 for _, _, y in rows),
        "retained_phishing_hosts": sum(y == 1 for _, _, y in rows),
        "source": source_name,
    })
    return rows, counts


def load_model(model_dir: Path) -> tuple[xgb.XGBClassifier, list[str], object, dict]:
    schema = json.loads((model_dir / "feature_schema.json").read_text(encoding="utf-8"))
    names = schema.get("features")
    if not isinstance(names, list) or not names or any(n not in FEATURE_NAMES for n in names):
        raise ValueError(f"Unsupported schema in {model_dir}")
    policy_path = model_dir / "inference_policy.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {
        "model_version": "url-xgb-v1", "threshold": 0.5, "probability_calibrated": False,
    }
    model = xgb.XGBClassifier()
    model.load_model(model_dir / "url_xgb.json")
    extractor = extract_url_features_v1 if schema.get("name") == "url_features_v1" else extract_url_features
    return model, names, extractor, {
        "model_version": policy.get("model_version", model_dir.name),
        "schema": schema["name"], "threshold_frozen": float(policy["threshold"]),
        "probability_calibrated": False,
        "model_sha256": sha256(model_dir / "url_xgb.json"),
    }


def summarize(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    pred = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    specificity = float(tn / (tn + fp)) if tn + fp else None
    recall = float(tp / (tp + fn)) if tp + fn else None
    return {
        "threshold": threshold,
        "accuracy": float(accuracy_score(y, pred)),
        "balanced_accuracy": (specificity + recall) / 2 if specificity is not None and recall is not None else None,
        "macro_f1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "precision_phishing": float(precision_score(y, pred, zero_division=0)),
        "recall_phishing": recall,
        "specificity_benign": specificity,
        "false_positive_rate": float(fp / (tn + fp)) if tn + fp else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "roc_auc": float(roc_auc_score(y, scores)) if len(np.unique(y)) == 2 else None,
        "pr_auc_average_precision": float(average_precision_score(y, scores)) if len(np.unique(y)) == 2 else None,
        "confusion_matrix_labels": ["benign", "phishing"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "support": {"benign": int(tn + fp), "phishing": int(fn + tp)},
        "scores_calibrated": False,
    }


def evaluate(model: xgb.XGBClassifier, feature_names: list[str], extractor,
             rows: list[tuple[str, str, int]], threshold: float) -> dict:
    urls = [url for _, url, _ in rows]
    y = np.asarray([label for _, _, label in rows], dtype=np.int8)
    parts = []
    for start in range(0, len(urls), 4096):
        batch = urls[start:start + 4096]
        features = [extractor(url) for url in batch]
        matrix = pd.DataFrame.from_records(features, columns=feature_names).astype(np.float32)
        parts.append(model.predict_proba(matrix)[:, 1])
    scores = np.concatenate(parts) if parts else np.asarray([], dtype=np.float32)
    return summarize(y, scores, threshold)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--training", type=Path, default=ROOT / "ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "ml/artifacts/url-stage16/external_evaluation.json")
    args = parser.parse_args()

    prior = prior_hosts(args.training)
    datasets, counts = {}, {}
    hashes = {}
    for key, meta in SOURCE.items():
        path = args.data_dir / meta["file"]
        actual = sha256(path)
        if actual != meta["sha256"]:
            raise ValueError(f"Checksum mismatch for {path.name}")
        hashes[key] = actual
        rows, counts[key] = read_corpus(path, meta["source"], prior)
        if counts[key]["rows"] != meta["rows_expected"]:
            raise ValueError(f"Unexpected row count for {path.name}")
        datasets[key] = rows

    # Remove hosts present in both external sources so corpus-level reporting is disjoint.
    shared = {host for host, _, _ in datasets["iscx_url2016"]} & {host for host, _, _ in datasets["phishstorm"]}
    for key in datasets:
        datasets[key] = [row for row in datasets[key] if row[0] not in shared]
        counts[key]["cross_corpus_overlap_hosts_removed"] = len(shared)
        counts[key]["retained_unique_hosts"] = len(datasets[key])
        counts[key]["retained_benign_hosts"] = sum(y == 0 for _, _, y in datasets[key])
        counts[key]["retained_phishing_hosts"] = sum(y == 1 for _, _, y in datasets[key])

    output = {
        "stage": 16,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation": "Frozen cross-corpus transfer; no fitting or threshold tuning",
        "label_convention": "1=phishing, 0=benign",
        "input_handling": "host-only inert strings; scheme-less rows get a synthetic https:// prefix for parsing; no URL resolution or requests",
        "caveat": "These balanced external corpora contain host-only strings with no paths. The format-neutral Stage 14 candidate is the most directly interpretable result; scheme-dependent candidates receive the same synthetic HTTPS scheme.",
        "selection_or_promotion": "No candidate is selected or promoted by this evaluation.",
        "source_bundle": {
            "title": "PhishVN URL benchmark: the external transfer corpora",
            "doi": "10.5281/zenodo.23338781",
            "url": "https://zenodo.org/records/23338781",
            "license": "CC BY 4.0 for derived selection and feature columns; source datasets retain their publisher terms",
            "sha256": hashes,
            "excluded_phiusiil_file": "The bundle's PhiUSIIL sample was intentionally not scored because PhiUSIIL is PHISHGUARD's training source.",
        },
        "prior_known_host_exclusion_count": len(prior),
        "cross_corpus_shared_host_count_removed": len(shared),
        "datasets": {},
    }
    loaded = {name: load_model(folder) for name, folder in MODELS.items()}
    for dataset_name, rows in datasets.items():
        output["datasets"][dataset_name] = {
            "source": SOURCE[dataset_name]["source"],
            "preparation_counts": counts[dataset_name],
            "models": {},
        }
        for model_name, (model, feature_names, extractor, info) in loaded.items():
            output["datasets"][dataset_name]["models"][model_name] = {
                **info,
                "metrics": evaluate(model, feature_names, extractor, rows, info["threshold_frozen"]),
            }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        name: {
            "retained": output["datasets"][name]["preparation_counts"]["retained_unique_hosts"],
            "benign": output["datasets"][name]["preparation_counts"]["retained_benign_hosts"],
            "phishing": output["datasets"][name]["preparation_counts"]["retained_phishing_hosts"],
            "models": {model: data["metrics"] for model, data in output["datasets"][name]["models"].items()},
        } for name in output["datasets"]
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
