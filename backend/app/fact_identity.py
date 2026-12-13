"""Identity of JSON facts, not applicant eligibility.

Python considers True == 1 and False == 0 even inside nested containers.
These must remain distinct in a typed fact model and in What-if snapshots.
JSON numeric representations (e.g. 6 and 6.0) denote the same number.
"""
from __future__ import annotations

from typing import Any


def same_json_fact(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same_json_fact(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same_json_fact(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def changed_profile_fields(baseline: dict, scenario: dict) -> list[str]:
    """Track exact top-level changes, including nested types and key presence."""
    return sorted(k for k in baseline.keys() | scenario.keys()
                  if k not in baseline or k not in scenario
                  or not same_json_fact(baseline[k], scenario[k]))
