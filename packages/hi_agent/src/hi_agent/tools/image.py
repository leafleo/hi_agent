"""Image handling utilities for tools."""

from __future__ import annotations

import base64
import struct


_SUPPORTED_MIME_TYPES = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/gif": [b"GIF87a", b"GIF89a"],
    "image/webp": [b"RIFF"],
}

IMAGE_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
}


def detect_supported_image_mime_type(data: bytes) -> str | None:
    """Detect image type from file header bytes."""
    for mime_type, signatures in _SUPPORTED_MIME_TYPES.items():
        for sig in signatures:
            if data.startswith(sig):
                return mime_type

    # Check for WebP in RIFF container
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"

    return None


def encode_base64(data: bytes) -> str:
    """Base64 encode bytes for LLM image content."""
    return base64.b64encode(data).decode("ascii")


def get_image_extension(mime_type: str) -> str | None:
    """Get file extension for a MIME type."""
    for ext, mt in IMAGE_EXTENSIONS.items():
        if mt == mime_type:
            return ext
    return None
