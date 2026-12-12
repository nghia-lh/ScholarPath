"""A NUS Computing PhD programme selection cannot erase applicant degree conflicts.

Only guards evidence-derived facts before the existing SWI-Prolog evaluation;
never infers eligibility in Python or changes scholarship policy/release gates.
"""
import json
from pathlib import Path

import pytest

from backend.app.nus_asean_programme_context import resolve_nus_asean_programme_fact
from backend.app.nus_research_computing_route import preview_nus_research_computing_route

ROOT = Path(__file__).resolve().parents[2]
IDS = ("nus_computing_phd_computer_science_2026_27",
       "nus_computing_phd_information_systems_2026_27")


def catalog():
    def read(name):
        return json.loads((ROOT / "data/verified" / name).read_text(encoding="utf-8"))
    scholarships = read("scholarships.json")
    return (next(item for item in scholarships if item["id"] == "nus_research_scholarship"),
            read("programs.json"), read("sources.json"))


@pytest.mark.parametrize("programme_id", IDS)
@pytest.mark.parametrize("conflict", [
    {"degree_level": "bachelor"},
    {"degree_level": "master"},
    {"target_degree_level": "coursework_master"},
    {"target_degree_level": "research_master"},
    {"degree_level": "phd", "target_degree_level": "master"},
    {"degree_level": 1},
])
def test_conflicting_degree_cannot_create_nus_asean_phd_fact(programme_id, conflict, monkeypatch):
    scholarship, programmes, sources = catalog()
    profile = {"selected_verified_programme_id": programme_id,
               "is_nus_asean_research_degree_at_nus": True, **conflict}
    facts, context = resolve_nus_asean_programme_fact(profile, programmes, sources)
    assert facts["is_nus_asean_research_degree_at_nus"] is None
    assert context["status"] == "profile_programme_degree_conflict"
    assert context["study_at_nus_fact_supplied"] is False
    # Parallel NUS Research route must reject the same contradiction without
    # calling the inference engine, not manufacture a positive route leaf.
    from backend.app import nus_research_computing_route as route
    monkeypatch.setattr(route, "evaluate_verified_tree", lambda *args: pytest.fail("Prolog called on contradictory facts"))
    preview = preview_nus_research_computing_route(scholarship, profile, programmes, sources)
    assert preview["status"] == "unknown"
    assert preview["reason"] == "profile_programme_degree_conflict"
    assert preview["overall_scholarship_eligibility"] == "unknown"


@pytest.mark.parametrize("programme_id", IDS)
@pytest.mark.parametrize("degree", [{"degree_level": "phd"},
                                    {"target_degree_level": "phd"},
                                    {"degree_level": None}, {}])
def test_consistent_or_unspecified_degree_preserves_verified_route(programme_id, degree):
    _, programmes, sources = catalog()
    facts, context = resolve_nus_asean_programme_fact(
        {"selected_verified_programme_id": programme_id, **degree}, programmes, sources)
    assert facts["is_nus_asean_research_degree_at_nus"] is True
    assert context["status"] == "verified_programme_fact_for_prolog"
    assert context["overall_scholarship_eligibility"] == "unknown"
