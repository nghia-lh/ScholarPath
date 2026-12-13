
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

VALID_OPERATORS = {
    "equals",
    "minimum",
    "maximum",
    "one_of",
}

VALID_STATUSES = {
    "satisfied",
    "violated",
    "unknown",
}

VALID_COMBINATIONS = {
    "and",
    "or",
}


def prolog_value(value: Any) -> str:
    """Convert a supported Python value into a Prolog term."""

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
        return (
            "["
            + ",".join(prolog_value(item) for item in value)
            + "]"
        )

    raise ValueError("Unsupported Prolog value type")


def run_prolog(goal: str) -> str:
    """
    Run a goal constructed exclusively from validated
    operators and serialized values.
    """

    swipl = shutil.which("swipl")

    if not swipl:
        raise RuntimeError("SWI-Prolog is not installed")

    if not RULES_FILE.is_file():
        raise RuntimeError(
            f"Missing Prolog rules: {RULES_FILE}"
        )

    try:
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
    except (subprocess.TimeoutExpired, OSError, UnicodeError) as exc:
        raise RuntimeError("SWI-Prolog execution unavailable or timed out") from exc

    if process.returncode != 0:
        raise RuntimeError(
            process.stderr.strip()
            or "SWI-Prolog execution failed"
        )

    status = process.stdout.strip()

    if status not in VALID_STATUSES:
        raise RuntimeError(
            f"Unexpected SWI-Prolog result: {status!r}"
        )

    return status


def check_with_prolog(
    operator: str,
    expected: Any,
    actual: Any,
) -> dict[str, Any]:
    """Evaluate a verified atomic requirement."""

    if operator not in VALID_OPERATORS:
        raise ValueError(
            f"Unsupported requirement operator: {operator}"
        )

    if operator in {"minimum", "maximum"}:
        if (
            isinstance(expected, bool)
            or not isinstance(expected, (int, float))
            or not math.isfinite(expected)
        ):
            raise ValueError(
                f"{operator} requires a finite numeric threshold"
            )

    if operator == "one_of":
        if not isinstance(expected, list):
            raise ValueError(
                "one_of requires a list of allowed values"
            )

    if isinstance(actual, (list, dict)):
        raise ValueError(
            "Actual value must be scalar"
        )

    requirement = (
        f"{operator}({prolog_value(expected)})"
    )

    actual_term = prolog_value(actual)

    goal = (
        "scholarship_rules:check_requirement("
        f"{requirement},{actual_term},Status),"
        "write(Status)"
    )

    status = run_prolog(goal)

    return {
        "operator": operator,
        "expected": expected,
        "actual": actual,
        "status": status,
        "reasoning_engine": "swi_prolog",
    }


def combine_with_prolog(
    statuses: list[str],
    mode: str = "and",
) -> str:
    """Combine statuses using Prolog AND/OR logic."""

    if mode not in VALID_COMBINATIONS:
        raise ValueError(
            f"Unsupported combination mode: {mode}"
        )

    if not isinstance(statuses, list):
        raise ValueError(
            "Statuses must be a list"
        )

    if any(
        status not in VALID_STATUSES
        for status in statuses
    ):
        raise ValueError(
            "Invalid eligibility status"
        )

    terms = ",".join(statuses)

    goal = (
        "scholarship_rules:combine_results("
        f"{mode},[{terms}],Status),"
        "write(Status)"
    )

    return run_prolog(goal)
