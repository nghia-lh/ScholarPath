"""Regressions for source-review workbook, not scholarship eligibility."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build_requirement_workbook_1c4d.py"
spec = importlib.util.spec_from_file_location("review_workbook", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def record(sid, source="s1"):
    return {"id": sid, "name": sid, "source_ids": [source], "eligible_degree_levels": ["master"]}


def test_all_records_retained_even_if_expired():
    scholarships = [record("a"), {**record("b"), "application_status": "expired"}]
    workbook = module.build_workbook(scholarships, [{"id": "s1", "url": "https://example.org"}])
    assert workbook["catalog_count"] == 2
    assert [x["scholarship_id"] for x in workbook["scholarships"]] == ["a", "b"]
    assert all(not x["prolog_activation_allowed"] for x in workbook["scholarships"])


def test_source_ids_and_missing_refs_are_reported():
    workbook = module.build_workbook([record("a", "not_registered")], [])
    assert workbook["scholarships"][0]["broken_source_ids"] == ["not_registered"]


def test_no_automatic_verified_rules_from_partial_findings():
    workbook = module.build_workbook([record("griffith_international_academic_merit")], [{"id": "s1"}])
    entry = workbook["scholarships"][0]
    assert entry["research_notes_partial_not_rules"]
    assert entry["all_mandatory_requirements_enumerated"] is False
    assert entry["prolog_activation_allowed"] is False
    assert workbook["verified_eligibility_rule_count_added"] == 0


def test_requires_unique_scholarship_ids():
    with pytest.raises(ValueError, match="unique"):
        module.build_workbook([record("a"), record("a")], [{"id": "s1"}])


def test_every_family_unreviewed_by_default():
    workbook = module.build_workbook([record("a")], [{"id": "s1"}])
    values = set(workbook["scholarships"][0]["criterion_family_checklist"].values())
    assert values == {"not_fully_reviewed"}
