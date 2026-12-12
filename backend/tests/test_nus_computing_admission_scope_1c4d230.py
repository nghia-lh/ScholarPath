"""NUS Computing PhD reviewed admission rules, separate from NUS ASEAN award."""
import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.nus_computing_admission_preview import preview_nus_computing_admission
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
CS = "nus_computing_phd_computer_science_2026_27"
IS = "nus_computing_phd_information_systems_2026_27"
SID = "nus_asean_research_scholarship"


def data():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    return (load("data/verified/scholarships.json"),
            load("data/verified/programs.json"),
            load("data/verified/sources.json"),
            load("reports/requirement_reviews.json"))


def test_admission_preview_not_attempted_without_selected_programme():
    _, programmes, sources, _ = data()
    result = preview_nus_computing_admission({}, programmes, sources)
    assert result["status"] == "unknown"
    assert result["overall_admission_eligibility"] == "unknown"
    assert result["overall_scholarship_eligibility"] == "unknown"


def test_admission_evidence_pinned_and_untrusted_programmes_excluded():
    _, programmes, sources, _ = data()
    profile = {"selected_verified_programme_id": CS}
    for modification in ("admission_source", "programme_source", "university", "degree"):
        ps, ss = copy.deepcopy(programmes), copy.deepcopy(sources)
        if modification == "admission_source":
            next(s for s in ss if s["id"] == "src_nus_computing_phd_admission_2026")["url"] = "https://example.org"
        if modification == "programme_source":
            next(s for s in ss if s["id"] == "src_nus_computing_phd_cs_2026")["url"] = "https://example.org"
        if modification == "university":
            next(p for p in ps if p["id"] == CS)["university"] = "Unknown"
        if modification == "degree":
            next(p for p in ps if p["id"] == CS)["degree_level"] = "master"
        result = preview_nus_computing_admission(profile, ps, ss)
        assert result["status"] == "unknown"
        assert result["reasoning_engine"] is None
        assert result["overall_admission_eligibility"] == "unknown"


def test_compiler_source_inputs_are_prolog_and_no_gre_hard_gate(monkeypatch):
    from backend.app import nus_computing_admission_preview as module
    captured = {}
    def fake_prolog(rules, profile, resolver, trusted_sources):
        captured["rules"] = rules
        captured["sources"] = trusted_sources
        return {"status": "unknown", "conditions": [], "reasoning_engine": "swi_prolog"}
    monkeypatch.setattr(module, "evaluate_verified_tree", fake_prolog)
    _, programmes, sources, _ = data()
    r = preview_nus_computing_admission({"selected_verified_programme_id": CS}, programmes, sources)
    assert r["reasoning_engine"] == "swi_prolog"
    assert r["status"] == "unknown"
    assert r["overall_admission_eligibility"] == "unknown"
    assert r["overall_scholarship_eligibility"] == "unknown"
    assert captured["sources"] == {"src_nus_computing_phd_admission_2026"}
    assert len(captured["rules"]) == 2
    assert captured["rules"][1]["operator"] == "conditional"
    assert captured["rules"][1]["condition"]["operator"] == "all"
    assert captured["rules"][1]["rule"]["operator"] == "any"
    assert [x["expected"] for x in captured["rules"][1]["rule"]["rules"]] == [6.0, 90]
    def leaf_fields(rule):
        if "field" in rule:
            yield rule["field"]
        for child in rule.get("rules", []):
            yield from leaf_fields(child)
        for branch in ("condition", "rule"):
            if isinstance(rule.get(branch), dict):
                yield from leaf_fields(rule[branch])
    assert "gre" not in set(field for rule in captured["rules"] for field in leaf_fields(rule))


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
@pytest.mark.parametrize("programme", [CS, IS])
@pytest.mark.parametrize("extra,expected", [
    ({}, "unknown"),
    ({"is_international_student": True, "prior_degree_english_medium": False,
      "ielts_overall": 6.5}, "satisfied"),
    ({"is_international_student": True, "prior_degree_english_medium": False,
      "toefl_ibt": 90}, "satisfied"),
    ({"is_international_student": True, "prior_degree_english_medium": False,
      "ielts_overall": 5.5, "toefl_ibt": 85}, "violated"),
    ({"is_international_student": False, "prior_degree_english_medium": False}, "satisfied"),
    ({"is_international_student": True, "prior_degree_english_medium": True}, "satisfied"),
    ({"is_international_student": True, "prior_degree_english_medium": False}, "unknown"),
])
def test_prolog_nus_computing_admission_english_conditional(programme, extra, expected):
    _, programmes, sources, _ = data()
    profile = {"selected_verified_programme_id": programme,
               "has_relevant_bachelor_or_master_degree": True, **extra}
    result = preview_nus_computing_admission(profile, programmes, sources)
    assert result["status"] == expected
    assert result["reasoning_engine"] == "swi_prolog"
    assert result["overall_admission_eligibility"] == "unknown"
    assert result["overall_scholarship_eligibility"] == "unknown"


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Real SWI-Prolog required")
def test_integrated_nus_asean_still_unreleased_with_selected_programme():
    awards, _, sources, reviews = data()
    profile = {
        "selected_verified_programme_id": CS,
        "degree_level": "phd", "nationality": "Vietnam",
        "has_nus_asean_official_upper_honours_or_equivalent": True,
        "has_relevant_bachelor_or_master_degree": True,
        "is_international_student": True,
        "prior_degree_english_medium": False,
        "ielts_overall": 7.0,
    }
    response = preview_staged_requirements(awards, sources, reviews, SID, profile)
    assert response["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert response["nus_computing_admission_preview"]["status"] == "satisfied"
    assert response["nus_computing_admission_preview"]["reasoning_engine"] == "swi_prolog"
    assert response["nus_computing_admission_preview"]["overall_admission_eligibility"] == "unknown"
    assert response["overall_scholarship_eligibility"] == "unknown"
    assert response["eligibility_automation_activated"] is False
