from __future__ import annotations

import json

from hi_ai.json_repair import repair_json, safe_parse_json


class TestRepairJson:
    def test_valid_json_unchanged(self) -> None:
        result = repair_json('{"key": "value"}')
        assert json.loads(result) == {"key": "value"}

    def test_truncated_json(self) -> None:
        result = repair_json('{"name": "test", "args": {"a": 1')
        parsed = json.loads(result)
        assert parsed["name"] == "test"

    def test_missing_quotes(self) -> None:
        result = repair_json("{name: test}")
        parsed = json.loads(result)
        assert "name" in parsed

    def test_return_objects(self) -> None:
        result = repair_json('{"x": 1}', return_objects=True)
        assert result == {"x": 1}

    def test_safe_parse_valid(self) -> None:
        assert safe_parse_json('{"a": 1}') == {"a": 1}

    def test_safe_parse_repairs(self) -> None:
        result = safe_parse_json('{"a": 1,')
        assert isinstance(result, dict)
        assert result.get("a") == 1
