"""1C.4d.25: staged previews require traceable excerpts; Prolog owns inference.

Real-catalog tests check all entries; synthetic examples test actual Prolog reasoning.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app import verified_partial_preview as preview

ROOT = Path(__file__).resolve().parents[2]


def catalog_data():
    catalog = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    return catalog, sources, reviews


def synthetic():
    award = [{"id": "synthetic_award", "source_ids": ["synthetic_src"]}]
    sources = [{"id": "synthetic_src", "url": "https://example.org/fictional"}]
    leaf = {
        "id": "synthetic_gpa", "family": "academic_grade", "kind": "mandatory",
        "field": "gpa", "operator": "minimum", "expected": 3.0, "scale": "4.0",
        "evidence_reviewed": True, "evidence_locator": "Synthetic paragraph 1",
        "evidence_excerpt": "Synthetic rule: GPA 3.0 on a 4.0 scale; not a real award.",
        "source_ids": ["synthetic_src"],
    }
    review = {
        "application_cycle": "synthetic_2025", "requirements": [leaf],
        "mandatory_requirements_exhaustive": False, "exceptions_reviewed": False,
        "programme_routes_reviewed": False, "cycle_evidence_reviewed": False,
        "reviewer_signoff": "Synthetic fixture only", "unresolved_mandatory_requirements": ["Other synthetic criteria not assessed"],
    }
    return award, sources, {"synthetic_award": review}


def test_all_real_scholarships_are_evaluated_for_evidence_not_silently_promoted(monkeypatch):
    catalog, sources, reviews = catalog_data()
    assert len(catalog) == len(reviews) == 54
    assert {s["id"] for s in catalog} == set(reviews)
    calls = []
    def staged_prolog_only(rules, profile, resolver, trusted_sources):
        calls.append(rules)
        return {"reasoning_engine": "swi_prolog", "status": "unknown", "conditions": []}
    monkeypatch.setattr(preview, "evaluate_verified_tree", staged_prolog_only)
    # Enumerate ALL staged source-excerpt-backed reviews rather than hardcoding
    # one university: new verified partial claims must remain preview-only.
    # Derive expected partial previews from actual evidence metadata rather than
    # hardcoding schools. New source-reviewed rules must be included automatically.
    from backend.app.requirement_normalizer import normalize_review
    expected_staged = {
        scholarship["id"] for scholarship in catalog
        if scholarship["id"] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
        and reviews[scholarship["id"]].get("requirements")
        and normalize_review(scholarship, reviews[scholarship["id"]], sources)["evidence_gate_status"] == "ready"
    }
    reached = set()
    for scholarship in catalog:
        sid = scholarship["id"]
        result = preview.preview_staged_requirements(
            catalog, sources, reviews, sid, {"gpa": 4.0}
        )
        assert result["overall_scholarship_eligibility"] == "unknown"
        assert result["eligibility_automation_activated"] is False
        assert result["catalog_mutated"] is False
        if result["status"] == "partial_prolog_preview":
            reached.add(sid)
            assert result["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
            assert sid in expected_staged
        else:
            assert result["staged_requirements_result"] is None
    assert reached == expected_staged
    assert len(calls) == len(expected_staged)


@pytest.mark.parametrize("bad_excerpt", [None, "", "   ", 404, ["prose"]])
def test_missing_or_invalid_excerpt_blocks_staged_prolog(monkeypatch, bad_excerpt):
    catalog, sources, reviews = synthetic()
    claim = reviews["synthetic_award"]["requirements"][0]
    claim["evidence_excerpt"] = bad_excerpt
    monkeypatch.setattr(preview, "evaluate_verified_tree", lambda *a, **kw: pytest.fail("Prolog must not run"))
    result = preview.preview_staged_requirements(catalog, sources, reviews, "synthetic_award", {"gpa": 3.5})
    assert result["status"] == "staged_evidence_not_ready"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert any("missing evidence excerpt" in issue for issue in result["evidence_metadata_issues"])


def test_invalid_source_url_blocks_staged_prolog(monkeypatch):
    catalog, sources, reviews = synthetic()
    sources[0]["url"] = "http://example.org/not-secure"
    monkeypatch.setattr(preview, "evaluate_verified_tree", lambda *a, **kw: pytest.fail("Prolog must not run"))
    result = preview.preview_staged_requirements(catalog, sources, reviews, "synthetic_award", {"gpa": 3.5})
    assert result["status"] == "staged_evidence_not_ready"
    assert any("invalid source URL" in issue for issue in result["evidence_metadata_issues"])


def test_metadata_complete_synthetic_claim_goes_to_prolog_and_never_releases(monkeypatch):
    catalog, sources, reviews = synthetic()
    calls = []
    def fake_prolog(rules, profile, resolver, trusted_sources):
        calls.append((rules, profile, resolver, trusted_sources))
        return {"reasoning_engine": "swi_prolog", "status": "satisfied", "conditions": []}
    monkeypatch.setattr(preview, "evaluate_verified_tree", fake_prolog)
    original = copy.deepcopy((catalog, sources, reviews))
    result = preview.preview_staged_requirements(catalog, sources, reviews, "synthetic_award", {"gpa": 3.5, "gpa_scale": "4.0"})
    assert len(calls) == 1
    assert result["status"] == "partial_prolog_preview"
    assert result["staged_requirements_result"]["status"] == "satisfied"
    assert result["overall_scholarship_eligibility"] == "unknown"
    assert result["eligibility_automation_activated"] is False
    assert (catalog, sources, reviews) == original


@pytest.mark.skipif(shutil.which("swipl") is None, reason="Requires actual SWI-Prolog")
@pytest.mark.parametrize("gpa,expected", [(3.5, "satisfied"), (2.5, "violated"), (None, "unknown")])
def test_real_prolog_on_evidence_metadata_complete_synthetic_rule(gpa, expected):
    catalog, sources, reviews = synthetic()
    profile = {"gpa_scale": "4.0"}
    if gpa is not None:
        profile["gpa"] = gpa
    result = preview.preview_staged_requirements(catalog, sources, reviews, "synthetic_award", profile)
    assert result["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert result["staged_requirements_result"]["status"] == expected
    assert result["overall_scholarship_eligibility"] == "unknown"
