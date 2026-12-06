"""Bounded local image validation and PaddleOCR extraction (not classification)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
SIGNATURES = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
}


def _validate_image(path: Path) -> None:
    if path.suffix.lower() not in SIGNATURES:
        raise ValueError("Use a PNG, JPEG, or WEBP screenshot.")
    size = path.stat().st_size
    if not 0 < size <= MAX_BYTES:
        raise ValueError("Screenshot must be smaller than 8 MB.")
    with path.open("rb") as stream:
        header = stream.read(12)
    signatures = SIGNATURES[path.suffix.lower()]
    if not any(header.startswith(signature) for signature in signatures):
        raise ValueError("The file contents do not match the selected image type.")
    if path.suffix.lower() == ".webp" and header[8:12] != b"WEBP":
        raise ValueError("The WEBP signature is invalid.")
    try:
        from PIL import Image
        with Image.open(path) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Unsupported image format.")
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Screenshot dimensions are too large.")
            image.verify()
    except ImportError as exc:
        raise RuntimeError("Install Pillow from ml/requirements-stage2.txt to validate screenshots.") from exc


@lru_cache(maxsize=1)
def _ocr_engine():
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError("Install a compatible PaddleOCR/PaddlePaddle CPU build before using screenshot analysis.") from exc
    return PaddleOCR(
        lang="en",
        device="cpu",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def extract_screenshot_text(path: str | Path) -> dict:
    image_path = Path(path)
    _validate_image(image_path)
    result = _ocr_engine().predict(str(image_path))
    lines = []
    for page in result or []:
        page_data = page.json.get("res", {}) if hasattr(page, "json") else page
        texts = page_data.get("rec_texts", []) if isinstance(page_data, dict) else []
        confidences = page_data.get("rec_scores", []) if isinstance(page_data, dict) else []
        for index, text in enumerate(texts):
            lines.append({"text": str(text), "ocr_score": float(confidences[index]) if index < len(confidences) else None})
    return {
        "type": "screenshot_ocr",
        "extracted_text": "\n".join(item["text"] for item in lines),
        "lines": lines,
        "status": "text_found" if lines else "no_text_detected",
        "requires_user_review": True,
        "notice": "OCR can miss or misread text. Review and edit the extracted text before message analysis.",
    }
