"""NUS selected full-time PhD route: never overwrite opposing applicant claims."""
import json
from pathlib import Path
import pytest

from backend.app.nus_asean_programme_context import resolve_nus_asean_programme_fact
from backend.app.nus_research_computing_route import preview_nus_research_computing_route

ROOT = Path(__file__).resolve().parents[2]
CS = "nus_computing_phd_computer_science_2026_27"
IS = "nus_computing_phd_information_systems_2026_27"


def data():
    read = lambda name: json.loads((ROOT / "data/verified" / name).read_text(encoding="utf-8"))
    scholarships = read("scholarships.json")
    return (next(s for s in scholarships if s["id"] == "nus_research_scholarship"),
            read("programs.json"), read("sources.json"))


@pytest.mark.parametrize("selected", [CS, IS])
@pytest.mark.parametrize("conflict,reason", [
    ({"research_study_mode": "part_time"}, "conflicting_full_time_programme_claim"),
    ({"research_study_mode": "hybrid"}, "conflicting_full_time_programme_claim"),
    ({"is_full_time_study": False}, "conflicting_full_time_programme_claim"),
    ({"is_full_time_study": 1}, "invalid_full_time_study_fact"),
    ({"is_full_time_study": 0}, "invalid_full_time_study_fact"),
    ({"is_full_time_study": "true"}, "invalid_full_time_study_fact"),
    ({"is_full_time_study": []}, "invalid_full_time_study_fact"),
])
def test_conflicting_mode_never_manufactures_prolog_route(selected, conflict, reason, monkeypatch):
    scholarship, programmes, sources = data()
    profile = {"selected_verified_programme_id": selected, **conflict}
    # If routing erroneously calls the inference engine, fail immediately.
    from backend.app import nus_research_computing_route as module
    monkeypatch.setattr(module, "evaluate_verified_tree", lambda *args: pytest.fail("Untrusted route sent to Prolog"))
    preview = preview_nus_research_computing_route(scholarship, profile, programmes, sources)
    assert preview["status"] == "unknown"
    assert preview["reasoning_engine"] is None
    assert preview["reason"] == reason
    assert preview["overall_scholarship_eligibility"] == "unknown"
    facts, context = resolve_nus_asean_programme_fact(profile, programmes, sources)
    assert context["status"] == reason
    assert context["study_at_nus_fact_supplied"] is False
    assert facts["is_nus_asean_research_degree_at_nus"] is None


@pytest.mark.parametrize("selected", [CS, IS])
def test_consistent_mode_retains_only_bounded_source_scoped_route(selected, monkeypatch):
    scholarship, programmes, sources = data()
    from backend.app import nus_research_computing_route as module
    calls = []
    def infer(rules, facts, resolver, trusted_sources):
        calls.append((rules, facts, trusted_sources))
        return {"reasoning_engine": "swi_prolog", "status": "satisfied", "conditions": []}
    monkeypatch.setattr(module, "evaluate_verified_tree", infer)
    profile = {"selected_verified_programme_id": selected,
               "research_study_mode": "full_time", "is_full_time_study": True}
    preview = preview_nus_research_computing_route(scholarship, profile, programmes, sources)
    assert preview["status"] == "satisfied"
    assert preview["overall_scholarship_eligibility"] == "unknown"
    assert preview["eligibility_automation_activated"] is False
    assert len(calls) == 1
    facts, context = resolve_nus_asean_programme_fact(profile, programmes, sources)
    assert facts["is_nus_asean_research_degree_at_nus"] is True
    assert context["overall_scholarship_eligibility"] == "unknown"
