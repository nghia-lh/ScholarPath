"""Griffith exact-cycle intake and new-commencing Prolog fact contract, catalog-wide safety."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
MERIT = "griffith_international_academic_merit"
VC = "griffith_vice_chancellor_international"
SOURCES = {
    MERIT: "src_griffith_international_academic_merit",
    VC: "src_griffith_vice_chancellor_international",
}
FIELDS = {"griffith_commencement_intake", "is_new_commencing_student"}


def data():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    return (load("data/verified/scholarships.json"),
            load("data/verified/sources.json"),
            load("reports/requirement_reviews.json"))


def test_54_awards_requirements_source_scope_and_unreleased():
    awards, sources, reviews = data()
    assert len(awards) == len(reviews) == 54
    for target in awards:
        sid = target["id"]
        matching = [r for r in reviews[sid]["requirements"] if r.get("field") in FIELDS]
        assert len(matching) == (2 if sid == VC else 1 if sid == MERIT else 0), sid
        for claim in matching:
            assert claim["source_ids"] == [SOURCES[sid]]
            assert claim["evidence_reviewed"] is True
            assert claim["evidence_locator"] and claim["evidence_excerpt"]
            validate_rule({**claim, "verified": True})
        assert reviews[sid]["automated_eligibility_allowed"] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        if sid in SOURCES:
            normalized = normalize_review(target, reviews[sid], sources)
            assert normalized["status"] == ("ready_for_human_release_review" if sid in {VC, "griffith_international_academic_merit"} else "incomplete_review")
    summary = inventory()
    assert summary["staged_atomic_leaf_count"] >= 119
    assert summary["criteria_compatibility_summary"]["staged_backend_contract_blocked"] == 0
    assert summary["human_release_candidates"] == 10


def test_exact_intakes_fail_closed_and_source_restricted():
    _, _, reviews = data()
    merit_rule = next(x for x in reviews[MERIT]["requirements"] if x.get("field") == "griffith_commencement_intake")
    vc_rule = next(x for x in reviews[VC]["requirements"] if x.get("field") == "griffith_commencement_intake")
    assert "2025-T3" in merit_rule["expected"]
    assert "2025-T3" not in vc_rule["expected"]
    assert {"2026-T1", "2027-T3"}.issubset(set(vc_rule["expected"]))
    for bad in (None, "", 2027, True, "2027", "2028-T1", "2027-T4", "2027-t1"):
        assert get_actual_value({"griffith_commencement_intake": bad}, merit_rule) is None
    assert get_actual_value({"griffith_commencement_intake": "2025-T3"}, merit_rule) == "2025-T3"
    with pytest.raises(ValueError):
        validate_rule({**merit_rule, "verified": True, "source_ids": [SOURCES[VC]]})
    with pytest.raises(ValueError):
        validate_rule({**vc_rule, "verified": True, "expected": ["2026-T1"]})


def test_new_commencing_boolean_is_not_assumed():
    _, _, reviews = data()
    rule = next(x for x in reviews[VC]["requirements"] if x.get("field") == "is_new_commencing_student")
    assert rule["expected"] is True
    for value in (None, "true", "false", 1, 0, ""):
        assert get_actual_value({"is_new_commencing_student": value}, rule) is None
    assert get_actual_value({"is_new_commencing_student": True}, rule) is True
    assert get_actual_value({"is_new_commencing_student": False}, rule) is False
    with pytest.raises(ValueError):
        validate_rule({**rule, "verified": True, "source_ids": [SOURCES[MERIT]]})
    with pytest.raises(ValueError):
        validate_rule({**rule, "verified": True, "expected": False})


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("sid,change,status", [
    (MERIT, {}, "satisfied"),
    (MERIT, {"griffith_commencement_intake": "2025-T3"}, "satisfied"),
    (MERIT, {"griffith_commencement_intake": "2028-T1"}, "unknown"),
    (MERIT, {"griffith_commencement_intake": None}, "unknown"),
    (VC, {}, "satisfied"),
    (VC, {"griffith_commencement_intake": "2025-T3"}, "violated"),
    (VC, {"is_new_commencing_student": False}, "violated"),
    (VC, {"is_new_commencing_student": None}, "unknown"),
])
def test_prolog_staged_intake_and_commencing_no_eligibility_release(sid, change, status):
    awards, sources, reviews = data()
    profile = {
        "nationality": "Vietnam", "degree_level": "bachelor",
        "gpa": 6.5, "gpa_scale": "7.0", "is_full_time_study": True,
        "is_international_fee_paying": True,
        "meets_programme_entry_requirements": True,
        "is_griffith_excluded_programme": False,
        "has_programme_offer_by_deadline": True,
        "griffith_commencement_intake": "2027-T1",
        "is_new_commencing_student": True,
        "institutional_claims": {"griffith": {"has_griffith_vc_au_nz_citizenship": False}},
    }
    profile.update(change)
    if sid == VC:
        from backend.app.verified_evaluation_service import evaluate_documented_target
        award = next(a for a in awards if a['id'] == sid)
        result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
        if profile['griffith_commencement_intake'] not in ('2026-T3', '2027-T1', '2027-T2'):
            assert result['status'] == 'unknown'
            assert result['evaluation_performed'] is False
            assert result['evidence_audit']['evidence_status'] == 'out_of_reviewed_application_cycle_scope'
        else:
            assert result['reasoning_engine'] == 'swi_prolog'
            assert result['status'] == status
            assert result['evaluation_performed'] is True
    else:
        # Griffith Merit is now released: a staged preview deliberately delegates
        # to verified eligibility API. Exercise that API rather than dereference
        # its intentionally absent staged_requirements_result.
        from backend.app.verified_evaluation_service import evaluate_documented_target
        award = next(a for a in awards if a['id'] == sid)
        result = evaluate_documented_target(award, profile, 'scholarship', sources=sources)
        if profile['griffith_commencement_intake'] == '2028-T1':
            # No reviewed policy for this future round: evidence gate blocks
            # before Prolog and returns UNKNOWN, never INELIGIBLE.
            assert result['status'] == 'unknown'
            assert result['evaluation_performed'] is False
            assert result['reasoning_engine'] == 'not_evaluated'
            assert result['evidence_audit']['evidence_status'] == 'out_of_reviewed_application_cycle_scope'
        else:
            assert result['reasoning_engine'] == 'swi_prolog'
            assert result['status'] == status
            assert result['evaluation_performed'] is True
