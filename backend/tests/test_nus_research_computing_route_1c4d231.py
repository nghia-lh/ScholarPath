"""NUS Research Scholarship: actual Computing PhD routes, not an award."""
import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.nus_research_computing_route import preview_nus_research_computing_route
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "nus_research_scholarship"
CS = "nus_computing_phd_computer_science_2026_27"
IS = "nus_computing_phd_information_systems_2026_27"


def read():
    rows = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    awards = rows("data/verified/scholarships.json")
    return (awards, rows("data/verified/programs.json"),
            rows("data/verified/sources.json"), rows("reports/requirement_reviews.json"),
            next(a for a in awards if a["id"] == SID))


def test_no_selection_never_requires_a_programme_up_front():
    _, programmes, sources, _, award = read()
    result = preview_nus_research_computing_route(award, {}, programmes, sources)
    assert result["status"] == "unknown"
    assert result["reason"] == "select_programme_after_preliminary_screening"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False


@pytest.mark.parametrize("bad_profile", [
    {"selected_verified_programme_id": "invented_programme"},
    {"selected_verified_programme_id": CS, "degree_level": "master_coursework"},
    {"selected_verified_programme_id": IS, "target_degree_level": "bachelor"},
    {"selected_verified_programme_id": IS, "is_nus_computing_full_time_phd": False},
])
def test_unsupported_or_conflicting_choices_cannot_infer_route(bad_profile):
    _, programmes, sources, _, award = read()
    result = preview_nus_research_computing_route(award, bad_profile, programmes, sources)
    assert result["status"] == "unknown"
    assert result["reasoning_engine"] is None


@pytest.mark.parametrize("mutation", [
    "scholarship_source", "computing_scholarship_source", "programme_source",
    "programme_mode", "programme_university", "catalogue_automation_flag",
])
def test_modified_sources_and_programmes_fail_closed(mutation):
    _, programmes, sources, _, award = read()
    ps, ss, a = copy.deepcopy(programmes), copy.deepcopy(sources), copy.deepcopy(award)
    ids = {"scholarship_source": "src_nus_research",
           "computing_scholarship_source": "src_nus_computing_phd_research_scholarship_2026",
           "programme_source": "src_nus_computing_phd_cs_2026"}
    if mutation in ids:
        next(x for x in ss if x["id"] == ids[mutation])["url"] = "https://example.invalid"
    if mutation == "programme_mode":
        next(x for x in ps if x["id"] == CS)["study_mode"] = "part_time"
    if mutation == "programme_university":
        next(x for x in ps if x["id"] == CS)["university"] = "Example"
    if mutation == "catalogue_automation_flag":
        next(x for x in ps if x["id"] == CS)["verification"]["eligibility_automation_ready"] = True
    result = preview_nus_research_computing_route(a, {"selected_verified_programme_id": CS}, ps, ss)
    assert result["status"] == "unknown"
    assert result["reasoning_engine"] is None


def test_route_rule_delegated_to_prolog_and_award_never_inferred(monkeypatch):
    from backend.app import nus_research_computing_route as module
    captured = {}
    def fake(rules, profile, resolver, trusted_sources):
        captured.update(rules=rules, profile=profile, trusted_sources=trusted_sources)
        return {"status": "satisfied", "reasoning_engine": "swi_prolog", "conditions": []}
    monkeypatch.setattr(module, "evaluate_verified_tree", fake)
    _, programmes, sources, _, award = read()
    response = preview_nus_research_computing_route(
        award, {"selected_verified_programme_id": CS}, programmes, sources)
    assert response["status"] == "satisfied"
    assert response["overall_scholarship_eligibility"] == "unknown"
    assert response["award_confirmed"] is False
    assert response["eligibility_automation_activated"] is False
    assert captured["trusted_sources"] == {"src_nus_computing_phd_research_scholarship_2026"}
    assert len(captured["rules"]) == 1
    assert captured["rules"][0]["operator"] == "equals"
    assert captured["rules"][0]["expected"] is True


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
@pytest.mark.parametrize("selected", [CS, IS])
def test_actual_prolog_route_and_admission_are_separate(selected):
    awards, programmes, sources, reviews, award = read()
    response = preview_staged_requirements(
        awards, sources, reviews, SID,
        {"selected_verified_programme_id": selected, "degree_level": "phd"})
    route = response["nus_research_computing_route_preview"]
    assert route["status"] == "satisfied"
    assert route["reasoning_engine"] == "swi_prolog"
    assert route["overall_scholarship_eligibility"] == "unknown"
    admission = response["nus_computing_admission_preview"]
    assert admission["overall_admission_eligibility"] == "unknown"
    assert admission["overall_scholarship_eligibility"] == "unknown"
    assert response["overall_scholarship_eligibility"] == "unknown"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
def test_absent_selection_does_not_block_university_wide_preview():
    awards, _, sources, reviews, _ = read()
    response = preview_staged_requirements(awards, sources, reviews, SID, {"degree_level": "phd"})
    assert response["nus_research_computing_route_preview"]["status"] == "unknown"
    assert response["nus_computing_admission_preview"] is None
    assert response["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert response["overall_scholarship_eligibility"] == "unknown"
