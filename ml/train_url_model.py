"""Train and evaluate the real URL-only XGBoost classifier on PhiUSIIL URLs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit

from ml.url_features import FEATURE_NAMES, FEATURE_SCHEMA_NAME, extract_url_features, get_evaluation_hostname

SEED = 42


def read_dataset(path: Path) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, int]:
    frame = pd.read_csv(path, usecols=["URL", "label"], dtype={"URL": "string", "label": "int64"})
    frame = frame.dropna(subset=["URL", "label"])
    frame["URL"] = frame["URL"].astype(str).str.strip()
    frame = frame[frame["URL"].str.len() > 0]
    frame = frame.drop_duplicates(subset=["URL", "label"])
    conflicts = frame.groupby("URL")["label"].nunique()
    conflict_urls = set(conflicts[conflicts > 1].index)
    excluded_conflicting_urls = len(conflict_urls)
    frame = frame[~frame["URL"].isin(conflict_urls)].drop_duplicates(subset=["URL"])
    # PhiUSIIL: 0=phishing, 1=legitimate. Positive class for metrics is phishing.
    y = (1 - frame["label"].to_numpy(dtype=np.int8))
    hostnames = frame["URL"].map(get_evaluation_hostname).to_numpy()
    valid = np.fromiter((bool(host) for host in hostnames), dtype=bool, count=len(hostnames))
    frame = frame.loc[valid].reset_index(drop=True)
    y = y[valid]
    groups = hostnames[valid]
    x = pd.DataFrame.from_records(
        (extract_url_features(url) for url in frame["URL"].tolist()),
        columns=FEATURE_NAMES,
    ).astype(np.float32)
    return x, y, groups, excluded_conflicting_urls


def split_groups(groups: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    indices = np.arange(len(groups))
    train_val, test = next(GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED).split(indices, groups=groups))
    train, val = next(GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED + 1).split(train_val, groups=groups[train_val]))
    return train_val[train], train_val[val], test


def metrics(y_true: np.ndarray, probabilities: np.ndarray, threshold: float = 0.5) -> dict:
    predictions = (probabilities >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(y_true, predictions, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "probability_calibrated": False,
        "accuracy": float(accuracy_score(y_true, predictions)),
        "precision_phishing": float(precision_score(y_true, predictions, zero_division=0)),
        "recall_phishing": float(recall_score(y_true, predictions, zero_division=0)),
        "f1_phishing": float(f1_score(y_true, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, probabilities)) if len(np.unique(y_true)) == 2 else None,
        "pr_auc_average_precision": float(average_precision_score(y_true, probabilities)),
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else 0.0,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else 0.0,
        "confusion_matrix_labels": ["legitimate", "phishing"],
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "support": {"legitimate": int(tn + fp), "phishing": int(fn + tp)},
    }


def select_threshold(y_true: np.ndarray, probabilities: np.ndarray, max_fpr: float = 0.005) -> tuple[float, dict]:
    """Choose the highest-recall threshold on validation under a fixed FPR cap."""
    fpr, tpr, thresholds = roc_curve(y_true, probabilities, drop_intermediate=False)
    eligible = np.flatnonzero(fpr <= max_fpr)
    best_tpr = float(np.max(tpr[eligible]))
    best = eligible[tpr[eligible] == best_tpr]
    index = int(best[np.argmax(thresholds[best])])
    threshold = float(thresholds[index])
    return threshold, {
        "selection_data": "validation only",
        "target_max_false_positive_rate": max_fpr,
        "observed_validation_false_positive_rate": float(fpr[index]),
        "observed_validation_phishing_recall": float(tpr[index]),
        "selected_threshold": threshold,
        "probability_calibrated": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("ml/artifacts/url"))
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Dataset CSV not found: {args.input}")
    random.seed(SEED)
    np.random.seed(SEED)
    x, y, groups, excluded_conflicting_urls = read_dataset(args.input)
    train_idx, val_idx, test_idx = split_groups(groups)
    model = xgb.XGBClassifier(
        objective="binary:logistic", n_estimators=400, max_depth=6,
        learning_rate=0.05, subsample=0.85, colsample_bytree=0.9,
        reg_lambda=1.0, min_child_weight=2, tree_method="hist",
        eval_metric="logloss", random_state=SEED, n_jobs=4,
    )
    model.fit(x.iloc[train_idx], y[train_idx], eval_set=[(x.iloc[val_idx], y[val_idx])], verbose=False)
    val_prob = model.predict_proba(x.iloc[val_idx])[:, 1]
    test_prob = model.predict_proba(x.iloc[test_idx])[:, 1]
    threshold, threshold_selection = select_threshold(y[val_idx], val_prob)

    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / "url_xgb.json"
    model.save_model(model_path)
    (out / "feature_schema.json").write_text(json.dumps({"name": FEATURE_SCHEMA_NAME, "features": FEATURE_NAMES}, indent=2), encoding="utf-8")
    (out / "inference_policy.json").write_text(json.dumps({"model_version": "url-xgb-v2", "threshold": threshold, "probability_calibrated": False, "selection": threshold_selection}, indent=2), encoding="utf-8")
    dataset_hash = hashlib.sha256(args.input.read_bytes()).hexdigest()
    report = {
        "dataset": "UCI PhiUSIIL Phishing URL (Website), ID 967",
        "source": "https://archive.ics.uci.edu/dataset/967/phiusiil%2Bphishing%2Burl%2Bdataset",
        "license": "CC BY 4.0; attribute Prasad and Chandra / UCI",
        "dataset_sha256": dataset_hash,
        "dataset_rows_after_deduplication": int(len(y)),
        "excluded_conflicting_url_strings": excluded_conflicting_urls,
        "class_counts": {"legitimate": int((y == 0).sum()), "phishing": int((y == 1).sum())},
        "grouping": "lowercased hostname after stripping a leading www.; not full registrable-domain grouping",
        "split_counts": {"train": len(train_idx), "validation": len(val_idx), "test": len(test_idx)},
        "seed": SEED,
        "feature_schema": f"{FEATURE_SCHEMA_NAME}; lexical URL string features only",
        "model": {"library": "xgboost", "version": xgb.__version__, "n_estimators": 400, "max_depth": 6},
        "positive_label": "phishing",
        "validation_at_0_5": metrics(y[val_idx], val_prob),
        "validation_at_selected_threshold": metrics(y[val_idx], val_prob, threshold),
        "threshold_selection": threshold_selection,
        "test_at_0_5": metrics(y[test_idx], test_prob),
        "test_at_selected_threshold": metrics(y[test_idx], test_prob, threshold),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "Source labels/features were collected by the dataset authors; the held-out split is not a current temporal benchmark.",
            "Only URL-string features are used; source page-derived features are deliberately excluded.",
            "Probability scores are not calibrated.",
            "Hostname grouping is not equivalent to registrable-domain grouping for all public suffixes.",
        ],
    }
    (out / "evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Persist a compact SHAP global summary and one real held-out example.
    explainer = shap.TreeExplainer(model)
    held = x.iloc[test_idx[: min(1000, len(test_idx))]]
    shap_values = explainer.shap_values(held)
    if isinstance(shap_values, list):
        shap_values = shap_values[-1]
    values = np.asarray(shap_values)
    importance = sorted(
        ((name, float(np.mean(np.abs(values[:, index])))) for index, name in enumerate(FEATURE_NAMES)),
        key=lambda pair: pair[1], reverse=True,
    )
    (out / "shap_global.json").write_text(json.dumps({"method": "SHAP TreeExplainer", "sample_count": len(held), "mean_absolute_contribution": dict(importance)}, indent=2), encoding="utf-8")
    sample = x.iloc[[int(test_idx[0])]]
    sample_shap = np.asarray(explainer.shap_values(sample))
    if sample_shap.ndim == 3:
        sample_shap = sample_shap[0, :, -1]
    elif sample_shap.ndim == 2:
        sample_shap = sample_shap[0]
    explanation = sorted(
        ((name, float(sample_shap[index])) for index, name in enumerate(FEATURE_NAMES)),
        key=lambda pair: abs(pair[1]), reverse=True,
    )[:10]
    (out / "shap_example.json").write_text(json.dumps({"warning": "Actual held-out feature vector; source URL intentionally omitted.", "top_contributions": explanation}, indent=2), encoding="utf-8")
    print(json.dumps({"model": str(model_path), "threshold_selection": threshold_selection, "validation_at_selected_threshold": report["validation_at_selected_threshold"], "test_at_selected_threshold": report["test_at_selected_threshold"], "shap_summary": str(out / "shap_global.json")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
