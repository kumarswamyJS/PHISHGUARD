"""Inference for the trained URL XGBoost model. No fallback predictions are provided."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import shap
import xgboost as xgb

from ml.url_features import FEATURE_NAMES, extract_url_features, extract_url_features_v1


class URLDetector:
    def __init__(self, model_dir: str | Path = "ml/artifacts/url") -> None:
        self.model_dir = Path(model_dir)
        model_path = self.model_dir / "url_xgb.json"
        schema_path = self.model_dir / "feature_schema.json"
        policy_path = self.model_dir / "inference_policy.json"
        if not model_path.is_file() or not schema_path.is_file():
            raise FileNotFoundError("Trained URL model is missing. Run ml/train_url_model.py on the approved dataset first.")
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.feature_names = schema.get("features")
        if (not isinstance(self.feature_names, list) or not self.feature_names
                or len(set(self.feature_names)) != len(self.feature_names)
                or any(name not in FEATURE_NAMES for name in self.feature_names)):
            raise ValueError("Model feature schema does not match this inference code.")
        schema_name = schema.get("name")
        if schema_name not in {"url_features_v1", "url_features_v2", "url_features_v3"}:
            raise ValueError("Unsupported URL feature schema version.")
        self.extract_features = extract_url_features_v1 if schema_name == "url_features_v1" else extract_url_features
        self.model = xgb.XGBClassifier()
        self.model.load_model(model_path)
        policy = json.loads(policy_path.read_text(encoding="utf-8")) if policy_path.is_file() else {"model_version": "url-xgb-v1", "threshold": 0.5, "probability_calibrated": False}
        self.threshold = float(policy["threshold"])
        if not 0.0 <= self.threshold <= 1.0:
            raise ValueError("URL model threshold must be between 0 and 1.")
        self.model_version = str(policy.get("model_version", "url-xgb-v1"))
        self.explainer = shap.TreeExplainer(self.model)

    def analyze(self, url: str) -> dict:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("Enter a URL to analyze.")
        raw = url.strip()
        if any(character.isspace() or ord(character) < 32 for character in raw):
            raise ValueError("The URL must not contain spaces or control characters.")
        try:
            parts = urlsplit(raw)
            port = parts.port
        except ValueError as exc:
            raise ValueError("The URL is malformed.") from exc
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError("Enter a complete URL beginning with http:// or https://.")
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("The URL port is outside the valid range.")
        features = self.extract_features(raw)
        row = pd.DataFrame([[features[name] for name in self.feature_names]], columns=self.feature_names, dtype=np.float32)
        score = float(self.model.predict_proba(row)[0, 1])
        label = "potentially_phishing" if score >= self.threshold else "likely_legitimate"
        values = np.asarray(self.explainer.shap_values(row))
        if values.ndim == 3:
            values = values[0, :, -1]
        else:
            values = values.reshape(-1)
        contributions = sorted(
            ({"feature": name, "contribution": float(values[index])} for index, name in enumerate(self.feature_names)),
            key=lambda entry: abs(entry["contribution"]), reverse=True,
        )[:8]
        return {
            "type": "url",
            "classification": label,
            "phishing_score_uncalibrated": score,
            "probability_calibrated": False,
            "threshold": self.threshold,
            "explanation_method": "SHAP TreeExplainer",
            "explanation_scale": "raw model margin (log-odds); contributions are not probability points",
            "feature_contributions": contributions,
            "model_version": self.model_version,
            "notice": "This is a model indication, not a guarantee. Do not open a suspicious URL based on this result.",
        }
