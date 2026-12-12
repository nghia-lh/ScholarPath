"""NUS full-time entry requirement: scoped, source-backed, Prolog-only.

This checks the entire 54-scholarship catalog for accidental rule propagation,
not completeness of every provider's external policy.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_all, normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
NUS = {
    "nus_international_undergraduate",
    "nus_asean_undergraduate",
    "nus_science_technology_undergraduate",
}


def fixtures():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    return (load("data/verified/scholarships.json"),
            load("data/verified/sources.json"),
            load("reports/requirement_reviews.json"))


def test_all_54_scoped_and_no_policy_leak():
    awards, sources, reviews = fixtures()
    assert len(awards) == len(reviews) == 54
    assert {x["id"] for x in awards} == set(reviews)
    staged = normalize_all(awards, sources, reviews)
    assert staged["catalog_count"] == 54
    for award in awards:
        sid = award["id"]
        matches = [x for x in reviews[sid]["requirements"]
                   if x.get("field") == "is_full_time_study"]
        expected_source = {
            **{name: "src_" + name for name in NUS},
            "griffith_international_academic_merit": "src_griffith_international_academic_merit",
            "griffith_vice_chancellor_international": "src_griffith_vice_chancellor_international",
            "bristol_think_big_scholarship": "src_bristol_think_big_2027_terms",
            "unsw_international_student_award": "src_unsw_international_student_award",
            "unsw_international_scientia_coursework": "src_unsw_international_scientia_coursework",
            "monash_international_merit_undergraduate": "src_monash_international_merit_undergraduate",
        }
        assert len(matches) == (1 if sid in expected_source else 0), sid
        for rule in matches:
            assert rule["operator"] == "equals" and rule["expected"] is True
            assert rule["family"] == "degree_and_study_mode"
            assert rule["source_ids"] == [expected_source[sid]]
            assert rule["evidence_reviewed"] is True
            assert "full-time" in rule["evidence_excerpt"]
        assert award.get("verification", {}).get("eligibility_automation_ready") is (award["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert all(row["eligibility_automation_activated"] is False
               for row in staged["scholarships"])


def test_boolean_input_fails_closed_and_no_degree_inference():
    rule = {"field": "is_full_time_study", "operator": "equals",
            "expected": True, "verified": True, "source_ids": ["official"]}
    validate_rule(rule)
    for profile in ({}, {"degree_level": "bachelor"},
                    {"is_full_time_study": "true"},
                    {"is_full_time_study": 1}):
        assert get_actual_value(profile, rule) is None
    assert get_actual_value({"is_full_time_study": True}, rule) is True
    assert get_actual_value({"is_full_time_study": False}, rule) is False
    for bad in ({"operator": "minimum", "expected": 1},
                {"operator": "equals", "expected": "true"}):
        with pytest.raises(ValueError, match="boolean equals"):
            validate_rule({**rule, **bad})


def test_staging_keeps_all_three_nus_incomplete():
    awards, sources, reviews = fixtures()
    lookup = {x["id"]: x for x in awards}
    for sid in sorted(NUS):
        result = normalize_review(lookup[sid], reviews[sid], sources)
        assert result["status"] == "incomplete_review"
        assert result["eligibility_automation_activated"] is False
        assert any(x["id"] == sid + "_full_time_20261209" for x in result["source_trace"])
    report = inventory()
    assert report["scholarships"] == 54
    assert report["human_release_candidates"] == 10
    assert report["criteria_compatibility_summary"]["staged_backend_contract_blocked"] == 0


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog is required")
@pytest.mark.parametrize("mode,expected", [
    (True, "satisfied"),
    (False, "violated"),
    (None, "unknown"),
    ("true", "unknown"),
])
@pytest.mark.parametrize("sid", sorted(NUS))
def test_actual_prolog_full_time_for_each_nus_award(sid, mode, expected):
    awards, sources, reviews = fixtures()
    profile = {"nationality": "Vietnam", "degree_level": "bachelor",
               "is_transfer_applicant": False,
               "is_nus_melbourne_dvm_concurrent_route": False,
               "is_applying_to_nus_undergraduate_admission": True}
    if sid == "nus_science_technology_undergraduate":
        profile.update({"nus_undergraduate_school": "Computing",
                        "is_nus_scitech_asian_citizen": True,
                        "is_nus_scitech_excluded_programme": False})
    if mode is not None:
        profile["is_full_time_study"] = mode
    # Science & Technology has not yet encoded all nationality/programme
    # restrictions; testing the staged tree is not final eligibility.
    result = preview_staged_requirements(awards, sources, reviews, sid, profile)
    assert result["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert result["staged_requirements_result"]["status"] == expected
    assert result["overall_scholarship_eligibility"] == "unknown"
