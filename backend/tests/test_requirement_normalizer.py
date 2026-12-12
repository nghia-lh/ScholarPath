"""No policy decisions are made here. Synthetic examples validate compilation only."""
import copy
import pytest
from backend.app.requirement_normalizer import (
    RequirementReviewError, normalize_review, normalize_all,
)

SCHOLARSHIP = {"id": "fixture_only", "source_ids": ["official_fixture"]}
SOURCES = [{"id": "official_fixture", "url": "https://example.invalid"}]
CLAIM = {"id": "r1", "kind": "mandatory", "family": "academic_grade",
         "field": "gpa", "operator": "minimum", "expected": 3.5,
         "scale": "4.0", "source_ids": ["official_fixture"],
         "evidence_locator": "Section X", "evidence_reviewed": True,
         "evidence_excerpt": "Synthetic requirement excerpt, not real scholarship policy."}
REVIEW = {"application_cycle": "2025/26", "requirements": [CLAIM],
          "mandatory_requirements_exhaustive": True,
          "exceptions_reviewed": True, "programme_routes_reviewed": True,
          "cycle_evidence_reviewed": True, "reviewer_signoff": "Fixture reviewer",
          "unresolved_mandatory_requirements": []}


def test_normalizes_only_verified_claims_and_never_activates():
    result = normalize_review(SCHOLARSHIP, REVIEW, SOURCES)
    assert result["status"] == "ready_for_human_release_review"
    assert result["proposed_eligibility_rules"][0]["operator"] == "minimum"
    assert result["proposed_eligibility_rules"][0]["verified"] is True
    assert result["eligibility_automation_activated"] is False


def test_incomplete_review_cannot_be_released():
    review = copy.deepcopy(REVIEW)
    review["exceptions_reviewed"] = False
    review["unresolved_mandatory_requirements"] = ["Prior funding exclusions"]
    result = normalize_review(SCHOLARSHIP, review, SOURCES)
    assert result["status"] == "incomplete_review"


def test_unknown_source_fails_closed():
    review = copy.deepcopy(REVIEW)
    review["requirements"][0]["source_ids"] = ["unknown"]
    with pytest.raises(RequirementReviewError):
        normalize_review(SCHOLARSHIP, review, SOURCES)


def test_competitive_factor_not_in_hard_rules():
    review = copy.deepcopy(REVIEW)
    review["requirements"][0]["kind"] = "competitive"
    with pytest.raises(RequirementReviewError):
        normalize_review(SCHOLARSHIP, review, SOURCES)


def test_unknown_field_or_missing_gpa_scale_fails():
    review = copy.deepcopy(REVIEW)
    del review["requirements"][0]["scale"]
    with pytest.raises(RequirementReviewError):
        normalize_review(SCHOLARSHIP, review, SOURCES)


def test_nested_any_and_not_compiles_without_reasoning():
    review = copy.deepcopy(REVIEW)
    second = copy.deepcopy(CLAIM)
    second.update({"id": "r2", "field": "nationality", "operator": "equals", "expected": "Vietnam"})
    second.pop("scale")
    review["requirements"] = [{"operator": "any", "rules": [CLAIM, {"operator": "not", "rule": second}]}]
    result = normalize_review(SCHOLARSHIP, review, SOURCES)
    assert result["proposed_eligibility_rules"][0]["operator"] == "any"
    assert len(result["source_trace"]) == 2


def test_all_catalog_records_preserved_even_without_review():
    catalog = [SCHOLARSHIP, {"id": "expired", "source_ids": []}]
    result = normalize_all(catalog, SOURCES, {"fixture_only": REVIEW})
    assert result["catalog_count"] == 2
    assert result["status_counts"]["not_reviewed"] == 1
    assert result["live_catalog_mutated"] is False


def test_duplicate_scholarships_rejected():
    with pytest.raises(RequirementReviewError):
        normalize_all([SCHOLARSHIP, SCHOLARSHIP], SOURCES, {})
