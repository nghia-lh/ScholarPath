"""Malformed evidence metadata cannot manufacture a verified NUS Computing route.

Input validation only: Python must never decide scholarship eligibility.
"""
import copy
import json
from pathlib import Path

import pytest

from backend.app.nus_asean_programme_context import resolve_nus_asean_programme_fact
from backend.app.nus_research_computing_route import preview_nus_research_computing_route

ROOT = Path(__file__).resolve().parents[2]
IDS = ("nus_computing_phd_computer_science_2026_27", "nus_computing_phd_information_systems_2026_27")


def data():
    def load(n):
        return json.loads((ROOT / "data/verified" / n).read_text(encoding="utf-8"))
    scholarship = next(s for s in load("scholarships.json") if s["id"] == "nus_research_scholarship")
    return scholarship, load("programs.json"), load("sources.json")


@pytest.mark.parametrize("programme_id", IDS)
@pytest.mark.parametrize("malformed", ["reviewed", ["reviewed"], True, 1, []])
def test_malformed_verification_is_safe_unknown(programme_id, malformed, monkeypatch):
    scholarship, programmes, sources = data()
    programmes = copy.deepcopy(programmes)
    next(p for p in programmes if p["id"] == programme_id)["verification"] = malformed
    profile = {"selected_verified_programme_id": programme_id}
    facts, context = resolve_nus_asean_programme_fact(profile, programmes, sources)
    assert facts["is_nus_asean_research_degree_at_nus"] is None
    assert context["status"] == "programme_source_unverified"
    assert context["study_at_nus_fact_supplied"] is False
    from backend.app import nus_research_computing_route as module
    monkeypatch.setattr(module, "evaluate_verified_tree", lambda *_: pytest.fail("Prolog invoked with malformed evidence"))
    result = preview_nus_research_computing_route(scholarship, profile, programmes, sources)
    assert result["status"] == "unknown"
    assert result["reason"] == "source_or_programme_scope_untrusted"
    assert result["overall_scholarship_eligibility"] == "unknown"


@pytest.mark.parametrize("programme_id", IDS)
@pytest.mark.parametrize("malformed", ["src_nus_research", {"src_nus_research": True}, True, 1, None, ["src_nus_research", 1]])
def test_malformed_scholarship_source_ids_never_prove_route(programme_id, malformed, monkeypatch):
    scholarship, programmes, sources = data()
    scholarship = copy.deepcopy(scholarship)
    scholarship["source_ids"] = malformed
    from backend.app import nus_research_computing_route as module
    monkeypatch.setattr(module, "evaluate_verified_tree", lambda *_: pytest.fail("Prolog invoked with malformed source IDs"))
    result = preview_nus_research_computing_route(
        scholarship, {"selected_verified_programme_id": programme_id}, programmes, sources)
    assert result["reason"] == "source_or_programme_scope_untrusted"
    assert result["status"] == "unknown"
    assert result["reasoning_engine"] is None


def test_valid_nus_asean_programme_metadata_still_supplies_verified_fact():
    _, programmes, sources = data()
    facts, ctx = resolve_nus_asean_programme_fact(
        {"selected_verified_programme_id": IDS[0]}, programmes, sources)
    assert ctx["status"] == "verified_programme_fact_for_prolog"
    assert facts["is_nus_asean_research_degree_at_nus"] is True
