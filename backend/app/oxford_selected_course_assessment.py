"""Source-scoped Oxford Clarendon 2027/28 single-course initial assessment.

This is an *actual selected course*, unlike the four-hypothesis What-if.
SWI-Prolog remains the only evaluator. The catalog-wide eligibility release
stays CLOSED because the four-course registry is deliberately bounded.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import verified_catalog
from .requirement_normalizer import normalize_review
from .oxford_clarendon_route_preview import (
    SID, AUDIT_KEY, _bounded_route_signoff_valid,
    preview_oxford_verified_course_initial_scope,
)


class OxfordSelectedCourseError(ValueError):
    pass


def assess_selected_oxford_course(profile: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one actual *self-declared* 2027/28 course, not its admission.

    UNKNOWN is preserved for an absent course, an unreviewed cycle, untrusted
    evidence, unknown facts, or an unreleased scheme-wide policy. A bounded
    satisfied status is ONLY a Prolog result for the verified initial criteria.
    """
    if not isinstance(profile, dict):
        raise OxfordSelectedCourseError("profile must be a JSON object")
    base = {
        "scholarship_id": SID,
        "scope": "oxford_2027_28_selected_course_initial_conditions_only",
        "selected_course_code": profile.get("preferred_course_code"),
        "entry_cycle": profile.get("oxford_entry_cycle"),
        "initial_conditions_status": "unknown",
        "overall_scholarship_eligibility": "unknown",
        "admission_eligibility": "not_evaluated",
        "award_selection": "not_evaluated",
        "funding_award_outcome": "not_evaluated",
        "conditional_funding": None,
        "eligibility_automation_activated": False,
        "catalog_wide_release": False,
        "application_availability_checked": False,
    }
    # Evidence-scope validation, not an applicant eligibility inference.
    if profile.get("oxford_entry_cycle") != "2027/28":
        return {**base, "reason": "unverified_or_missing_entry_cycle"}
    scholarship_rows = [s for s in verified_catalog.get_verified_scholarships()
                        if s.get("id") == SID]
    if len(scholarship_rows) != 1:
        raise OxfordSelectedCourseError("Oxford scholarship catalog is missing or duplicated")
    scholarship = scholarship_rows[0]
    sources = verified_catalog.get_verified_sources()
    review_path = Path(__file__).resolve().parents[2] / "reports" / "requirement_reviews.json"
    review = json.loads(review_path.read_text(encoding="utf-8"))[SID]
    audit = (review.get("policy_family_reviews") or {}).get(AUDIT_KEY) or {}
    routes = audit.get("routes")
    if (not isinstance(routes, list) or len(routes) != 4
            or not _bounded_route_signoff_valid(review, routes)
            or review.get("automated_eligibility_allowed") is not False
            or scholarship.get("verification", {}).get("eligibility_automation_ready") is not False
            or scholarship.get("eligibility_rules") != []):
        raise OxfordSelectedCourseError("Oxford bounded review or release boundary inconsistent")
    selected = [r for r in routes if r.get("course_code") == profile.get("preferred_course_code")]
    if len(selected) != 1:
        return {**base, "reason": "unverified_or_missing_course_route"}
    # The conditional finance description must be anchored to the published
    # Oxford Clarendon scheme, not an arbitrary matching source identifier.
    finance_source = [s for s in sources if s.get("id") == "src_oxford_clarendon_scholarship"]
    if (len(finance_source) != 1
            or finance_source[0].get("url") != "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants"
            or "src_oxford_clarendon_scholarship" not in scholarship.get("source_ids", [])):
        raise OxfordSelectedCourseError("Oxford conditional funding has invalid official source")
    normalized = normalize_review(scholarship, review, sources)
    if (normalized.get("eligibility_blocking_finding_count") != 0
            or normalized.get("evidence_metadata_issues")
            or len(normalized.get("source_trace") or []) != 4):
        raise OxfordSelectedCourseError("Oxford initial criteria evidence incomplete")
    result = preview_oxford_verified_course_initial_scope(
        scholarship, sources, review, profile,
        normalized["proposed_eligibility_rules"],
    )
    if (result.get("overall_scholarship_eligibility") != "unknown"
            or result.get("eligibility_automation_activated") is not False
            or result.get("status") not in {"satisfied", "violated", "unknown"}):
        raise OxfordSelectedCourseError("Oxford assessment crossed unreleased eligibility boundary")
    marker = "verified_course_initial_rule_tree_evaluated_by_prolog"
    status = result["status"]
    if status in ("satisfied", "violated"):
        if (result.get("reason") != marker
                or result.get("reasoning_engine") != "swi_prolog"):
            raise OxfordSelectedCourseError("Definitive Oxford initial conditions require SWI-Prolog")
    source_ids = result.get("source_ids")
    if result.get("reason") == marker:
        if (result.get("reasoning_engine") != "swi_prolog"
                or not isinstance(source_ids, list)
                or len(source_ids) != len(set(source_ids))
                or any(s not in scholarship.get("source_ids", []) for s in source_ids)
                or selected[0].get("source_id") not in source_ids):
            raise OxfordSelectedCourseError("Oxford Prolog result has invalid source provenance")
    return {
        **base,
        "initial_conditions_status": status,
        "reason": result.get("reason"),
        "reasoning_engine": result.get("reasoning_engine"),
        "course_title": selected[0]["course_title"],
        "course_degree_level": selected[0]["degree_level"],
        "course_funding_deadline": selected[0]["funding_deadline_local_date"],
        "course_funding_deadline_time": selected[0]["funding_deadline_local_time"],
        "course_time_zone": selected[0]["time_zone"],
        # Funding is a conditional award description, NOT a financial award result.
        # No 2027/28 cash amount is published as a universal, guaranteed stipend.
        # The official Clarendon scheme page documents full course fees, a living
        # grant at least at the UKRI minimum for full-time award holders, and
        # generally covers the period of fee liability (not continuation charges).
        "conditional_funding": {
            "scope": "if_clarendon_awarded_full_time_2027_28_selected_course",
            "award_confirmed": False,
            "funding_award_outcome": "not_evaluated",
            "course_fees": "full_coverage_if_awarded",
            "course_fee_status": "home_and_overseas",
            "living_costs": "annual_grant_at_least_ukri_minimum_if_awarded",
            "living_grant_amount_gbp_2027_28": None,
            "living_grant_amount_verified_for_2027_28": False,
            "duration": "normally_period_of_course_fee_liability",
            "continuation_charges": "not_covered",
            "additional_extension": "discretionary_and_not_guaranteed",
            "award_selection": "not_evaluated",
            "official_source_id": "src_oxford_clarendon_scholarship",
            "official_source_url": "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants",
        },
        "source_ids": source_ids if result.get("reason") == marker else [selected[0]["source_id"]],
        "conditions": result.get("conditions", []) if result.get("reason") == marker else [],
        "prolog_unresolved_inputs": result.get("prolog_unresolved_inputs", []) if result.get("reason") == marker else [],
        "followup_status": result.get("followup_status", "unavailable"),
        "interpretation": (
            "SWI-Prolog screened this self-declared Oxford course against a source-verified "
            "subset of initial Clarendon conditions. This is NOT a full scholarship "
            "eligibility verdict, an admissions decision or an award offer."
        ),
    }
