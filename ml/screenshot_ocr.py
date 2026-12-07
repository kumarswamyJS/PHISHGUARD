"""Local image validation and QR decoding, with OCR delegated to Gemini."""

from __future__ import annotations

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
    if not any(header.startswith(signature) for signature in SIGNATURES[path.suffix.lower()]):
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
        raise RuntimeError("Install Pillow from ml/requirements-local.txt to validate screenshots.") from exc


def decode_qr_codes(path: str | Path) -> list[str]:
    """Decode QR payloads locally; never navigate to decoded URLs."""
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Install OpenCV from ml/requirements-local.txt to inspect QR codes.") from exc
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError("The screenshot could not be decoded as an image.")
    detector = cv2.QRCodeDetector()
    try:
        found, decoded, _points, _straight = detector.detectAndDecodeMulti(image)
        if found:
            return list(dict.fromkeys(value.strip() for value in decoded if value and value.strip()))[:20]
    except cv2.error:
        # Fall through to the single-code path for builds without multi-code support.
        pass
    value, _points, _straight = detector.detectAndDecode(image)
    return [value.strip()] if value and value.strip() else []


def extract_screenshot_text(path: str | Path) -> dict:
    image_path = Path(path)
    _validate_image(image_path)
    from ml.gemini_image_inference import extract_image_text
    return extract_image_text(image_path)
