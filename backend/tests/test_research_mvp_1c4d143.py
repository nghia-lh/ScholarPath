"""Batch 143 Research MVP: only 54 established catalog records may be evaluated.

Two proposed schemes remain source-verified as real *opportunities* but are
never eligible until the full official cycle-specific release gate is passed.
"""
import json
from pathlib import Path

from backend.app import all_scholarships_service as service
from backend.app.verified_catalog import get_mvp_scope, get_verified_scholarships
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
RELEASED = {
    "monash_international_merit_undergraduate",
    "griffith_vice_chancellor_international",
    "unsw_international_student_award",
    "unsw_international_scientia_coursework",
    "griffith_international_academic_merit",
    "deakin_international_excellence",
    'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
EXTERNAL = {"sydney_international_scholarship", "adelaide_university_research_scholarship"}
ACTIVE_EXTERNAL = set()


def test_fifteen_target_groups_and_historical_54_catalog_unchanged():
    scope = get_mvp_scope()
    active = scope[scope["active_mvp_target_key"]]
    assert {group: len(ids) for group, ids in active["groups"].items()} == {
        "bachelor": 4, "coursework": 4, "research": 7,
    }
    assert len(active["ids"]) == len(set(active["ids"])) == 15
    assert active["ids"] == sum(active["groups"].values(), [])
    catalog = {row["id"]: row for row in get_verified_scholarships()}
    assert len(catalog) == 54
    assert set(active["ids"]) - set(catalog) == ACTIVE_EXTERNAL
    assert {sid for sid, record in catalog.items()
            if record.get("verification", {}).get("eligibility_automation_ready") is True} == RELEASED
    for sid in RELEASED:
        assert catalog[sid]["verification"]["requirements_complete"] is True


def test_candidate_metadata_does_not_create_verdict_or_fake_rank():
    data = json.loads((ROOT / "data/review/research_mvp_candidates_1c4d143.json").read_text())
    assert len(data["candidates"]) == 2
    for row in data["candidates"]:
        assert row["id"] in EXTERNAL
        assert row["source_url"].startswith("https://")
        assert row["eligibility_automation_ready"] is False
        assert row["release_status"] == "unknown"
        assert row["unresolved"]
        assert set(row["eligible_degree_levels"]) == {"research_master", "phd"}


def test_prolog_only_candidate_screening_never_calls_evaluator(monkeypatch):
    catalog_ids = {item["id"] for item in get_verified_scholarships()}
    called = []

    def safe_evaluation(target, profile, target_type, *, sources):
        assert target["id"] in catalog_ids
        called.append(target["id"])
        return {"target_id": target["id"], "target_type": "scholarship",
                "status": "unknown", "reasoning_engine": "not_evaluated",
                "evaluation_performed": False,
                "evidence_audit": {"evidence_status": "incomplete"}}

    monkeypatch.setattr(service, "evaluate_documented_target", safe_evaluation)
    response = service.screen_focused_mvp({"nationality": "Vietnam"})
    assert response["screened_count"] == 15
    assert response["evaluated_count"] == 0
    assert response["catalog_count"] == 54
    assert response["status_counts"]["unknown"] == 15
    assert set(called).isdisjoint(EXTERNAL)
    assert len(called) == 15
    for item in response["results"]:
        if not item["evaluation_performed"]:
            assert item["evaluation_performed"] is False
            assert item["status"] == "unknown"
            assert item["reasoning_engine"] == "not_evaluated"
            assert item["evidence_audit"]["evidence_status"] == "incomplete"
            assert item["award_received"] == "not_determined"


def test_legacy_readiness_not_retroactively_reinterpreted():
    result = summarize()
    assert result["full_catalog_count"] == 54
    assert len(result["completion_target_15"]) == 15
    assert len(result["completion_target_17"]) == 17
    assert result["unreleased_external_candidates"] == sorted(EXTERNAL)
    assert result["groups"]["primary"]["fully_verified"] == 10


def test_research_profile_records_rankings_without_prolog_policy_inference():
    # Existing ResearchPapers UI stores ranking per paper, not as a universal
    # scholarship requirement. No new backend rule fields or AI ranking introduced.
    source = (ROOT / "frontend/src/components/ResearchPapers.tsx").read_text()
    assert all(fragment in source for fragment in (
        'value="core"', 'value="scimago"', 'value="jcr"',
        'ranking_year', 'ranking_source_url', 'e.g. Q1 or A*',
    ))
