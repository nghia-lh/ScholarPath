"""Source-scoped Oxford course funding-deadline preview (NOT scholarship release).

Dates are parsed into UTC second operands by Python; only SWI-Prolog decides
whether the student's declared application timestamp meets the official deadline.
A past deadline does not make a student ineligible unless a historical actual
submission time is explicitly supplied and compared for the selected 2027/28 route.
"""
from __future__ import annotations

from datetime import datetime
from copy import deepcopy
from zoneinfo import ZoneInfo
from typing import Any

from .verified_tree_bridge import evaluate_verified_tree

SID = "oxford_clarendon_scholarship"
AUDIT_KEY = "oxford_clarendon_course_routes_1c4d188"
BOUNDED_AUDIT_KEY = "oxford_clarendon_bounded_programme_signoff_1c4d196"


def _bounded_route_signoff_valid(review: dict[str, Any], routes: list[dict[str, Any]]) -> bool:
    """Protect a *bounded* programme-route review from becoming global authority.

    This is only evidence/metadata integrity. SWI-Prolog alone decides the
    applicant's actual deadline and reviewed eligibility conditions.
    """
    if review.get("programme_routes_reviewed") is not True:
        return True  # Legacy route-only previews remain explicitly unreleased.
    signoff = (review.get("policy_family_reviews") or {}).get(BOUNDED_AUDIT_KEY) or {}
    if (signoff.get("reviewed") is not True
            or signoff.get("entry_cycle") != "2027/28"
            or signoff.get("release_claim") is not False
            or signoff.get("global_eligibility_release_allowed") is not False
            or signoff.get("unknown_route_policy", "").split(" -> ")[0] != "outside reviewed subset"
            or signoff.get("programme_route_count") != len(routes)
            or len(routes) != 4):
        return False
    codes = signoff.get("programme_codes")
    sources = signoff.get("official_route_source_ids")
    # Exact course-bound evidence matrix. A simple set of IDs cannot catch
    # swapped dates, changed degrees or source IDs attached to another route.
    # This is a source-scope integrity guard, NOT Python eligibility inference.
    route_keys = (
        "course_code", "entry_cycle", "degree_level", "attendance",
        "funding_deadline_local_date", "funding_deadline_local_time",
        "time_zone", "source_id", "official_url",
    )
    pinned = signoff.get("route_fact_bindings")
    if (not isinstance(pinned, list) or len(pinned) != 4
            or any(not isinstance(x, dict) or set(x) != set(route_keys)
                   for x in pinned)):
        return False
    pinned_by_code = {x.get("course_code"): x for x in pinned}
    if len(pinned_by_code) != 4:
        return False
    if any({k: route.get(k) for k in route_keys}
           != pinned_by_code.get(route.get("course_code")) for route in routes):
        return False
    return (isinstance(codes, list) and isinstance(sources, list)
            and len(set(codes)) == len(codes) == 4
            and len(set(sources)) == len(sources) == 4
            and set(codes) == {r.get("course_code") for r in routes}
            and set(sources) == {r.get("source_id") for r in routes}
            and review.get("automated_eligibility_allowed") is False)


def _utc_second(value: Any, *, timezone: str | None = None) -> int | None:
    """Calendar validation and normalization only, never eligibility evaluation."""
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if timezone is not None:
            if dt.tzinfo is not None:
                return None
            dt = dt.replace(tzinfo=ZoneInfo(timezone))
        if dt.tzinfo is None:
            return None
        return dt.timestamp()
    except (ValueError, OverflowError, TypeError, KeyError):
        return None


def preview_oxford_course_funding_deadline(
    scholarship: dict[str, Any],
    sources: list[dict[str, Any]],
    review: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Compare submitted-at time for an EXACT verified course; fail closed otherwise.

    The returned status describes the *deadline criterion of the selected route*
    only. It is not an admission decision or full scholarship eligibility.
    """
    base = {
        "scope": "verified_oxford_course_deadline_only_NOT_overall_eligibility",
        "status": "unknown",
        "reasoning_engine": None,
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
    }
    if scholarship.get("id") != SID or not isinstance(profile, dict):
        return {**base, "reason": "unsupported_scholarship_or_profile"}
    # An explicitly different entry cycle cannot inherit 2027/28 official
    # funding dates. Do not compare years in Python or infer ineligibility;
    # fail the EVIDENCE SCOPE and leave scholarship eligibility UNKNOWN.
    for cycle_field in ("oxford_entry_cycle", "preferred_entry_cycle"):
        if (cycle_field in profile and profile[cycle_field] is not None
                and profile[cycle_field] != "2027/28"):
            return {**base, "reason": "unreviewed_oxford_entry_cycle"}
    course = profile.get("preferred_course_code")
    if not isinstance(course, str) or not course.strip():
        return {**base, "reason": "course_code_required"}
    audit = (review.get("policy_family_reviews") or {}).get(AUDIT_KEY) or {}
    if audit.get("reviewed") is not True or audit.get("release_claim") is not False:
        return {**base, "reason": "route_evidence_not_reviewed"}
    routes = audit.get("routes") or []
    if (not isinstance(routes, list) or len(routes) != audit.get("route_count")
            or len(routes) < 2 or any(not isinstance(r, dict) for r in routes)):
        return {**base, "reason": "route_registry_invalid"}
    if not _bounded_route_signoff_valid(review, routes):
        return {**base, "reason": "bounded_route_signoff_mismatch"}
    route_by_code = {r.get("course_code"): r for r in routes if isinstance(r, dict)}
    if any(not isinstance(x, str) or not x.strip() for x in route_by_code):
        return {**base, "reason": "route_registry_invalid"}
    if len(route_by_code) != len(routes):
        return {**base, "reason": "route_registry_invalid"}
    route = route_by_code.get(course)
    if route is None:
        return {**base, "reason": "unverified_course_route"}
    source_id = route.get("source_id")
    matching_sources = [s for s in sources if s.get("id") == source_id]
    if (len(matching_sources) != 1
            or source_id not in scholarship.get("source_ids", [])
            or matching_sources[0].get("url") != route.get("official_url")
            or route.get("entry_cycle") != "2027/28"
            or route.get("time_zone") != "Europe/London"
            or route.get("funding_deadline_local_time") != "12:00"):
        return {**base, "reason": "untrusted_or_inconsistent_route_evidence"}
    expected = _utc_second(
        route.get("funding_deadline_local_date", "") + "T" +
        route.get("funding_deadline_local_time", ""),
        timezone=route["time_zone"],
    )
    if expected is None:
        return {**base, "reason": "invalid_official_deadline"}
    # Degree and study mode are course-specific *facts*, not universal
    # Clarendon eligibility thresholds. Reject unsupported audit metadata.
    if (route.get("degree_level") not in {"phd", "master_coursework"}
            or route.get("attendance") != "full_time"):
        return {**base, "reason": "untrusted_course_degree_metadata"}

    # The applicant supplies an actual historical application timestamp; never
    # use today's date or imply that an expired cycle fails eligibility.
    actual = _utc_second(profile.get("oxford_application_submitted_at"))
    rules = [{
        "id": "oxford_verified_course_funding_deadline",
        "kind": "mandatory", "field": "oxford_application_submitted_at",
        "operator": "maximum", "expected": expected,
        "source_ids": [source_id], "verified": True,
    }]
    evaluation = evaluate_verified_tree(
        rules, {"oxford_application_submitted_at": actual},
        lambda p, rule: p.get(rule["field"]), {source_id},
    )
    if evaluation.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("SWI-Prolog required for Oxford route deadline inference")
    return {
        **base,
        "status": evaluation["status"],
        "reasoning_engine": "swi_prolog",
        "reason": "evaluated_verified_course_deadline",
        "course_code": course,
        "entry_cycle": route["entry_cycle"],
        "course_degree_level": route["degree_level"],
        "official_deadline": (
            route["funding_deadline_local_date"] + "T" +
            route["funding_deadline_local_time"]
        ),
        "official_time_zone": route["time_zone"],
        "source_ids": [source_id],
        "conditions": evaluation["conditions"],
    }


# A source-verified route can supply the course-deadline fact, but it cannot
# license full Clarendon eligibility. Compose the FOUR existing reviewed
# applicant-stage rules into a new preview tree; SWI-Prolog evaluates all four.
def preview_oxford_verified_course_initial_scope(
    scholarship: dict[str, Any],
    sources: list[dict[str, Any]],
    review: dict[str, Any],
    profile: dict[str, Any],
    staged_rules: list[dict[str, Any]],
    *,
    verified_deadline_preview: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Source-scoped Prolog preview; replace only the self-reported deadline claim.

    Never use this output as a published scholarship eligibility result. The
    selected course is not a verified admission decision, and unverified routes
    must remain UNKNOWN even if the generic self-reported deadline flag is true.
    """
    base = {
        "scope": "four_reviewed_clarendon_initial_rules_plus_course_degree_for_verified_course_ONLY",
        "status": "unknown",
        "reasoning_engine": None,
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "release_claim": False,
    }
    deadline = (verified_deadline_preview if verified_deadline_preview is not None
                else preview_oxford_course_funding_deadline(
                    scholarship, sources, review, profile
                ))
    if (deadline.get("reason") != "evaluated_verified_course_deadline"
            or deadline.get("reasoning_engine") != "swi_prolog"
            or deadline.get("course_code") != profile.get("preferred_course_code")
            or deadline.get("overall_scholarship_eligibility") != "unknown"
            or deadline.get("eligibility_automation_activated") is not False):
        return {**base, "reason": deadline.get("reason", "unverified_course_route")}

    # Batch 192: a reused preview is transport data, not an authority to
    # introduce a different deadline, source, cycle or course degree into the
    # composite Prolog tree. Rebind every critical operand to the reviewed
    # route and official catalog source WITHOUT repeating the Prolog deadline
    # evaluation. This is provenance validation, not an eligibility decision.
    audit = ((review.get("policy_family_reviews") or {}).get(AUDIT_KEY) or {})
    routes = audit.get("routes")
    if (audit.get("reviewed") is not True
            or audit.get("release_claim") is not False
            or not isinstance(routes, list) or len(routes) != audit.get("route_count")
            or len(routes) < 2 or any(not isinstance(r, dict) for r in routes)):
        return {**base, "reason": "route_evidence_not_reviewed"}
    if not _bounded_route_signoff_valid(review, routes):
        return {**base, "reason": "bounded_route_signoff_mismatch"}
    matching = [r for r in routes if r.get("course_code") == deadline["course_code"]]
    if len(matching) != 1 or len({r.get("course_code") for r in routes}) != len(routes):
        return {**base, "reason": "route_registry_invalid"}
    trusted_route = matching[0]
    trusted_source_id = trusted_route.get("source_id")
    trusted_source = [s for s in sources if isinstance(s, dict)
                      and s.get("id") == trusted_source_id]
    trusted_deadline = (str(trusted_route.get("funding_deadline_local_date", ""))
                        + "T" + str(trusted_route.get("funding_deadline_local_time", "")))
    if (len(trusted_source) != 1
            or trusted_source_id not in scholarship.get("source_ids", [])
            or trusted_source[0].get("url") != trusted_route.get("official_url")
            or trusted_route.get("entry_cycle") != "2027/28"
            or trusted_route.get("time_zone") != "Europe/London"
            or trusted_route.get("funding_deadline_local_time") != "12:00"
            or trusted_route.get("degree_level") not in {"phd", "master_coursework"}
            or trusted_route.get("attendance") != "full_time"
            or deadline.get("source_ids") != [trusted_source_id]
            or deadline.get("entry_cycle") != trusted_route["entry_cycle"]
            or deadline.get("course_degree_level") != trusted_route["degree_level"]
            or deadline.get("official_deadline") != trusted_deadline
            or deadline.get("official_time_zone") != trusted_route["time_zone"]
            or _utc_second(trusted_deadline,
                           timezone=trusted_route["time_zone"]) is None):
        return {**base, "reason": "reused_route_metadata_mismatch"}

    # Refuse accidental expansion or replacement of unrelated eligibility
    # criteria. The four rules are generated by the EXISTING normalizer, not a
    # second independently authored scholarship policy.
    if (len(staged_rules) != 4
            or [r.get("operator") for r in staged_rules]
               != ["one_of", "not", "not", "equals"]
            or staged_rules[0].get("field") != "degree_level"
            or staged_rules[1].get("rule", {}).get("field")
               != "has_deferred_graduate_offer"
            or staged_rules[2].get("rule", {}).get("field")
               != "is_continuing_same_degree"
            or staged_rules[3].get("field")
               != "has_applied_to_oxford_new_degree_by_course_funding_deadline"):
        return {**base, "reason": "unrecognized_clarendon_reviewed_rule_tree"}

    source_id = deadline["source_ids"][0]
    deadline_text = deadline["official_deadline"]
    expected = _utc_second(deadline_text, timezone=deadline["official_time_zone"])
    if expected is None:
        return {**base, "reason": "invalid_official_deadline"}

    rules = deepcopy(staged_rules)
    # Source-bound verified course replaces only the general answer to whether
    # the student met the course-specific funding deadline. No extra cutoff,
    # GPA or publication threshold is created here.
    rules[3] = {
        "field": "oxford_application_submitted_at",
        "kind": "mandatory", "operator": "maximum", "expected": expected,
        "source_ids": [source_id], "verified": True,
    }
    # A selected DPhil route must not pass when the student declares a
    # Master's target (and vice versa). Prolog, not Python, determines this
    # route-specific degree match.
    rules.append({
        "field": "degree_level", "kind": "mandatory", "operator": "equals",
        "expected": deadline["course_degree_level"],
        "source_ids": [source_id], "verified": True,
    })
    # The approved 2027/28 course's exact identity and full-time format are
    # source-backed programme ROUTE facts, not new Clarendon-wide restrictions.
    # Include them in the SAME SWI-Prolog explanation tree to make the bounded
    # publication scope reviewable. A contradictory self-report must not be
    # silently overwritten with a positive catalogue fact.
    if (profile.get("research_study_mode") not in (None, "full_time")
            or profile.get("is_full_time_study") is False):
        return {**base, "reason": "conflicting_verified_full_time_course_route"}
    rules.extend([
        {
            "id": "oxford_verified_2027_28_course_identity",
            "field": "preferred_course_code", "kind": "mandatory",
            "family": "verified_programme_route_identity", "operator": "equals",
            "expected": deadline["course_code"],
            "source_ids": [source_id], "verified": True,
            "evidence_locator": "Oxford 2027/28 verified course page — course identity",
            "evidence_excerpt": trusted_route["course_title"],
        },
        {
            "id": "oxford_verified_2027_28_course_attendance",
            "field": "is_full_time_study", "kind": "mandatory",
            "family": "verified_programme_route_attendance", "operator": "equals",
            "expected": True, "source_ids": [source_id], "verified": True,
            "evidence_locator": "Oxford 2027/28 verified course page — attendance",
            "evidence_excerpt": "Full time",
        },
    ])
    actual = _utc_second(profile.get("oxford_application_submitted_at"))
    facts = {**profile, "oxford_application_submitted_at": actual,
             "is_full_time_study": True}

    from .profile_evaluator import get_actual_value

    result = evaluate_verified_tree(
        rules, facts, get_actual_value,
        set(scholarship.get("source_ids") or []),
    )
    if result.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("SWI-Prolog required for verified Clarendon initial scope")

    # Explain what to supply NEXT using ONLY unknown leaves identified by the
    # existing SWI-Prolog explanation. This never evaluates rule truth in Python,
    # never asks for evidence uploads and never promotes the source-scoped subset
    # to released scholarship eligibility. Reuse the existing trusted rule-tree
    # explanation matcher so a mismatched explanation fails closed.
    from .scholarship_followup_service import _explanation_matches, _leaves
    explanations = result.get("conditions")
    if (not isinstance(explanations, list) or len(explanations) != len(rules)
            or any(not _explanation_matches(rule, explanation)
                   for rule, explanation in zip(rules, explanations))):
        # Never expose a positive result or fabricated follow-ups from a
        # missing/mismatched Prolog tree. Preserve the conservative UNKNOWN
        # contract for callers and older integrations.
        return {
            **base, "reason": "prolog_explanation_unavailable",
            "reasoning_engine": "swi_prolog", "conditions": [],
            "source_ids": sorted({source_id, *(sid for rule in staged_rules
                                   for sid in (rule.get("source_ids") or []))}),
            "prolog_unresolved_inputs": [],
            "followup_status": "explanation_unavailable",
        }

    unknown_facts = []
    seen_fields = set()
    for rule, explanation in zip(rules, explanations):
        for leaf, leaf_result in _leaves(rule, explanation):
            if leaf_result.get("status") != "unknown":
                continue
            field = leaf.get("field")
            if not isinstance(field, str) or field not in {
                "degree_level", "has_deferred_graduate_offer",
                "is_continuing_same_degree", "oxford_application_submitted_at",
                "preferred_course_code", "is_full_time_study",
            }:
                raise RuntimeError("Unexpected Oxford unknown Prolog criterion")
            if field in seen_fields:
                continue
            seen_fields.add(field)
            raw = profile.get(field)
            unknown_facts.append({
                "field": field,
                "input_state": ("missing" if raw is None or raw == ""
                                else "supplied_but_unresolved"),
                "source_ids": list(leaf.get("source_ids") or []),
                "condition_status": "unknown",
            })
    # A provably violated criterion cannot be repaired by completing other
    # facts. Keep the unknown leaves in explanation, but do not mislead the
    # student into thinking the missing answers guarantee qualification.
    next_inputs = unknown_facts if result["status"] == "unknown" else []
    return {
        **base,
        "status": result["status"],
        "reasoning_engine": "swi_prolog",
        "reason": "verified_course_initial_rule_tree_evaluated_by_prolog",
        "course_code": deadline["course_code"],
        "entry_cycle": deadline["entry_cycle"],
        "official_deadline": deadline_text,
        "official_time_zone": deadline["official_time_zone"],
        "source_ids": sorted({source_id, *(sid for rule in staged_rules
                                   for sid in (rule.get("source_ids") or []))}),
        "conditions": result["conditions"],
        "prolog_unresolved_inputs": next_inputs,
        "followup_status": ("needs_input" if result["status"] == "unknown" and next_inputs
                            else "review_supplied_values" if result["status"] == "unknown"
                            else "staged_requirement_violated" if result["status"] == "violated"
                            else "source_scoped_conditions_satisfied"),
        "note": "This is a preview of four published initial conditions plus "
                "three verified course-route facts (degree, identity, attendance) for one "
                "verified Oxford course, not course admission, scholarship "
                "release or a guaranteed award. Current date is not used.",
    }
