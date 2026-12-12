"""Prolog-only 2027 USYDIS *candidate* initial-screening policy.

The selected University of Sydney International Stipend Scholarship is NOT an
RTP stipend or fee-offset award. The cited 2027 source establishes preliminary
international HDR/application-route/round inputs, NOT exhaustive scholarship
conditions. This module never releases eligibility or claims an award.

Python checks evidence identity, date syntax and cycle scope. All AND/OR,
comparisons and the three-valued screening outcome are decided by SWI-Prolog.
"""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
from typing import Any

from .verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE_ID = "sydney_international_scholarship"
SOURCE_ID = "src_candidate_sydney_usydis_2027_official_page"
URL = "https://www.sydney.edu.au/scholarships/australian-government-research-training-program/rtp-international.html"


def _candidate() -> dict[str, Any]:
    content = json.loads((ROOT / "data/review/research_mvp_candidates_1c4d143.json").read_text(encoding="utf-8"))
    matches = [x for x in content["candidates"] if x.get("id") == CANDIDATE_ID]
    if len(matches) != 1:
        raise ValueError("USYDIS candidate identity missing or duplicated")
    return matches[0]


def _source_scope(candidate: dict[str, Any]) -> dict[str, int] | None:
    """Provenance gate; never evaluates applicant eligibility in Python."""
    facts = candidate.get("verified_2027_rounded_facts") or {}
    draft = candidate.get("source_scoped_initial_applicant_policy_draft") or {}
    if (candidate.get("source_url") != URL or candidate.get("selected_award_variant") != "USYDIS_Stipend"
            or candidate.get("verified_policy_cycle") != "2027"
            or candidate.get("eligibility_automation_ready") is not False
            or candidate.get("release_status") != "unknown"
            or facts.get("target_award") != "USYDIS_Stipend"
            or facts.get("international_students") is not True
            or facts.get("eligible_higher_degree_by_research") is not True
            or draft.get("source_url") != URL
            or draft.get("publication_allowed") is not False
            or draft.get("review_status") != "partial_source_observations_only_NOT_released"
            or draft.get("policy_stage") != "2027_USYDIS_initial_scholarship_consideration_not_award"
            or [x.get("key") for x in draft.get("mandatory_source_observations", [])]
               != ["international_student", "higher_degree_by_research", "application_route", "submitted_by_round_deadline"]):
        return None
    # The drafted alternatives must still represent the source-described
    # commencing/enrolled split; an altered review must never silently pass.
    observations = draft["mandatory_source_observations"]
    route = observations[2]
    if (route.get("operator") != "OR"
            or [(x.get("type"), x.get("requires")) for x in route.get("alternatives", [])]
               != [("commencing", ["applied_for_sydney_HDR_admission", "submitted_USYDIS_scholarship_form"]),
                   ("currently_enrolled", ["currently_enrolled_in_sydney_HDR", "submitted_USYDIS_scholarship_form"])]) :
        return None
    periods = facts.get("submission_deadlines_by_research_period")
    if (not isinstance(periods, list) or len(periods) != 2
            or [(x.get("research_period"), x.get("submission_deadline")) for x in periods]
               != [("RP1-RP2 2027", "2026-09-11"), ("RP3-RP4 2027", "2026-12-18")]):
        return None
    return {x["research_period"]: date.fromisoformat(x["submission_deadline"]).toordinal() for x in periods}


def _date_ordinal(value: Any) -> int | None:
    # The official timeline publishes calendar dates, not a verified cutoff
    # time/timezone. Accept date-only input, never guess a midnight instant.
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        d = date.fromisoformat(value)
        return d.toordinal() if d.isoformat() == value else None
    except ValueError:
        return None


def preview_sydney_usydis_2027(profile: dict[str, Any]) -> dict[str, Any]:
    """Evaluate cited *subset* through Prolog; never publish full eligibility."""
    base = {
        "scholarship_id": CANDIDATE_ID,
        "award_variant": "USYDIS_Stipend",
        "policy_cycle": "2027",
        "scope": "USYDIS_2027_source_observations_ONLY_not_complete_eligibility",
        "status": "unknown",
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "award_selection": "not_evaluated",
        "admission_eligibility": "not_evaluated",
        "funding_award_outcome": "not_evaluated",
        "reasoning_engine": None,
        "source_url": URL,
        "catalog_publication": False,
    }
    if not isinstance(profile, dict):
        raise ValueError("profile must be a JSON object")
    round_deadlines = _source_scope(_candidate())
    if round_deadlines is None:
        return {**base, "reason": "source_identity_or_policy_draft_mismatch"}
    if ("sydney_award_variant" in profile and profile["sydney_award_variant"] != "USYDIS_Stipend"):
        return {**base, "reason": "unverified_sydney_award_variant"}
    if ("sydney_policy_cycle" in profile and profile["sydney_policy_cycle"] != "2027"):
        return {**base, "reason": "unverified_sydney_policy_cycle"}
    round_id = profile.get("sydney_research_period")
    if not isinstance(round_id, str) or round_id not in round_deadlines:
        return {**base, "reason": "unknown_or_unverified_research_period"}

    def leaf(field: str, operator: str, expected: Any) -> dict[str, Any]:
        return {"kind": "mandatory", "field": field, "operator": operator,
                "expected": expected, "source_ids": [SOURCE_ID], "verified": True}

    # Applicant-route alternatives are evaluated as a single OR expression by
    # SWI-Prolog. The form is required for either applicant path.
    rules = [
        leaf("international_student_status", "equals", True),
        leaf("degree_level", "one_of", ["research_master", "phd"]),
        {"operator": "any", "rules": [
            {"operator": "all", "rules": [
                leaf("applied_for_sydney_HDR_admission", "equals", True),
                leaf("sydney_hdr_admission_submitted_at", "maximum", round_deadlines[round_id]),
                leaf("submitted_USYDIS_scholarship_form", "equals", True),
            ]},
            {"operator": "all", "rules": [
                leaf("currently_enrolled_in_sydney_HDR", "equals", True),
                leaf("submitted_USYDIS_scholarship_form", "equals", True),
            ]},
        ]},
        leaf("sydney_scholarship_application_submitted_at", "maximum", round_deadlines[round_id]),
    ]
    operands = {
        **profile,
        "sydney_scholarship_application_submitted_at": _date_ordinal(
            profile.get("sydney_scholarship_application_submitted_at")
        ),
        "sydney_hdr_admission_submitted_at": _date_ordinal(
            profile.get("sydney_hdr_admission_submitted_at")
        ),
    }
    # This source is candidate-reviewed and not released in the verified
    # catalog. The single identifier licenses only a provisional Prolog
    # expression and can never be used for full verified scholarship release.
    evaluated = evaluate_verified_tree(rules, operands, lambda p, r: p.get(r["field"]), {SOURCE_ID})
    if evaluated.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("SWI-Prolog required for USYDIS preliminary screening")
    return {
        **base, "status": evaluated["status"], "reason": "prolog_evaluated_unreleased_source_subset",
        "reasoning_engine": "swi_prolog", "research_period": round_id,
        "deadline_calendar_date": date.fromordinal(round_deadlines[round_id]).isoformat(),
        "conditions": evaluated["conditions"], "source_ids": [SOURCE_ID],
        "notice": "Four preliminary source observations only; complete USYDIS award terms, exclusions and release review remain unresolved.",
    }
