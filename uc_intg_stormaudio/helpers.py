"""
This module provides some helper functions.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""


def fix_json(s: str) -> str:
    """Fix malformed JSON from the device by escaping internal quotes."""
    result = []
    for i, char in enumerate(s):
        if char == '"' and not _is_delimiter(s, i):
            result.append("\\")
        result.append(char)
    return "".join(result)


def _is_delimiter(s: str, i: int) -> bool:
    """
    Return whether the quote at index i starts or ends a string value.

    A string starts right after "[", "," or ", " and ends right before "]" or ",".
    """
    is_start = i == 1 or s[:i].endswith((",", ", "))
    is_end = i == len(s) - 2 or s.startswith(",", i + 1)
    return is_start or is_end
