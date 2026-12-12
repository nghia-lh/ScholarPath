"""Batch 225: exact existing-catalog 4/4/7 MVP; preserve Prolog-only gates."""
import pytest
from backend.app.verified_catalog import get_mvp_scope, get_verified_scholarships
from backend.app import all_scholarships_service as service

def test_research_seven_are_established_catalog_not_external():
    scope = get_mvp_scope()["completion_target_15"]
    assert len(scope["groups"]["bachelor"]) == 4
    assert len(scope["groups"]["coursework"]) == 4
    assert len(scope["groups"]["research"]) == 7
    ids = scope["ids"]
    assert ids == sum(scope["groups"].values(), [])
    assert len(set(ids)) == len(ids) == 15
    catalog = {entry["id"]: entry for entry in get_verified_scholarships()}
    assert set(ids) <= set(catalog)
    assert "sydney_international_scholarship" not in ids
    assert "nus_asean_research_scholarship" in scope["groups"]["research"]
    assert catalog["nus_asean_research_scholarship"]["verification"]["eligibility_automation_ready"] is False

def test_unreleased_research_stays_unknown_even_with_complete_student_profile(monkeypatch):
    original = service.evaluate_documented_target
    def fake(target, profile, target_type, *, sources):
        if target["id"] == "nus_asean_research_scholarship":
            return {"target_id": target["id"], "status": "unknown", "evaluation_performed": False,
                    "reasoning_engine": "not_evaluated", "evidence_audit": {"evidence_status": "incomplete"}}
        return {"target_id": target["id"], "status": "unknown", "evaluation_performed": False,
                "reasoning_engine": "not_evaluated", "evidence_audit": {"evidence_status": "incomplete"}}
    monkeypatch.setattr(service, "evaluate_documented_target", fake)
    result = service.screen_focused_mvp({"nationality": "Vietnam", "degree_level": "phd", "gpa": 4.0})
    assert result["screened_count"] == 15 and result["existing_catalog_only"] is True
    assert list(map(len, result["target_groups"].values())) == [4, 4, 7]
    selected = next(row for row in result["results"] if row["target_id"] == "nus_asean_research_scholarship")
    assert selected["status"] == "unknown" and selected["evaluation_performed"] is False
    assert selected["award_received"] == "not_determined"

def test_rejects_external_candidate_inserted_into_fifteen(monkeypatch):
    original = get_mvp_scope()
    corrupted = {**original, "completion_target_15": {**original["completion_target_15"],
                  "ids": [*original["completion_target_15"]["ids"][:-1], "sydney_international_scholarship"]}}
    monkeypatch.setattr(service.verified_catalog, "get_mvp_scope", lambda: corrupted)
    with pytest.raises(ValueError, match="non-catalog"):
        service.screen_focused_mvp({})
