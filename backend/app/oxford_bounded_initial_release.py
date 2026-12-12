"""Oxford Clarendon 2027/28: a *released, narrowly bounded* initial screen.

The four audited IT/data course routes are the entire release scope. This is
NOT an Oxford-wide policy release, admission or award decision. Only the
existing SWI-Prolog evaluation supplies the applicant's eligibility status.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import verified_catalog
from .research_official_funding_reference import (
    official_research_funding_reference, official_research_application_award_terms,
)
from .oxford_selected_course_assessment import assess_selected_oxford_course
from .oxford_clarendon_route_preview import AUDIT_KEY, BOUNDED_AUDIT_KEY, _bounded_route_signoff_valid

SID = "oxford_clarendon_scholarship"
SIGNOFF_KEY = "oxford_four_route_initial_policy_release_1c4d233"
APPROVED_CODES = ("RD_CN1", "TM_MF1", "TM_FB1", "RD_SJ1")
VERDICTS = {"satisfied": "eligible", "violated": "ineligible", "unknown": "unknown"}


def _approval() -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Check human-signed source scope; this function never infers eligibility."""
    reviews = json.loads((Path(__file__).resolve().parents[2] /
                          "reports/requirement_reviews.json").read_text(encoding="utf-8"))
    review = reviews[SID]
    scholarship_rows = [x for x in verified_catalog.get_verified_scholarships() if x.get("id") == SID]
    if len(scholarship_rows) != 1:
        raise RuntimeError("Oxford catalog record missing/duplicated")
    scholarship = scholarship_rows[0]
    routes = ((review.get("policy_family_reviews") or {}).get(AUDIT_KEY) or {}).get("routes")
    scope = (review.get("policy_family_reviews") or {}).get(SIGNOFF_KEY) or {}
    if (not isinstance(routes, list) or not _bounded_route_signoff_valid(review, routes)
            or scope.get("reviewed") is not True
            or scope.get("entry_cycle") != "2027/28"
            or scope.get("approved_course_codes") != list(APPROVED_CODES)
            or scope.get("only_initial_scheme_consideration") is not True
            or scope.get("full_catalog_release") is not False
            or scope.get("admission_and_award_separate") is not True
            or scope.get("no_unsourced_cutoffs") is not True
            or review.get("automated_eligibility_allowed") is not False
            or scholarship.get("verification", {}).get("eligibility_automation_ready") is not False
            or scholarship.get("eligibility_rules") != []
            or {x.get("course_code") for x in routes} != set(APPROVED_CODES)):
        raise RuntimeError("Oxford four-route human review / release boundary invalid")
    return review, scholarship, routes


def released_oxford_initial_policy_info() -> dict[str, Any]:
    """A released *policy scope*, not a judgment about a student or award."""
    _, _, routes = _approval()
    return {
        "scholarship_id": SID,
        "release_type": "bounded_initial_scholarship_consideration",
        "released_for_reviewed_routes": True,
        "entry_cycle": "2027/28",
        "approved_course_codes": [x["course_code"] for x in routes],
        "course_count": len(routes),
        "catalog_wide_release": False,
        "admission_eligibility": "not_evaluated",
        "award_selection": "not_evaluated",
        "official_funding_reference": official_research_funding_reference(SID),
        "official_application_award_terms": official_research_application_award_terms(SID),
        "official_competitive_selection": {
            "source_id": "src_oxford_clarendon_scholarship",
            "source_url": "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants",
            "category": "competitive_selection_not_hard_eligibility",
            "factors": [
                "outstanding_academic_record_and_relative_merit",
                "future_academic_potential_and_research_aptitude",
                "motivation_for_proposed_study",
            ],
            "numeric_gpa_cutoff": None,
            "note": "Oxford's 3.7/4 example describes typical successful candidates; it is NOT a universal pass/fail threshold. Selection varies by discipline and cohort.",
            "award_selection_status": "not_evaluated",
        },
    }


def evaluate_oxford_bounded_initial(profile: dict[str, Any]) -> dict[str, Any]:
    """Evaluate only selected audited course, using the existing Prolog result."""
    info = released_oxford_initial_policy_info()
    if not isinstance(profile, dict):
        raise ValueError("profile must be a JSON object")
    default = {
        **info,
        "status": "unknown", "evaluation_performed": False,
        "reasoning_engine": "not_evaluated", "conditions": [],
        "overall_catalog_scholarship_eligibility": "unknown",
        "award_received": "not_determined", "application_availability_checked": False,
    }
    if (profile.get("oxford_entry_cycle") != "2027/28"
            or profile.get("preferred_course_code") not in APPROVED_CODES):
        return {**default, "reason": "no_approved_course_and_cycle_selected"}
    # The explicit study-mode fact must be a JSON boolean, not an arbitrary
    # truthy string or integer. Fail outside the bounded review rather than
    # accepting or silently replacing a contradictory applicant declaration.
    full_time_claim = profile.get('is_full_time_study')
    if full_time_claim is not None and type(full_time_claim) is not bool:
        return {**default, 'reason': 'invalid_full_time_study_fact'}
    # All four signed-off Oxford 2027/28 routes are full-time courses. Do not
    # publish a positive bounded assessment when an applicant explicitly
    # describes a part-time route instead; that route has not been audited.
    # Outside the signed-off scope is UNKNOWN, never Python ineligibility.
    if (profile.get("research_study_mode") not in (None, "full_time")
            or profile.get("is_full_time_study") is False):
        return {**default, "reason": "conflicting_full_time_course_claim"}
    preview = assess_selected_oxford_course(profile)
    # This reuses the SAME existing SWI-Prolog tree; three route facts are
    # added for transparency, not to generalise Clarendon scholarship policy.
    if (preview.get("scholarship_id") != SID
            or preview.get("selected_course_code") != profile["preferred_course_code"]
            or preview.get("entry_cycle") != "2027/28"
            or preview.get("overall_scholarship_eligibility") != "unknown"
            or preview.get("catalog_wide_release") is not False
            or preview.get("eligibility_automation_activated") is not False):
        raise RuntimeError("Oxford Prolog selected-course preview boundary mismatch")
    raw = preview.get("initial_conditions_status")
    if raw not in VERDICTS:
        raise RuntimeError("Unexpected Prolog initial eligibility status")
    if preview.get("reason") != "verified_course_initial_rule_tree_evaluated_by_prolog":
        return {**default, "reason": preview.get("reason", "source_scope_not_verified")}
    if (preview.get("reasoning_engine") != "swi_prolog"
            or not isinstance(preview.get("conditions"), list)
            or len(preview["conditions"]) != 7
            or preview.get("admission_eligibility") != "not_evaluated"
            or preview.get("funding_award_outcome") != "not_evaluated"):
        raise RuntimeError("Oxford published assessment must originate in seven Prolog conditions")
    return {
        **default,
        "status": VERDICTS[raw],
        "prolog_status": raw,
        "evaluation_performed": True,
        "reasoning_engine": "swi_prolog",
        "conditions": preview["conditions"],
        "source_ids": preview["source_ids"],
        "selected_course_code": preview["selected_course_code"],
        "official_funding_deadline": preview["course_funding_deadline"],
        "unresolved_inputs": preview["prolog_unresolved_inputs"],
        "conditional_funding": preview["conditional_funding"],
        "reason": "released_initial_scheme_consideration_for_one_verified_2027_28_course",
        "interpretation": "This determines preliminary Clarendon scheme consideration for a source-verified Oxford course only; it does not determine admission, scholarship selection or award.",
    }
