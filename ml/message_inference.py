"""Pretrained message classifier plus clearly separated transparent English rules."""

from __future__ import annotations

import os
import re
from functools import lru_cache

MODEL_ID = "Horizon-Labs/phishing-scam-detector-base"
MODEL_REVISION = os.getenv("PHISHGUARD_MESSAGE_MODEL_REVISION", "main")

TACTIC_RULES = {
    "urgency": re.compile(r"\b(urgent|immediately|within\s+\d+\s*(?:minutes?|hours?|days?)|today only|expires? today|act now)\b", re.I),
    "authority_impersonation": re.compile(r"\b(police|court|government|tax department|bank|support team|official notice|account security)\b", re.I),
    "threat_or_intimidation": re.compile(r"\b(arrest|legal action|account (?:will be )?(?:closed|suspended|blocked)|fine|penalty|warrant|prosecution)\b", re.I),
    "secrecy": re.compile(r"\b(do not tell|don't tell|keep this secret|do not contact|don't contact|confidential)\b", re.I),
    "payment_pressure": re.compile(r"\b(pay|payment|transfer|fee|gift card|crypto|wire funds|send money)\b", re.I),
    "credential_request": re.compile(r"\b(password|passcode|one[- ]time code|OTP|PIN|login details|card number|CVV)\b", re.I),
    "reward_or_prize": re.compile(r"\b(you (?:have )?won|winner|prize|reward|voucher|claim your)\b", re.I),
}
URL_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.I)


@lru_cache(maxsize=1)
def _pipeline():
    try:
        from transformers import pipeline
    except ImportError as exc:
        raise RuntimeError("Install ml/requirements-stage2.txt to use the pretrained message model.") from exc
    # No random/untrained fallback: loading errors are returned to the caller.
    return pipeline(
        "text-classification",
        model=MODEL_ID,
        revision=MODEL_REVISION,
        device=-1,
        top_k=None,
        trust_remote_code=False,
    )


def analyze_message(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter message text to analyze.")
    if len(text) > 20_000:
        raise ValueError("Message is too long; limit input to 20,000 characters.")
    result = _pipeline()(text[:20_000], truncation=True, max_length=512)
    if result and isinstance(result[0], list):
        result = result[0]
    scores = {str(item["label"]).lower(): float(item["score"]) for item in result}
    if not scores:
        raise RuntimeError("The pretrained classifier returned no labels.")
    predicted = max(scores, key=scores.get)
    phrases = []
    for tactic, pattern in TACTIC_RULES.items():
        match = pattern.search(text)
        if match:
            phrases.append({"source": "rule", "tactic": tactic, "phrase": match.group(0)})
    links = URL_PATTERN.findall(text)
    label_map = {"fraud": "potentially_fraudulent", "spam": "spam_or_unwanted", "legitimate": "model_classified_legitimate"}
    return {
        "type": "message",
        "classification": label_map.get(predicted, predicted),
        "model_label": predicted,
        "model_scores_uncalibrated": scores,
        "probability_calibrated": False,
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "model_findings": {"label": predicted, "notice": "The pretrained model does not identify each social-engineering tactic."},
        "rule_findings": phrases,
        "suspicious_link_strings": links,
        "notice": "Model and rule findings are decision-support signals, not a guarantee. Verify unexpected requests through a trusted channel.",
    }
