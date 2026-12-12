"""1C.4d.28: EVERY scholarship is checked against EVERY criterion family."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from backend.app.scholarship_criteria_service import (
    FAMILIES, CriterionCoverageError, build_criteria_matrix,
)
from backend.app.all_scholarships_service import inspect_catalog_criteria

ROOT = Path(__file__).resolve().parents[2]


def load():
    def read(name):
        return json.loads((ROOT / name).read_text(encoding="utf-8"))
    return (read("data/verified/scholarships.json"),
            read("data/verified/sources.json"),
            read("reports/requirement_reviews.json"),
            tuple(read(f"data/review/official_requirement_evidence_1c4d{i}.json") for i in (26, 27)))


def test_all_54_scholarships_every_family_including_expired():
    catalog, sources, reviews, batches = load()
    result = build_criteria_matrix(catalog, sources, reviews, batches)
    assert len(catalog) == 54
    assert result["catalog_count"] == 54
    assert [r["scholarship_id"] for r in result["scholarships"]] == [a["id"] for a in catalog]
    assert all(set(row["criteria"]) == set(FAMILIES) for row in result["scholarships"])
    assert all(not row["eligibility_automation_activated"] for row in result["scholarships"])
    assert result["eligibility_decisions_made"] == 0


def test_no_silent_skip_and_no_false_not_required():
    result = build_criteria_matrix(*load())
    states = {cell["status"] for row in result["scholarships"] for cell in row["criteria"].values()}
    assert states <= {"unknown_not_verified", "observed_needs_rule_review", "structured_claim_unreleased"}
    assert "unknown_not_verified" in states
    verified_cycles = {row["scholarship_id"] for row in result["scholarships"] if row["cycle_verified"]}
    released_six = {'monash_international_merit_undergraduate',
                    'griffith_vice_chancellor_international',
                    'unsw_international_student_award',
                    'griffith_international_academic_merit',
                    'unsw_international_scientia_coursework',
                    'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    # A reviewed application cycle is NOT the same as an eligibility release.
    # GUPRS / GUIPRS and Oxford Clarendon 2027/28 cycle evidence is reviewed
    # independently of release. Oxford still has course-route and automation gates.
    assert verified_cycles == released_six | {'oxford_clarendon_scholarship'}
    guprs = next(row for row in result['scholarships']
                 if row['scholarship_id'] == 'griffith_guprs')
    assert guprs['cycle_verified'] is True
    assert guprs['eligibility_automation_activated'] is False
    assert all(not row["eligibility_automation_activated"] for row in result["scholarships"])


def test_previously_reviewed_gpa_and_experience_not_duplicated():
    result = build_criteria_matrix(*load())
    rows = {row["scholarship_id"]: row for row in result["scholarships"]}
    griffith = rows["griffith_international_academic_merit"]["criteria"]["academic_grade"]
    daad = rows["daad_epos"]["criteria"]["experience"]
    assert griffith["structured_claim_ids"] == ["griffith_merit_gpa_7_point"]
    assert daad["structured_claim_ids"] == ["daad_epos_post_bachelor_relevant_work_2y"]
    assert griffith["status"] == daad["status"] == "structured_claim_unreleased"


def test_competitive_gre_is_not_promoted_to_hard_rule():
    result = build_criteria_matrix(*load())
    nus = next(x for x in result["scholarships"] if x["scholarship_id"] == "nus_research_scholarship")
    gre = nus["criteria"]["other_mandatory"]
    assert any(x["key"] == "gre" and x["classification"] == "competitive" for x in gre["observations"])
    assert gre["structured_claim_ids"] == []
    assert gre["status"] == "observed_needs_rule_review"


def test_unclassified_review_prose_is_preserved_not_invented():
    result = build_criteria_matrix(*load())
    assert sum(len(row["unclassified_observations"]) for row in result["scholarships"]) >= 96
    assert all(item["location"].startswith(("review:", "batch:")) for row in result["scholarships"]
               for item in row["unclassified_observations"])


def test_deterministic_no_mutation():
    values = load()
    before = copy.deepcopy(values)
    assert build_criteria_matrix(*values) == build_criteria_matrix(*values)
    assert values == before


def test_duplicate_catalog_id_fails_closed():
    a, s, r, b = load()
    a.append(copy.deepcopy(a[0]))
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)


def test_missing_or_unowned_source_fails_closed():
    a, s, r, b = load()
    r["daad_epos"]["requirements"][0]["source_ids"] = ["src_fake"]
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)


def test_orphan_review_and_observation_fail_closed():
    a, s, r, b = load()
    r["no_such_scholarship"] = {}
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)
    a, s, r, b = load()
    b[1]["records"][0]["scholarship_id"] = "no_such_scholarship"
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)


def test_no_eligibility_release_via_batch_metadata():
    a, s, r, b = load()
    b[1]["records"][0]["eligibility_automation_ready"] = True
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)


def test_existing_service_exposes_same_matrix_without_frontend_change(monkeypatch):
    from backend.app import all_scholarships_service as service
    a, s, r, b = load()
    monkeypatch.setattr(service.verified_catalog, "get_verified_scholarships", lambda: a)
    monkeypatch.setattr(service.verified_catalog, "get_verified_sources", lambda: s)
    result = inspect_catalog_criteria(r, b)
    assert result["catalog_count"] == len(a)
    from backend.app.scholarship_gpa_reference import _load_rules
    assert result == build_criteria_matrix(a, s, r, b, gpa_reference_rules=_load_rules())


def test_repeated_observation_same_cycle_fails_closed():
    a, s, r, b = load()
    b[1]["records"][0]["observations"].append(
        copy.deepcopy(b[1]["records"][0]["observations"][0])
    )
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a, s, r, b)


def test_incomplete_historical_cycle_remains_visible():
    a, s, r, b = load()
    a[0]["application_status"] = "closed"
    result = build_criteria_matrix(a, s, r, b)
    assert result["scholarships"][0]["scholarship_id"] == a[0]["id"]
    assert result["scholarships"][0]["criteria"]["academic_grade"]["status"] == "observed_needs_rule_review" or result["scholarships"][0]["criteria"]["academic_grade"]["status"] == "unknown_not_verified"
