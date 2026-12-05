
"""ScholarPath verified profile evaluator regression tests.

SWI-Prolog is the authoritative eligibility engine.

These tests verify:
- Verified target execution through real SWI-Prolog
- Incomplete/unverified targets
- GPA scale safety
- Profile field aliases
- Professional experience mapping
- Certificate and numeric score normalization
- Rule structure validation

Synthetic sources are isolated from the real Knowledge Base.
Evidence completeness is tested in separate service/gate tests.
"""

from __future__ import annotations

import shutil

import pytest

from backend.app import profile_evaluator as evaluator


SOURCE_ID = "synthetic_test_source"


@pytest.fixture
def synthetic_source_registry(monkeypatch):
    sources = [
        {
            "id": SOURCE_ID,
            "url": "https://example.org/test-only",
        }
    ]

    monkeypatch.setattr(
        evaluator,
        "get_verified_sources",
        lambda: sources,
    )

    return sources


def require_prolog():
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog is required")


def atomic_rule(
    field,
    operator,
    expected,
    **extra,
):
    return {
        "field": field,
        "operator": operator,
        "expected": expected,
        "verified": True,
        "source_ids": [SOURCE_ID],
        **extra,
    }


def verified_target(rules):
    return {
        "id": "synthetic_program",
        "program_name": "Synthetic Test Program",
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": rules,
    }


# ============================================================
# 1. READINESS AND UNKNOWN HANDLING
# ============================================================

def test_unverified_program_returns_unknown():
    target = {
        "id": "demo_program",
        "program_name": "Demo MSc",
        "verification": {
            "eligibility_automation_ready": False,
        },
    }

    result = evaluator.evaluate_target(
        target,
        {"gpa": 3.5},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []


def test_ready_target_without_rules_returns_unknown():
    result = evaluator.evaluate_target(
        verified_target([]),
        {"nationality": "Vietnam"},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["conditions"] == []


def test_missing_rule_evidence_returns_unknown():
    rule = atomic_rule(
        "ielts",
        "minimum",
        7.0,
    )

    rule["verified"] = False
    rule["source_ids"] = []

    result = evaluator.evaluate_target(
        verified_target([rule]),
        {"ielts": 8.0},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False
    assert result["reasoning_engine"] == "not_evaluated"
    assert result["conditions"] == []


def test_unsupported_rule_field_returns_unknown():
    rule = atomic_rule(
        "unrecognized_field",
        "equals",
        "example",
    )

    result = evaluator.evaluate_target(
        verified_target([rule]),
        {"unrecognized_field": "example"},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["evaluation_performed"] is False


def test_unknown_program_id():
    with pytest.raises(ValueError):
        evaluator.evaluate_profile(
            profile={},
            program_id="does_not_exist",
        )


# ============================================================
# 2. REAL PROLOG EXECUTION
# ============================================================

def test_verified_requirements_call_prolog(
    synthetic_source_registry,
):
    require_prolog()

    target = verified_target([
        atomic_rule(
            "ielts",
            "minimum",
            7.0,
        )
    ])

    result = evaluator.evaluate_target(
        target,
        {"ielts": 7.5},
        "admission",
    )

    assert result["target_id"] == "synthetic_program"
    assert result["target_type"] == "admission"
    assert result["status"] == "satisfied"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True

    assert len(result["conditions"]) == 1

    condition = result["conditions"][0]

    assert condition["field"] == "ielts"
    assert condition["operator"] == "minimum"
    assert condition["expected"] == 7.0
    assert condition["actual"] == 7.5
    assert condition["status"] == "satisfied"
    assert condition["source_ids"] == [SOURCE_ID]


def test_verified_requirement_can_be_violated(
    synthetic_source_registry,
):
    require_prolog()

    result = evaluator.evaluate_target(
        verified_target([
            atomic_rule(
                "ielts",
                "minimum",
                7.0,
            )
        ]),
        {"ielts": 6.5},
        "admission",
    )

    assert result["status"] == "violated"
    assert result["reasoning_engine"] == "swi_prolog"


def test_missing_ielts_remains_unknown_in_prolog(
    synthetic_source_registry,
):
    require_prolog()

    result = evaluator.evaluate_target(
        verified_target([
            atomic_rule(
                "ielts",
                "minimum",
                7.0,
            )
        ]),
        {},
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True


def test_gpa_scale_mismatch_returns_unknown(
    synthetic_source_registry,
):
    require_prolog()

    target = verified_target([
        atomic_rule(
            "gpa",
            "minimum",
            3.0,
            scale="4.0",
        )
    ])

    result = evaluator.evaluate_target(
        target,
        {
            "gpa": 8.5,
            "gpa_scale": "10.0",
        },
        "admission",
    )

    assert result["status"] == "unknown"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True

    condition = result["conditions"][0]

    assert condition["field"] == "gpa"
    assert condition["expected"] == 3.0
    assert condition["actual"] is None
    assert condition["status"] == "unknown"
    assert condition["source_ids"] == [SOURCE_ID]


# ============================================================
# 3. GROUP RULE VALIDATION
# ============================================================

def test_new_group_rules_are_validated_without_python_decision():
    atomic = atomic_rule(
        "nationality",
        "equals",
        "Vietnam",
    )

    evaluator.validate_rule({
        "operator": "not",
        "rule": atomic,
    })

    evaluator.validate_rule({
        "operator": "at_least",
        "count": 1,
        "rules": [atomic],
    })

    with pytest.raises(ValueError):
        evaluator.validate_rule({
            "operator": "at_least",
            "count": True,
            "rules": [atomic],
        })


@pytest.mark.parametrize(
    "operator",
    [[], {"kind": "all"}, None, 42],
)
def test_invalid_operator_type_is_rejected(operator):
    with pytest.raises(ValueError):
        evaluator.validate_rule({
            "operator": operator,
        })


# ============================================================
# 4. PROFILE FIELD RESOLUTION
# ============================================================

def test_degree_and_field_frontend_aliases():
    profile = {
        "target_degree_level": "master",
        "target_field_of_study": "computer_science",
    }

    degree = evaluator.get_actual_value(
        profile,
        {"field": "degree_level"},
    )

    field = evaluator.get_actual_value(
        profile,
        {"field": "field"},
    )

    assert degree == "master"
    assert field == "computer_science"


def test_missing_profile_value_is_none():
    assert evaluator.get_actual_value(
        {},
        {"field": "nationality"},
    ) is None


@pytest.mark.parametrize(
    "value,expected",
    [
        ("7,5", 7.5),
        ("7.0", 7.0),
        (7, 7.0),
        (True, None),
        ("invalid", None),
        (float("nan"), None),
        (float("inf"), None),
    ],
)
def test_numeric_score_parsing(value, expected):
    assert evaluator.numeric_score(value) == expected


def test_certificate_uses_exact_test_identity():
    profile = {
        "language_certificates": [
            {
                "certificate": "TOEFL iBT",
                "score": 110,
            },
            {
                "certificate": "IELTS Academic",
                "score": "7.5",
            },
        ]
    }

    actual = evaluator.get_actual_value(
        profile,
        {
            "field": "language_certificates",
            "certificate": "IELTS Academic",
        },
    )

    assert actual == 7.5


def test_certificate_does_not_mix_different_tests():
    profile = {
        "language_certificates": [
            {
                "certificate": "TOEFL iBT",
                "score": 110,
            },
        ]
    }

    actual = evaluator.get_actual_value(
        profile,
        {
            "field": "language_certificates",
            "certificate": "IELTS Academic",
        },
    )

    assert actual is None


# ============================================================
# 5. PROFESSIONAL EXPERIENCE INTEGRATION
# ============================================================

def professional_profile():
    return {
        "bachelor_completion_date": "2022-06-30",
        "application_reference_date": "2024-07-01",
        "professional_experiences": [
            {
                "start_date": "2022-07-01",
                "end_date": "2024-06-30",
                "employment_type": "professional",
                "relevant_to_target": True,
            }
        ],
    }


def test_professional_experience_is_supported_field():
    evaluator.validate_rule(
        atomic_rule(
            "professional_experience_years",
            "minimum",
            2.0,
        )
    )


def test_professional_years_resolved_from_dated_records():
    profile = professional_profile()

    profile["professional_experience_years"] = 99

    actual = evaluator.get_actual_value(
        profile,
        {
            "field": "professional_experience_years",
        },
    )

    assert actual is not None
    assert 2.0 <= actual < 2.01


def test_unsubstantiated_professional_years_unknown():
    actual = evaluator.get_actual_value(
        {
            "professional_experience_years": 5,
            "research_years": 3,
        },
        {
            "field": "professional_experience_years",
        },
    )

    assert actual is None


def test_professional_experience_reaches_real_prolog(
    synthetic_source_registry,
):
    require_prolog()

    result = evaluator.evaluate_target(
        verified_target([
            atomic_rule(
                "professional_experience_years",
                "minimum",
                2.0,
            )
        ]),
        professional_profile(),
        "scholarship",
    )

    assert result["reasoning_engine"] == "swi_prolog"
    assert result["evaluation_performed"] is True
    assert result["status"] == "satisfied"
    assert result["conditions"][0]["actual"] >= 2.0


def test_missing_professional_experience_unknown_in_prolog(
    synthetic_source_registry,
):
    require_prolog()

    result = evaluator.evaluate_target(
        verified_target([
            atomic_rule(
                "professional_experience_years",
                "minimum",
                2.0,
            )
        ]),
        {
            "professional_experience_years": 8,
        },
        "scholarship",
    )

    assert result["status"] == "unknown"
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["conditions"][0]["actual"] is None
