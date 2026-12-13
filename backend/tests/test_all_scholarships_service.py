"""Full-catalog batch integration and safety tests."""
from __future__ import annotations

from copy import deepcopy

import pytest

from backend.app import all_scholarships_service as batch
from backend.app import verified_catalog


def test_every_catalog_record_included_and_unverified_remains_unknown():
    import shutil, pytest
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog needed when a catalog scholarship is released")
    catalog = verified_catalog.get_verified_scholarships()
    report = batch.evaluate_all_scholarships({})
    assert report["catalog_count"] == len(catalog)
    assert len(report["results"]) == len(catalog)
    assert [r["target_id"] for r in report["results"]] == [
        r["id"] for r in catalog
    ]
    assert report["historical_cycles_included"] is True
    assert report["availability_checked"] is False
    assert report["funding_combination_checked"] is False
    assert report["evaluated_count"] + report["not_evaluated_count"] == len(catalog)
    assert sum(report["status_counts"].values()) == len(catalog)
    for scholarship, result in zip(catalog, report["results"]):
        if not scholarship.get("verification", {}).get("requirements_complete"):
            assert result["status"] == "unknown"
            assert result["evaluation_performed"] is False
            assert result["reasoning_engine"] == "not_evaluated"


def test_expired_scholarship_is_not_filtered(monkeypatch):
    item = deepcopy(verified_catalog.get_verified_scholarships()[0])
    item["application_status"] = "expired"
    item["deadline"] = "2020-01-01"
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item])
    report = batch.evaluate_all_scholarships({})
    assert report["catalog_count"] == 1
    assert report["results"][0]["target_id"] == item["id"]


def test_duplicates_rejected_before_evaluation(monkeypatch):
    item = verified_catalog.get_verified_scholarships()[0]
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item, item])
    with pytest.raises(ValueError, match="Duplicate"):
        batch.evaluate_all_scholarships({})


def test_invalid_profile_rejected():
    with pytest.raises(ValueError, match="profile"):
        batch.evaluate_all_scholarships(None)


def test_only_evidence_ready_items_can_reach_prolog(monkeypatch):
    catalog = verified_catalog.get_verified_scholarships()
    item = deepcopy(catalog[0])
    item["verification"]["requirements_complete"] = False
    item["verification"]["eligibility_automation_ready"] = False
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item])
    def prohibited(*args, **kwargs):
        raise AssertionError("Prolog must not run for unverified scholarship")
    from backend.app import profile_evaluator
    monkeypatch.setattr(profile_evaluator, "evaluate_target", prohibited)
    report = batch.evaluate_all_scholarships({})
    assert report["results"][0]["status"] == "unknown"
    assert report["evaluated_count"] == 0


def test_ready_target_delegates_through_shared_evaluation_service(monkeypatch):
    # Verifies orchestration, NOT eligibility correctness; no fabricated
    # rule is installed in the Knowledge Base.
    item = next(x for x in verified_catalog.get_verified_scholarships() if x.get("verification", {}).get("eligibility_automation_ready") is True)
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item])
    calls = []
    def simulated_service(target, profile, kind, *, sources):
        calls.append((target["id"], kind, profile))
        return {"target_id": target["id"], "status": "eligible", "evaluation_performed": True,
                "reasoning_engine": "swi_prolog", "evidence_audit": {"evidence_status": "ready"},
                "conditions": [{"status": "satisfied"}]}
    monkeypatch.setattr(batch, "evaluate_documented_target", simulated_service)
    result = batch.evaluate_all_scholarships({"nationality": "Vietnam"})
    assert calls == [(item["id"], "scholarship", {"nationality": "Vietnam"})]
    assert result["evaluated_count"] == 1
    assert result["status_counts"]["eligible"] == 1


@pytest.mark.parametrize("status", ["eligible", "ineligible", "conditional", "unknown", "satisfied", "violated"])
@pytest.mark.parametrize("engine", [None, "python", "not_evaluated", "llm"])
def test_batch_rejects_forged_or_unattributed_eligibility(monkeypatch, status, engine):
    """Every performed eligibility inference needs explicit Prolog provenance."""
    item = verified_catalog.get_verified_scholarships()[0]
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item])
    monkeypatch.setattr(batch, "evaluate_documented_target", lambda *args, **kwargs: {
        "target_id": item["id"], "status": status,
        "reasoning_engine": engine, "evaluation_performed": True,
    })
    with pytest.raises(RuntimeError, match="SWI-Prolog"):
        batch.evaluate_all_scholarships({})


@pytest.mark.parametrize("status", ["eligible", "ineligible", "conditional", "unknown"])
def test_batch_accepts_pre_normalized_prolog_only(monkeypatch, status):
    """Existing normalized labels remain usable only with Prolog provenance."""
    item = next(x for x in verified_catalog.get_verified_scholarships() if x.get("verification", {}).get("eligibility_automation_ready") is True)
    monkeypatch.setattr(batch.verified_catalog, "get_verified_scholarships", lambda: [item])
    monkeypatch.setattr(batch, "evaluate_documented_target", lambda *args, **kwargs: {
        "target_id": item["id"], "status": status,
        "reasoning_engine": "swi_prolog", "evaluation_performed": True,
        "evidence_audit": {"evidence_status": "ready"},
        "conditions": [{"status": status}],
    })
    result = batch.evaluate_all_scholarships({})
    assert result["results"][0]["status"] == status
    assert result["evaluated_count"] == 1
