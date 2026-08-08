from __future__ import annotations

import json
from typing import Any

from hi_ai.exceptions import JSONRepairError

try:
    from json_repair import repair_json as _repair_json

    _HAS_JSON_REPAIR = True
except ImportError:  # pragma: no cover
    _HAS_JSON_REPAIR = False


def repair_json(text: str, *, return_objects: bool = False) -> str | Any:
    """Repair malformed JSON from LLM output.

    If return_objects is True, returns the parsed Python object.
    Otherwise returns the repaired JSON string.
    """
    if not _HAS_JSON_REPAIR:
        try:
            parsed = json.loads(text)
            if return_objects:
                return parsed
            return json.dumps(parsed)
        except json.JSONDecodeError as e:
            raise JSONRepairError(
                f"json-repair library not available and input is invalid: {e}"
            ) from e

    try:
        result = _repair_json(text, return_objects=return_objects)
        return result
    except Exception as e:
        raise JSONRepairError(f"Failed to repair JSON: {e}") from e


def safe_parse_json(text: str) -> Any:
    """Parse JSON, attempting repair if initial parse fails."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return repair_json(text, return_objects=True)
