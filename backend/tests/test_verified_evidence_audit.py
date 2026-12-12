
import json
from copy import deepcopy

from scripts.audit_verified_evidence import (
    audit_catalog,
    audit_data_directory,
)


def sample_source():
    return {
        "id": "synthetic_source",
        "url": "https://example.org/requirements",
    }


def sample_rule():
    return {
        "field": "gpa",
        "operator": "minimum",
        "expected": 3.0,
        "scale": "4.0",
        "verified": True,
        "evidence_reviewed": True,
        "evidence_excerpt": (
            "Synthetic eligibility policy for testing."
        ),
        "source_ids": ["synthetic_source"],
    }


def sample_target(target_id):
    return {
        "id": target_id,
        "name": "Synthetic Scholarship",
        "deadline": "2021-12-31",
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": [
            sample_rule()
        ],
    }


def test_audit_keeps_historical_scholarships():
    old = sample_target("old_scholarship")
    recent = sample_target("recent_scholarship")
    recent["deadline"] = "2028-12-31"

    report = audit_catalog(
        programs=[],
        scholarships=[old, recent],
        sources=[sample_source()],
    )

    assert report["summary"]["total_targets"] == 2
    assert report["summary"]["ready"] == 2
    assert report["availability_checked"] is False


def test_audit_preserves_input_data():
    targets = [sample_target("synthetic")]
    original = deepcopy(targets)

    audit_catalog(
        programs=[],
        scholarships=targets,
        sources=[sample_source()],
    )

    assert targets == original


def test_audit_reports_missing_evidence():
    target = sample_target("incomplete_evidence")
    target["eligibility_rules"][0][
        "evidence_reviewed"
    ] = False

    report = audit_catalog(
        programs=[],
        scholarships=[target],
        sources=[sample_source()],
    )

    assert report["summary"]["needs_review"] == 1
    assert report["summary"]["ready"] == 0


def test_audit_reads_json_catalog(tmp_path):
    data = {
        "programs.json": [],
        "scholarships.json": [
            sample_target("synthetic")
        ],
        "sources.json": [
            sample_source()
        ],
    }

    for filename, content in data.items():
        (tmp_path / filename).write_text(
            json.dumps(content),
            encoding="utf-8",
        )

    report = audit_data_directory(tmp_path)

    assert report["summary"]["programs"] == 0
    assert report["summary"]["scholarships"] == 1
    assert report["summary"]["sources"] == 1
    assert report["summary"]["ready"] == 1
