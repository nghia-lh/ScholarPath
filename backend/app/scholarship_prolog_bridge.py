from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

RULES_FILE = (
    Path(__file__).resolve().parents[2]
    / "prolog"
    / "core"
    / "scholarship_rules.pl"
)

VALID_OPERATORS = {"equals", "minimum", "one_of"}
VALID_STATUSES = {"satisfied", "violated", "unknown"}


def prolog_value(value: Any) -> str:
    """Chuyển giá trị đơn giản sang cú pháp Prolog an toàn."""
    if value is None:
        return "unknown"

    if isinstance(value, bool):
        raise ValueError("Boolean values are not supported")

    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ValueError("Numeric value must be finite")
        return repr(value)

    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=True)

    if isinstance(value, list):
        return "[" + ",".join(prolog_value(v) for v in value) + "]"

    raise ValueError("Unsupported value type")


def check_with_prolog(
    operator: str,
    expected: Any,
    actual: Any,
) -> dict[str, Any]:
    """Gọi SWI-Prolog để đánh giá một điều kiện."""

    if operator not in VALID_OPERATORS:
        raise ValueError("Unsupported operator")

    if operator == "minimum":
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
        ):
            raise ValueError("minimum requires a numeric threshold")

    if operator == "one_of" and not isinstance(expected, list):
        raise ValueError("one_of requires a list")

    if isinstance(actual, (list, dict)):
        raise ValueError("Actual value must be scalar")

    swipl = shutil.which("swipl")
    if not swipl:
        raise RuntimeError("SWI-Prolog is not installed")

    requirement = (
        f"{operator}({prolog_value(expected)})"
    )
    actual_term = prolog_value(actual)

    goal = (
        "scholarship_rules:check_requirement("
        f"{requirement},{actual_term},Status),"
        "write(Status)"
    )

    process = subprocess.run(
        [
            swipl,
            "-q",
            "-s",
            str(RULES_FILE),
            "-g",
            goal,
            "-t",
            "halt",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr.strip() or "Prolog evaluation failed"
        )

    status = process.stdout.strip()

    if status not in VALID_STATUSES:
        raise RuntimeError("Unexpected Prolog result")

    return {
        "operator": operator,
        "expected": expected,
        "actual": actual,
        "status": status,
        "reasoning_engine": "swi_prolog",
    }

def combine_with_prolog(statuses: list[str]) -> str:
    """Dùng SWI-Prolog kết hợp nhiều trạng thái theo AND."""

    if not statuses:
        return "unknown"

    if any(
        status not in VALID_STATUSES
        for status in statuses
    ):
        raise ValueError("Invalid eligibility status")

    swipl = shutil.which("swipl")

    if not swipl:
        raise RuntimeError("SWI-Prolog is not installed")

    terms = ",".join(statuses)

    goal = (
        "scholarship_rules:combine_results("
        f"[{terms}],Status),write(Status)"
    )

    process = subprocess.run(
        [
            swipl,
            "-q",
            "-s",
            str(RULES_FILE),
            "-g",
            goal,
            "-t",
            "halt",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr.strip()
            or "Prolog combination failed"
        )

    status = process.stdout.strip()

    if status not in VALID_STATUSES:
        raise RuntimeError("Unexpected Prolog status")

    return status
