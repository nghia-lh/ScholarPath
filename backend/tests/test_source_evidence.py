
from copy import deepcopy

from backend.app.source_evidence import (
    audit_target_evidence,
)


SOURCES = [
    {
        "id": "synthetic_source",
        "url": "https://example.org/policy",
    }
]


TARGET = {
    "id": "synthetic_scholarship",
    "verification": {
        "requirements_complete": True,
        "eligibility_automation_ready": True,
    },
    "eligibility_rules": [
        {
            "field": "gpa",
            "operator": "minimum",
            "expected": 3.0,
            "scale": "4.0",
            "verified": True,
            "evidence_reviewed": True,
            "evidence_excerpt": (
                "Synthetic GPA rule for testing only."
            ),
            "source_ids": ["synthetic_source"],
        }
    ],
}


def test_reviewed_target_passes_audit():
    result = audit_target_evidence(TARGET, SOURCES)

    assert result["evidence_status"] == "ready"
    assert result["reviewed_atomic_rules"] == 1
    assert result["availability_checked"] is False


def test_missing_evidence_requires_review():
    target = deepcopy(TARGET)

    target["eligibility_rules"][0][
        "evidence_reviewed"
    ] = False

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "needs_review"


def test_missing_source_requires_review():
    target = deepcopy(TARGET)

    target["eligibility_rules"][0]["source_ids"] = [
        "missing_source"
    ]

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "needs_review"


def test_incomplete_target_is_not_ready():
    target = deepcopy(TARGET)

    target["verification"]["requirements_complete"] = False

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "incomplete"


def test_historical_deadline_does_not_change_audit():
    target = deepcopy(TARGET)
    target["deadline"] = "2021-12-31"

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "ready"
    assert result["availability_checked"] is False


def test_empty_rules_cannot_be_ready():
    target = deepcopy(TARGET)
    target["eligibility_rules"] = []

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "incomplete"


def test_duplicate_sources_are_not_trusted():
    result = audit_target_evidence(
        TARGET,
        SOURCES + deepcopy(SOURCES),
    )

    assert result["evidence_status"] == "needs_review"


def test_nested_rules_are_checked():
    target = deepcopy(TARGET)

    rule = target["eligibility_rules"][0]

    target["eligibility_rules"] = [
        {
            "operator": "any",
            "rules": [
                rule,
                deepcopy(rule),
            ],
        }
    ]

    result = audit_target_evidence(target, SOURCES)

    assert result["evidence_status"] == "ready"
    assert result["total_atomic_rules"] == 2


def test_malformed_https_source_url_requires_review():
    for bad_url in (
        "https://",
        "https://user:password@example.org/requirements",
        "https://example.org/has a space",
        "http://example.org/requirements",
    ):
        sources = deepcopy(SOURCES)
        sources[0]["url"] = bad_url

        result = audit_target_evidence(
            deepcopy(TARGET),
            sources,
        )

        assert result["evidence_status"] == "needs_review"

        assert any(
            "invalid source URL" in issue
            for issue in result["issues"]
        )


def test_non_string_rule_source_id_is_review_not_exception():
    for invalid_id in (
        None,
        123,
        {"id": "synthetic_source"},
        ["synthetic_source"],
    ):
        target = deepcopy(TARGET)

        target["eligibility_rules"][0]["source_ids"] = [
            invalid_id
        ]

        result = audit_target_evidence(
            target,
            deepcopy(SOURCES),
        )

        assert result["evidence_status"] == "needs_review"

        assert any(
            "invalid source ID" in issue
            for issue in result["issues"]
        )


def test_non_string_operator_is_review_not_exception():
    target = deepcopy(TARGET)

    target["eligibility_rules"][0]["operator"] = [
        "minimum"
    ]

    result = audit_target_evidence(
        target,
        deepcopy(SOURCES),
    )

    assert result["evidence_status"] == "needs_review"

    assert any(
        "unsupported operator" in issue
        for issue in result["issues"]
    )


def test_duplicate_source_reference_in_rule_requires_review():
    target = deepcopy(TARGET)

    target["eligibility_rules"][0]["source_ids"] = [
        "synthetic_source",
        "synthetic_source",
    ]

    result = audit_target_evidence(
        target,
        deepcopy(SOURCES),
    )

    assert result["evidence_status"] == "needs_review"

    assert any(
        "duplicate rule source ID" in issue
        for issue in result["issues"]
    )

def test_new_rule_groups_require_reviewed_child_evidence():
    from copy import deepcopy
    from backend.app.source_evidence import (
        audit_target_evidence,
    )

    source = {
        "id": "test",
        "url": "https://example.org/test",
    }

    leaf_rule = {
        "operator": "equals",
        "field": "nationality",
        "expected": "Vietnam",
        "verified": True,
        "evidence_reviewed": True,
        "evidence_excerpt": (
            "Synthetic test evidence."
        ),
        "source_ids": ["test"],
    }

    target = {
        "id": "test",
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": [{
            "operator": "not",
            "rule": deepcopy(leaf_rule),
        }],
    }

    assert audit_target_evidence(
        target, [source]
    )["evidence_status"] == "ready"

    target["eligibility_rules"] = [{
        "operator": "at_least",
        "count": 1,
        "rules": [deepcopy(leaf_rule)],
    }]

    assert audit_target_evidence(
        target, [source]
    )["evidence_status"] == "ready"

    target["eligibility_rules"][0]["rules"][0][
        "evidence_reviewed"
    ] = False

    assert audit_target_evidence(
        target, [source]
    )["evidence_status"] == "needs_review"
