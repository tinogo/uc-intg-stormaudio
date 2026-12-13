"""Tests for the helper functions."""

import json

import pytest

from uc_intg_stormaudio.helpers import fix_json


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ('["BD-Player", 1, 1]', ["BD-Player", 1, 1]),
        ("[1]", [1]),
        ('["My "Best" TV", 3, 0]', ['My "Best" TV', 3, 0]),
        ('["Default", 175, "["1"]", 0, 0]', ["Default", 175, '["1"]', 0, 0]),
        ('["BD-Player",1,1]', ["BD-Player", 1, 1]),
        ('[1, "My "Best" TV"]', [1, 'My "Best" TV']),
        ('[1,"My "Best" TV",2]', [1, 'My "Best" TV', 2]),
        ('["My "TV"", 1]', ['My "TV"', 1]),
    ],
)
def test_fix_json_escapes_internal_quotes(payload: str, expected: list) -> None:
    assert json.loads(fix_json(payload)) == expected
