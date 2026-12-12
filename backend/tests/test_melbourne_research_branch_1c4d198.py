"""Official Melbourne research application/enrolment OR-tree; NOT 2026 cycle release."""
from copy import deepcopy
from pathlib import Path
import json
import shutil

import pytest

from backend.app.profile_evaluator import validate_rule, get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "melbourne_graduate_research_2026_review"
SOURCE = "src_melbourne_graduate_research_2026_review"


def loaded():
    def read(path):
        return json.loads((ROOT / path).read_text())
    awards = read("data/verified/scholarships.json")
    sources = read("data/verified/sources.json")
    reviews = read("reports/requirement_reviews.json")
    return awards, sources, reviews, next(x for x in awards if x["id"] == SID), reviews[SID]


def test_review_has_exact_eligibility_alternatives_without_release():
    _, sources, _, target, review = loaded()
    normalized = normalize_review(target, review, sources)
    assert normalized["status"] == "incomplete_review"
    assert normalized["eligibility_blocking_finding_count"] == 0
    assert not normalized["evidence_metadata_issues"]
    assert len(normalized["source_trace"]) == 4
    degree, alternative = normalized["proposed_eligibility_rules"]
    assert degree["field"] == "degree_level"
    assert alternative["operator"] == "any"
    assert alternative["rules"][0]["operator"] == "all"
    assert [r["field"] for r in alternative["rules"][0]["rules"]] == [
        "has_applied_for_melbourne_research_degree",
        "meets_melbourne_research_course_entry_requirements",
    ]
    assert alternative["rules"][1]["field"] == "is_currently_enrolled_melbourne_graduate_research"
    assert {leaf["source_ids"][0] for leaf in normalized["source_trace"]} == {SOURCE}
    assert review["cycle_evidence_reviewed"] is False
    assert review["automated_eligibility_allowed"] is False
    assert target["verification"]["eligibility_automation_ready"] is False


@pytest.mark.parametrize("field", [
    "has_applied_for_melbourne_research_degree",
    "meets_melbourne_research_course_entry_requirements",
    "is_currently_enrolled_melbourne_graduate_research",
])
def test_profile_facts_require_exact_source_and_real_booleans(field):
    original = {"field": field, "operator": "equals", "expected": True,
                "source_ids": [SOURCE], "verified": True}
    validate_rule(original)
    assert get_actual_value({field: True}, original) is True
    assert get_actual_value({field: False}, original) is False
    for invalid in ("true", 1, "false", None):
        assert get_actual_value({field: invalid}, original) is None
    for bad_source in (["src_oxford_clarendon_scholarship"], [SOURCE, "src_oxford_clarendon_scholarship"]):
        modified = {**original, "source_ids": bad_source}
        with pytest.raises(ValueError):
            validate_rule(modified)


def test_source_truth_does_not_create_historical_2026_attestation():
    _, _, _, _, review = loaded()
    meta = review["policy_family_reviews"]["melbourne_research_eligibility_alternatives_1c4d198"]
    assert meta["historical_2026_cycle_reviewed"] is False
    assert meta["course_specific_new_applicant_deadline_reviewed"] is False
    assert meta["stipend_merit_selection_separate"] is True
    assert meta["fee_only_and_stipend_awards_distinct"] is True
    assert meta["no_document_upload_required"] is True
    assert len(review["unresolved_mandatory_requirements"]) >= 3


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("facts,expected", [
    ({"degree_level":"phd", "has_applied_for_melbourne_research_degree":True,
      "meets_melbourne_research_course_entry_requirements":True,
      "is_currently_enrolled_melbourne_graduate_research":False}, "satisfied"),
    ({"degree_level":"research_master", "has_applied_for_melbourne_research_degree":False,
      "meets_melbourne_research_course_entry_requirements":False,
      "is_currently_enrolled_melbourne_graduate_research":True}, "satisfied"),
    ({"degree_level":"phd", "has_applied_for_melbourne_research_degree":True,
      "meets_melbourne_research_course_entry_requirements":False,
      "is_currently_enrolled_melbourne_graduate_research":False}, "violated"),
    ({"degree_level":"master_coursework", "has_applied_for_melbourne_research_degree":True,
      "meets_melbourne_research_course_entry_requirements":True,
      "is_currently_enrolled_melbourne_graduate_research":False}, "violated"),
    ({"degree_level":"phd", "has_applied_for_melbourne_research_degree":True,
      "meets_melbourne_research_course_entry_requirements":True}, "satisfied"),
    ({"degree_level":"phd", "has_applied_for_melbourne_research_degree":True,
      "meets_melbourne_research_course_entry_requirements":False}, "unknown"),
    ({"degree_level":"research_master"}, "unknown"),
])
def test_real_prolog_evaluates_melbourne_any_all_tree(facts, expected):
    _, sources, _, target, review = loaded()
    rules = normalize_review(target, review, sources)["proposed_eligibility_rules"]
    result = evaluate_verified_tree(rules, facts, get_actual_value, set(target["source_ids"]))
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["status"] == expected
    assert len(result["conditions"]) == 2


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
def test_endpoint_remains_partial_even_for_fully_satisfied_staged_conditions():
    awards, sources, reviews, _, _ = loaded()
    profile = {"degree_level":"research_master", "has_applied_for_melbourne_research_degree":True,
       "meets_melbourne_research_course_entry_requirements":True,
       "is_currently_enrolled_melbourne_graduate_research":False}
    result = preview_staged_requirements(awards,sources,reviews,SID,profile)
    assert result["staged_requirements_result"]["status"] == "satisfied"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False
