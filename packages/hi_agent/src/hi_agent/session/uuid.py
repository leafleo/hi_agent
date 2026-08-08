"""UUID v7 generation for session IDs."""

from __future__ import annotations

import time
import uuid


def uuid7() -> str:
    """Generate a time-ordered UUID v7.

    JavaScript equivalent: uuidv7 from @earendil-works/pi-ai
    Returns a string representation for JSON compatibility.
    """
    ts_ms = int(time.time() * 1000)
    ts = ts_ms & 0xFFFFFFFFFFFF
    ver = 7
    rand = uuid.uuid4().int & 0xFFFFFFFFFFFF
    val = (ts << 16) | (ver << 12) | rand
    return str(uuid.UUID(int=val))


__all__ = ["uuid7"]
