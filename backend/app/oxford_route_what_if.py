"""Bounded Oxford 2027/28 course-choice what-if; all conditions use SWI-Prolog.

Compares hypothetical course choices, not multiple actual applications. The caller
must explicitly opt into the counterfactual. Never promotes a partial Clarendon
screening result to scholarship/admission/award eligibility or changes KB flags.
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


class OxfordRouteWhatIfError(ValueError):
    pass


def compare_oxford_course_choices(profile: dict[str, Any], *, acknowledge_hypothetical: bool = False) -> dict[str, Any]:
    """Same profile, four independently Prolog-evaluated *hypothetical* routes.

    A course choice carries its published degree level as a *scenario fact*.
    Otherwise comparing a PhD baseline to an MSc route accidentally supplies
    PhD as the MSc applicant degree and Prolog correctly rejects the wrong
    scenario. Existing application timestamps remain hypothetical operands,
    never proof of four actual submissions.
    """
    if not isinstance(profile, dict):
        raise OxfordRouteWhatIfError("profile must be a JSON object")
    if acknowledge_hypothetical is not True:
        raise OxfordRouteWhatIfError("Explicit hypothetical route comparison acknowledgement required")
    if any(k in profile for k in ("preferred_course_code", "course_code")):
        raise OxfordRouteWhatIfError("Omit preferred_course_code: this endpoint varies the course itself")

    scholarship_rows = [x for x in verified_catalog.get_verified_scholarships() if x.get("id") == SID]
    if len(scholarship_rows) != 1:
        raise OxfordRouteWhatIfError("Oxford scholarship missing or duplicated")
    scholarship = scholarship_rows[0]
    sources = verified_catalog.get_verified_sources()
    reviews_path = Path(__file__).resolve().parents[2] / "reports" / "requirement_reviews.json"
    review = json.loads(reviews_path.read_text(encoding="utf-8"))[SID]
    audit = (review.get("policy_family_reviews") or {}).get(AUDIT_KEY) or {}
    routes = audit.get("routes")
    if (not isinstance(routes, list) or len(routes) != 4
            or not _bounded_route_signoff_valid(review, routes)
            or review.get("automated_eligibility_allowed") is not False
            or scholarship.get("verification", {}).get("eligibility_automation_ready") is not False):
        raise OxfordRouteWhatIfError("Oxford bounded route registry is not safe for comparison")
    normalized = normalize_review(scholarship, review, sources)
    if (len(normalized["source_trace"]) != 4
            or normalized["eligibility_blocking_finding_count"] != 0
            or normalized["evidence_metadata_issues"]):
        raise OxfordRouteWhatIfError("Reviewed Clarendon initial conditions are not source-complete")

    alternatives = []
    baseline_degree = profile.get("degree_level")
    for route in routes:
        # The hypothetical course determines the hypothetical target degree.
        # This is a fact substitution, NOT an eligibility decision in Python.
        # Prolog still evaluates both the general scholarship degree rule and
        # the selected course-specific degree rule using this consistent fact.
        scenario = {**profile, "preferred_course_code": route["course_code"],
                    "degree_level": route["degree_level"]}
        outcome = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, scenario,
            normalized["proposed_eligibility_rules"],
        )
        if (outcome.get("overall_scholarship_eligibility") != "unknown"
                or outcome.get("eligibility_automation_activated") is not False
                or outcome.get("status") not in ("satisfied", "violated", "unknown")):
            raise OxfordRouteWhatIfError("Oxford comparison violated eligibility release boundary")
        # A satisfied/violated status can ONLY be displayed when it is the
        # audited composite SWI-Prolog result. An arbitrary or absent `reason`
        # must not bypass the engine check: previously a fabricated status
        # with no reason could be accepted as a successful hypothetical route.
        # UNKNOWN may legitimately have no engine (e.g. unreviewed entry
        # cycle, where we fail before calling the evaluator).
        prolog_marker = "verified_course_initial_rule_tree_evaluated_by_prolog"
        if outcome.get("status") in ("satisfied", "violated"):
            if (outcome.get("reason") != prolog_marker
                    or outcome.get("reasoning_engine") != "swi_prolog"):
                raise OxfordRouteWhatIfError("Oxford route decision must be from SWI-Prolog")
        elif (outcome.get("reason") == prolog_marker
              and outcome.get("reasoning_engine") != "swi_prolog"):
            raise OxfordRouteWhatIfError("Oxford route decision must be from SWI-Prolog")
        # The preview carries evidence IDs, not a license to invent evidence.
        # A Prolog-evaluated status must cite the exact reviewed route and only
        # IDs belonging to this scholarship's verified source set. For an
        # out-of-scope UNKNOWN no rule evaluation occurred, so cite only the
        # reviewed route metadata rather than claiming a Prolog source trace.
        source_ids = outcome.get("source_ids")
        if outcome.get("reason") == prolog_marker:
            if (not isinstance(source_ids, list)
                    or any(not isinstance(sid, str) or sid not in scholarship["source_ids"]
                           for sid in source_ids)
                    or len(set(source_ids)) != len(source_ids)
                    or route["source_id"] not in source_ids):
                raise OxfordRouteWhatIfError("Oxford route evidence provenance mismatch")
        elif outcome.get("status") == "unknown":
            source_ids = [route["source_id"]]
        alternatives.append({
            "course_code": route["course_code"],
            "course_title": route["course_title"],
            "degree_level": route["degree_level"],
            "baseline_degree_level": baseline_degree,
            "scenario_degree_level": route["degree_level"],
            "degree_changed_with_course": baseline_degree != route["degree_level"],
            "entry_cycle": route["entry_cycle"],
            "funding_deadline_local_date": route["funding_deadline_local_date"],
            "funding_deadline_local_time": route["funding_deadline_local_time"],
            "timezone": route["time_zone"],
            "official_course_url": route["official_url"],
            "source_ids": source_ids,
            "initial_conditions_status": outcome["status"],
            "reason": outcome.get("reason"),
            "reasoning_engine": outcome.get("reasoning_engine"),
            "explanations": outcome.get("conditions", []),
            "prolog_unresolved_inputs": outcome.get("prolog_unresolved_inputs", []),
            "followup_status": outcome.get("followup_status", "unavailable"),
            "overall_scholarship_eligibility": "unknown",
            "admission_eligibility": "not_evaluated",
            "award_selection": "not_evaluated",
        })
    return {
        "scholarship_id": SID,
        "scope": "hypothetical_four_verified_oxford_2027_28_routes_only",
        "comparison_semantics": "What if the same applicant chose each reviewed course and its matching degree level at the supplied timestamp? Not proof of four applications.",
        "scenario_dimensions": ["preferred_course_code", "degree_level"],
        "baseline_degree_level": baseline_degree,
        "route_count": len(alternatives),
        "alternatives": alternatives,
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "notice": "Initial Clarendon conditions only, SWI-Prolog results for each verified route. Admission and final award are not evaluated; unverified dates/cycles are UNKNOWN.",
    }
