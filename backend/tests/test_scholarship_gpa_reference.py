"""GPA registry tests: every catalog scholarship is covered, unsupported rules fail closed."""
from __future__ import annotations

import copy

import pytest

from backend.app import scholarship_gpa_reference as mod


def request(sid="griffith_international_academic_merit", **kwargs):
    return mod.GpaReferenceRequest(scholarship_id=sid, original_gpa=3.2,
                                    original_scale=4, qualification_type="tertiary", **kwargs)


def test_all_scholarships_listed_without_fabricating_rules():
    items = mod._catalog()
    response = mod.list_scholarship_references()
    assert response["catalog_count"] == len(items)
    assert set(x["id"] for x in response["scholarships"]) == set(items)
    for item in response["scholarships"]:
        assert item["reference_status"] in {"reviewed_reference_available", "not_yet_verified"}


def test_every_scholarship_has_explicit_result_and_no_eligibility():
    for sid in mod._catalog():
        response = mod.lookup_reference(request(sid, minimum_passing_grade=2))
        assert response["scholarship_id"] == sid
        assert response["eligibility_status"] is None
        assert response["converted_gpa"] is None
        assert response["status"] in {"official_threshold_available", "no_verified_reference"}


def test_griffith_4_point_published_threshold():
    response = mod.lookup_reference(request(minimum_passing_grade=2))
    assert response["status"] == "official_threshold_available"
    assert response["original_scale_threshold"] == 2.4
    assert response["target_minimum_gpa"] == 4.5
    assert response["target_gpa_scale"] == 7
    assert response["converted_gpa"] is None


def test_griffith_10_point_published_threshold():
    response = mod.lookup_reference(mod.GpaReferenceRequest(
        scholarship_id="griffith_international_academic_merit",
        original_gpa=8, original_scale=10, minimum_passing_grade=4, qualification_type="tertiary"))
    assert response["original_scale_threshold"] == 5


def test_unverified_scholarship_never_borrows_griffith_rule():
    response = mod.lookup_reference(request("griffith_guprs", minimum_passing_grade=2))
    assert response["status"] == "no_verified_reference"
    assert "original_scale_threshold" not in response


def test_no_interpolation_or_assumed_pass_mark():
    response = mod.lookup_reference(request())
    assert response["status"] == "pass_mark_required"
    response2 = mod.lookup_reference(request(minimum_passing_grade=3))
    assert response2["status"] == "no_matching_official_table_row"


def test_rejects_unknown_id_and_bad_gpa():
    with pytest.raises(ValueError):
        mod.lookup_reference(request("not_a_scholarship"))
    with pytest.raises(ValueError):
        mod.lookup_reference(mod.GpaReferenceRequest(
            scholarship_id="griffith_guprs", original_gpa=5, original_scale=4))


def test_unreviewed_formula_fails_closed(monkeypatch):
    draft = {"rule_id":"draft", "scholarship_id":"griffith_guprs",
             "verification_status":"draft", "method":"official_formula"}
    original = mod._load_rules()
    monkeypatch.setattr(mod, "_load_rules", lambda: original + [draft])
    result = mod.lookup_reference(request("griffith_guprs"))
    assert result["status"] == "no_verified_reference"


def test_official_formula_not_implicitly_executed(monkeypatch):
    formula = {"rule_id":"reviewed_unimplemented", "scholarship_id":"griffith_guprs",
               "verification_status":"official_rule_reviewed", "method":"official_formula",
               "academic_cycle":"2026-2027", "qualification_type":"tertiary",
               "source_url":"https://example.edu/document"}
    original = mod._load_rules()
    monkeypatch.setattr(mod, "_load_rules", lambda: original + [formula])
    result = mod.lookup_reference(request("griffith_guprs"))
    assert result["status"] == "formula_not_implemented"
    assert result["converted_gpa"] is None


def test_orphan_rule_rejected(monkeypatch):
    faulty = copy.deepcopy(mod._load_rules()[0]); faulty["rule_id"] = "orphan"
    faulty["scholarship_id"] = "nonexistent_award"
    monkeypatch.setattr(mod, "_load_rules", lambda: [faulty])
    with pytest.raises(ValueError, match="unknown scholarship"):
        mod.list_scholarship_references()


def test_cycle_mismatch_fails_closed():
    result = mod.lookup_reference(request(minimum_passing_grade=2, academic_cycle="2024-2025"))
    assert result["status"] == "no_verified_reference"
