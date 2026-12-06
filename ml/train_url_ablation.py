"""Train Stage 14 feature-ablation candidates on PhiUSIIL train/validation only."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import xgboost as xgb

from ml.train_url_model import metrics, read_dataset, select_threshold, split_groups
from ml.url_features import FEATURE_NAMES

SEED = 42
MAX_VALIDATION_FPR = 0.005
VARIANTS = {
    "full_v2": list(FEATURE_NAMES),
    # The prior external results showed path and lure-word shortcuts. Test removing them.
    "path_neutral": [name for name in FEATURE_NAMES if name not in {
        "path_length", "path_segment_count", "has_suspicious_keyword",
    }],
    # Also remove scheme shortcuts that strongly separated the original dataset sources.
    "format_neutral": [name for name in FEATURE_NAMES if name not in {
        "path_length", "path_segment_count", "has_suspicious_keyword",
        "uses_http", "uses_https",
    }],
}


def model_metrics(y: np.ndarray, probabilities: np.ndarray, threshold: float) -> dict:
    return metrics(y, probabilities, threshold)


def train_variant(x, y: np.ndarray, train_idx: np.ndarray, val_idx: np.ndarray,
                  test_idx: np.ndarray, features: list[str], output_dir: Path,
                  variant_name: str, dataset_hash: str) -> dict:
    model = xgb.XGBClassifier(
        objective="binary:logistic", n_estimators=400, max_depth=6,
        learning_rate=0.05, subsample=0.85, colsample_bytree=0.9,
        reg_lambda=1.0, min_child_weight=2, tree_method="hist",
        eval_metric="logloss", random_state=SEED, n_jobs=4,
    )
    model.fit(x.iloc[train_idx][features], y[train_idx],
              eval_set=[(x.iloc[val_idx][features], y[val_idx])], verbose=False)
    val_prob = model.predict_proba(x.iloc[val_idx][features])[:, 1]
    test_prob = model.predict_proba(x.iloc[test_idx][features])[:, 1]
    threshold, selection = select_threshold(y[val_idx], val_prob, MAX_VALIDATION_FPR)

    out = output_dir / variant_name
    out.mkdir(parents=True, exist_ok=True)
    model_path = out / "url_xgb.json"
    model.save_model(model_path)
    schema = {"name": "url_features_v2" if features == FEATURE_NAMES else "url_features_v3", "features": features}
    (out / "feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    policy = {"model_version": f"url-stage14-{variant_name}", "threshold": threshold,
              "probability_calibrated": False, "selection": selection}
    (out / "inference_policy.json").write_text(json.dumps(policy, indent=2), encoding="utf-8")
    report = {
        "variant": variant_name, "feature_schema": schema,
        "dataset_sha256": dataset_hash, "seed": SEED,
        "split_counts": {"train": int(len(train_idx)), "validation": int(len(val_idx)), "test": int(len(test_idx))},
        "model": {"library": "xgboost", "version": xgb.__version__, "n_estimators": 400, "max_depth": 6},
        "threshold_selection": selection,
        "validation_at_0_5": model_metrics(y[val_idx], val_prob, 0.5),
        "validation_at_selected_threshold": model_metrics(y[val_idx], val_prob, threshold),
        "test_at_0_5": model_metrics(y[test_idx], test_prob, 0.5),
        "test_at_selected_threshold": model_metrics(y[test_idx], test_prob, threshold),
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "selection_rule": "Candidate ranking uses validation phishing recall under validation FPR <=0.5%; test scores are not used to select the winner.",
    }
    (out / "evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("ml/data/raw/PhiUSIIL_Phishing_URL_Dataset.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("ml/artifacts/url-stage14"))
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"Dataset CSV not found: {args.input}")
    random.seed(SEED)
    np.random.seed(SEED)
    x, y, groups, excluded_conflicts = read_dataset(args.input)
    train_idx, val_idx, test_idx = split_groups(groups)
    dataset_hash = hashlib.sha256(args.input.read_bytes()).hexdigest()
    results = [train_variant(x, y, train_idx, val_idx, test_idx, features,
                             args.output_dir, name, dataset_hash)
               for name, features in VARIANTS.items()]
    # Both candidates use only validation data for ranking; test metrics remain reporting-only.
    best = max(results, key=lambda item: item["validation_at_selected_threshold"]["recall_phishing"])
    summary = {
        "dataset": "UCI PhiUSIIL Phishing URL (Website), ID 967",
        "dataset_sha256": dataset_hash,
        "excluded_conflicting_url_strings": excluded_conflicts,
        "validation_target_max_fpr": MAX_VALIDATION_FPR,
        "winner_by_validation_only": best["variant"],
        "candidates": results,
        "limitations": [
            "This is feature-ablation selection on one labeled source; do not interpret it as external validation.",
            "The grouped split is by normalized input hostname only and is not complete registrable-domain grouping.",
            "Candidate models remain isolated from the application default until a fresh cross-source test supports promotion.",
        ],
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "ablation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output_dir / "ablation_summary.json"),
                      "winner_by_validation_only": summary["winner_by_validation_only"],
                      "candidates": [{"name": item["variant"],
                                      "threshold": item["threshold_selection"]["selected_threshold"],
                                      "validation_recall": item["validation_at_selected_threshold"]["recall_phishing"],
                                      "validation_fpr": item["validation_at_selected_threshold"]["false_positive_rate"],
                                      "test_recall": item["test_at_selected_threshold"]["recall_phishing"],
                                      "test_fpr": item["test_at_selected_threshold"]["false_positive_rate"]}
                                     for item in results]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
