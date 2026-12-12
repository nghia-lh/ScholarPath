
"""Tests for historical scholarship scope selection."""

import importlib.util
from pathlib import Path

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "plan_historical_scholarships.py"
)

spec = importlib.util.spec_from_file_location(
    "scope_planner",
    SCRIPT,
)

module = importlib.util.module_from_spec(spec)

spec.loader.exec_module(module)


@pytest.mark.parametrize(
    "status",
    [
        "closed",
        "expired",
        "upcoming",
        "open",
        None,
    ],
)
def test_status_never_blocks_scope(status):
    record = {
        "id": "historical_award",
        "name": "Award",
        "verification": {},
    }

    if status is not None:
        record["application_status"] = status

    result = module.classify(record, None)

    assert result["historical_cycles_allowed"] is True
    assert result["eligibility_conclusion"] is None
    assert (
        result["research_priority"]
        == "needs_requirement_review"
    )


def test_three_new_criteria_may_be_implemented():
    record = {"id": "award"}

    review = {
        "mandatory_requirements_reviewed": True,
        "reviewed_application_cycle": "2023/24",
        "unhandled_criterion_families": [
            "age",
            "hsk",
            "prior_study",
        ],
    }

    result = module.classify(record, review)

    assert result["unhandled_family_count"] == 3
    assert (
        result["research_priority"]
        == "candidate_for_implementation"
    )
    assert (
        result["reviewed_application_cycle"]
        == "2023/24"
    )


def test_four_new_criteria_go_to_manual_review():
    record = {
        "id": "award",
        "application_status": "closed",
    }

    review = {
        "mandatory_requirements_reviewed": True,
        "unhandled_criterion_families": [
            "a",
            "b",
            "c",
            "d",
        ],
    }

    result = module.classify(record, review)

    assert (
        result["research_priority"]
        == "limitations_manual_review"
    )


def test_missing_review_cannot_be_assumed_zero():
    result = module.classify(
        {"id": "award"},
        {
            "unhandled_criterion_families": [],
        },
    )

    assert result["unhandled_family_count"] is None
    assert (
        result["research_priority"]
        == "needs_requirement_review"
    )
