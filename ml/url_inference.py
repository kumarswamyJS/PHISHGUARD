"""URL inference adapter using the shared local Qwen3-VL model."""

from ml.qwen3_vl_inference import analyze_url


class URLDetector:
    """Compatibility wrapper for the API's existing detector interface."""

    def analyze(self, url: str) -> dict:
        return analyze_url(url)
