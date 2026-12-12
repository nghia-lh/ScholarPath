"""1C.4d.20 regression coverage for the entire real scholarship catalog."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "audit_all_scholarship_requirements_1c4d20.py"
SPEC = importlib.util.spec_from_file_location("audit_all_1c4d20", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MOD)


def fixture_data():
    return (
        json.loads((ROOT / "data/verified/scholarships.json").read_text(encoding="utf-8")),
        json.loads((ROOT / "data/verified/sources.json").read_text(encoding="utf-8")),
        json.loads((ROOT / "reports/requirement_reviews.json").read_text(encoding="utf-8")),
        json.loads((ROOT / "data/verified/gpa_reference_rules.json").read_text(encoding="utf-8")),
    )


def test_every_real_scholarship_appears_exactly_once_with_all_criteria():
    scholarships, sources, reviews, gpa = fixture_data()
    result = MOD.build_matrix(scholarships, sources, reviews, gpa)
    assert result["scholarship_count"] == len(scholarships) == 54
    assert len({r["scholarship_id"] for r in result["rows"]}) == 54
    assert {r["scholarship_id"] for r in result["rows"]} == {s["id"] for s in scholarships}
    assert all(set(r["criterion_checklist"]) == set(MOD.CHECKLIST) for r in result["rows"])
    assert all(r["eligibility_decision"] == "not_evaluated_by_audit" for r in result["rows"])
    assert not result["knowledge_base_modified"] and not result["prolog_eligibility_executed"]


def test_input_unchanged_and_output_deterministic():
    payload = fixture_data()
    before = copy.deepcopy(payload)
    first = MOD.build_matrix(*payload)
    assert payload == before
    assert first == MOD.build_matrix(*payload)


def test_all_review_claims_and_unmapped_findings_accounted_for():
    scholarship, sources, reviews, gpa = fixture_data()
    result = MOD.build_matrix(scholarship, sources, reviews, gpa)
    assert result["review_count"] == len(reviews) == 54
    assert result["total_reviewed_claims"] == sum(
        len(list(MOD._walk_atomic_claims(c, "test", [])))
        for r in reviews.values() for c in r.get("requirements", [])
    )
    assert result["total_unmapped_findings"] == sum(
        sum(f.get("mapping_status") not in ("mapped_to_reviewed_rule", "fully_mapped")
            for f in r.get("research_findings", [])) for r in reviews.values())
    assert result["candidate_release_review_count"] == 3
    assert result["catalog_automation_ready_count"] == 10


def test_unobserved_family_is_not_misrepresented_as_not_required():
    result = MOD.build_matrix(*fixture_data())
    assert any(c["assessment"] == "not_assessed" for r in result["rows"]
               for c in r["criterion_checklist"].values())
    assert all(c["assessment"] != "not_required" for r in result["rows"]
               for c in r["criterion_checklist"].values())


def test_missing_source_id_is_flagged_and_not_released():
    scholarship, sources, reviews, gpa = copy.deepcopy(fixture_data())
    item = next(x for x in scholarship if x["id"] == "griffith_international_academic_merit")
    item["source_ids"] = ["missing_source"]
    row = next(r for r in MOD.build_matrix(scholarship, sources, reviews, gpa)["rows"]
               if r["scholarship_id"] == item["id"])
    assert row["audit_problems"]
    assert not row["candidate_for_additional_release_review"]


def test_unmapped_prose_never_becomes_a_rule():
    scholarship, sources, reviews, gpa = fixture_data()
    before = len(reviews["griffith_international_academic_merit"]["requirements"])
    row = next(r for r in MOD.build_matrix(scholarship, sources, reviews, gpa)["rows"]
               if r["scholarship_id"] == "griffith_international_academic_merit")
    assert row["reviewed_claim_count"] == before
    assert row["unmapped_finding_count"] > 0
    assert not row["candidate_for_additional_release_review"]


def test_duplicate_scholarship_and_orphan_review_fail_closed():
    scholarship, sources, reviews, gpa = fixture_data()
    with pytest.raises(ValueError, match="duplicate"):
        MOD.build_matrix(scholarship + [scholarship[0]], sources, reviews, gpa)
    with pytest.raises(ValueError, match="orphan review"):
        MOD.build_matrix(scholarship, sources, {**reviews, "phantom": {}}, gpa)


def test_orphan_gpa_rule_and_duplicate_source_fail_closed():
    scholarship, sources, reviews, gpa = fixture_data()
    with pytest.raises(ValueError, match="orphan GPA"):
        MOD.build_matrix(scholarship, sources, reviews, gpa + [{"scholarship_id": "phantom"}])
    with pytest.raises(ValueError, match="duplicate"):
        MOD.build_matrix(scholarship, sources + [sources[0]], reviews, gpa)


def test_synthetic_uncategorized_finding_stays_uncategorized():
    scholarship = [{"id": "fixture", "source_ids": ["src"]}]
    sources = [{"id": "src"}]
    reviews = {"fixture": {"research_findings": [{"kind": "mandatory", "statement": "GRE and GPA", "source_ids": ["src"]}], "requirements": []}}
    row = MOD.build_matrix(scholarship, sources, reviews, [])["rows"][0]
    assert row["unmapped_findings"][0]["family"] is None
    assert all(x["assessment"] == "not_assessed" for x in row["criterion_checklist"].values())


def test_existing_nested_group_rules_are_counted_without_false_source_errors():
    result = MOD.build_matrix(*fixture_data())
    indexed = {r["scholarship_id"]: r for r in result["rows"]}
    assert indexed["gks_graduate"]["reviewed_claim_count"] >= 6
    assert indexed["gks_graduate"]["criterion_checklist"]["academic_grade"]["reviewed_rule_claims"] >= 6
    assert indexed["bristol_think_big_scholarship"]["reviewed_claim_count"] >= 2
    assert indexed["maastricht_nl_high_potential_scholarship"]["reviewed_claim_count"] >= 4
    assert indexed["deakin_international_20_merit"]["reviewed_claim_count"] >= 2
    assert indexed["nus_asean_research_scholarship"]["reviewed_claim_count"] >= 2
    for sid in ("gks_graduate", "bristol_think_big_scholarship",
                "maastricht_nl_high_potential_scholarship", "deakin_international_20_merit",
                "nus_asean_research_scholarship"):
        assert not indexed[sid]["audit_problems"]


def test_criterion_coverage_scans_all_54_without_claiming_completion():
    result = MOD.build_matrix(*fixture_data())
    assert set(result["criterion_family_coverage"]) == set(MOD.CHECKLIST)
    for family, coverage in result["criterion_family_coverage"].items():
        assert coverage["total_scanned"] == 54
        assert coverage["verified_complete"] == 0
        assert coverage["unresolved_or_not_fully_reviewed"] == 54
        expected = sum(row["criterion_checklist"][family]["reviewed_rule_claims"] > 0
                       for row in result["rows"])
        assert coverage["with_staged_atomic_claims"] == expected


def test_duplicate_leaf_id_inside_nested_branches_is_detected():
    scholarships, sources, reviews, gpa = copy.deepcopy(fixture_data())
    r = reviews["gks_graduate"]["requirements"][0]["rules"]
    r[1]["id"] = r[0]["id"]
    row = next(x for x in MOD.build_matrix(scholarships, sources, reviews, gpa)["rows"]
               if x["scholarship_id"] == "gks_graduate")
    assert any("duplicate_id" in p for p in row["audit_problems"])
    assert not row["candidate_for_additional_release_review"]


def test_malformed_nested_group_is_blocked_not_silently_ignored():
    scholarships, sources, reviews, gpa = copy.deepcopy(fixture_data())
    reviews["gks_graduate"]["requirements"] = [{"operator": "any", "rules": []}]
    row = next(x for x in MOD.build_matrix(scholarships, sources, reviews, gpa)["rows"]
               if x["scholarship_id"] == "gks_graduate")
    assert any("invalid_group_children" in p for p in row["audit_problems"])
    assert not row["candidate_for_additional_release_review"]
