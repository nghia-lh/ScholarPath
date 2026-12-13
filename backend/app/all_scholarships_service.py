"""Evidence-gated, catalog-wide scholarship assessment.

No requirements are invented. Historical cycles are included. The pre-existing
verified evaluation service invokes SWI-Prolog only for evidence-ready targets.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from . import verified_catalog
from .verified_evaluation_service import evaluate_documented_target

VALID_STATUSES = {"eligible", "ineligible", "conditional", "unknown"}
PROLOG_DISPLAY_STATUSES = {"satisfied": "eligible", "violated": "ineligible", "unknown": "unknown"}


def evaluate_all_scholarships(profile: dict[str, Any]) -> dict[str, Any]:
    """Evaluate every record, preserving original catalog order.

    This is a batch *eligibility* operation, not a grant-award prediction,
    application-open checker, or funding-combination assessment.
    """
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")

    scholarships = verified_catalog.get_verified_scholarships()
    sources = verified_catalog.get_verified_sources()

    ids = [item.get("id") for item in scholarships]
    if any(not isinstance(sid, str) or not sid.strip() for sid in ids):
        raise ValueError("Every scholarship must have a nonempty string ID")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate scholarship IDs in verified catalog")

    source_ids = [item.get("id") for item in sources]
    if (any(not isinstance(sid, str) or not sid.strip() for sid in source_ids)
            or len(source_ids) != len(set(source_ids))):
        raise ValueError("Invalid or duplicate source IDs in verified catalog")

    results: list[dict[str, Any]] = []
    for scholarship in scholarships:
        # Each scholarship receives its own Evidence Gate and, if ready,
        # its own authoritative SWI-Prolog evaluation.
        decision = evaluate_documented_target(
            scholarship, profile, "scholarship", sources=sources
        )
        if decision.get("target_id") != scholarship["id"]:
            raise RuntimeError("Target/result ID mismatch")
        # The unified Prolog tree reports satisfied/violated/unknown.
        # Normalize its names for the existing catalog API without deciding
        # eligibility in Python. Never convert a non-evaluated result.
        original_status = decision.get("status")
        if decision.get("evaluation_performed") is True:
            # Every evaluated status, including already-normalized legacy
            # labels, MUST originate in the authoritative SWI-Prolog engine.
            # A pre-normalized `eligible` payload without engine provenance
            # previously bypassed this guard in the batch API.
            if (decision.get("reasoning_engine") != "swi_prolog"
                    or decision.get("evidence_audit", {}).get("evidence_status") != "ready"
                    or not isinstance(decision.get("conditions"), list)
                    or not decision["conditions"]):
                raise RuntimeError("An evaluated eligibility result requires SWI-Prolog, ready evidence and an explanation")
            if (scholarship.get("verification") or {}).get("eligibility_automation_ready") is not True:
                raise RuntimeError("Unreleased policy unexpectedly produced a Prolog verdict")
            if original_status in PROLOG_DISPLAY_STATUSES:
                decision = {**decision, "prolog_status": original_status,
                            "status": PROLOG_DISPLAY_STATUSES[original_status]}
            elif original_status not in VALID_STATUSES:
                raise RuntimeError("Unexpected pre-normalized eligibility status")
        elif original_status != "unknown":
            raise RuntimeError("Non-evaluated scholarship must stay unknown")
        if decision.get("status") not in VALID_STATUSES:
            raise RuntimeError("Unrecognized eligibility status")
        results.append(decision)

    counts = Counter(item["status"] for item in results)
    evaluated = sum(item.get("evaluation_performed") is True for item in results)
    return {
        "catalog_count": len(scholarships),
        "evaluated_count": evaluated,
        "not_evaluated_count": len(scholarships) - evaluated,
        "status_counts": {status: counts[status] for status in (
            "eligible", "ineligible", "conditional", "unknown"
        )},
        "results": results,
        "availability_checked": False,
        "historical_cycles_included": True,
        "funding_combination_checked": False,
        "note": (
            "All catalog entries are included, even when their application "
            "cycle has ended. UNKNOWN due to missing verified requirements "
            "is not a Prolog eligibility decision. Eligibility does not "
            "guarantee admission, funding or an award."
        ),
    }


def inspect_catalog_criteria(reviews: dict[str, Any], evidence_batches: tuple[dict, ...] = (), *, include_gpa_registry: bool = True) -> dict[str, Any]:
    """Inspect applicability for every scholarship without running eligibility.

    The returned triage matrix is independent of the SWI-Prolog decisions
    produced by evaluate_all_scholarships. It never treats missing evidence
    as proof that a criterion is not required.
    """
    from .scholarship_criteria_service import build_criteria_matrix
    from .scholarship_gpa_reference import _load_rules

    return build_criteria_matrix(
        verified_catalog.get_verified_scholarships(),
        verified_catalog.get_verified_sources(),
        reviews, evidence_batches, gpa_reference_rules=_load_rules() if include_gpa_registry else None,
    )


# Focused scholarship-eligibility workflow. Uses the existing evidence-gated
# evaluator; it does not infer eligibility or award decisions in Python.
def screen_focused_mvp(profile: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")
    scope = verified_catalog.get_mvp_scope()
    ids = scope["completion_target_15"]["ids"]
    if len(ids) != 15 or len(set(ids)) != 15:
        raise ValueError("Focused MVP must contain exactly 15 distinct scholarships")
    records = verified_catalog.get_verified_scholarships()
    catalog_ids = [item.get("id") for item in records]
    if any(not isinstance(sid, str) or not sid.strip() for sid in catalog_ids) or len(catalog_ids) != len(set(catalog_ids)):
        raise ValueError("Invalid or duplicate scholarship IDs in verified catalog")
    catalog = {item["id"]: item for item in records}
    # The deadline-focused 15-award MVP must contain only established catalog
    # scholarships. Historical/external candidates remain outside this release
    # queue until a separate, fully verified policy is available.
    if set(ids) - catalog.keys():
        raise ValueError("Focused MVP includes a non-catalog scholarship")
    groups = scope["completion_target_15"]["groups"]
    if ({key: len(groups.get(key, [])) for key in ("bachelor", "coursework", "research")}
            != {"bachelor": 4, "coursework": 4, "research": 7}
            or sum((groups.get(key, []) for key in ("bachelor", "coursework", "research")), []) != ids):
        raise ValueError("Focused MVP requires exactly 4+4+7 ordered catalog scholarships")
    sources = verified_catalog.get_verified_sources()
    # Link navigation is independent of scholarship eligibility. Fail closed
    # if a priority scholarship loses its owned official page after an edit.
    from .knowledge_base_validator import collect_official_scholarship_link_errors
    source_ids = [source.get('id') for source in sources]
    if any(not isinstance(sid, str) or not sid.strip() for sid in source_ids) or len(source_ids) != len(set(source_ids)):
        raise ValueError('Invalid or duplicate source IDs in verified catalog')
    source_lookup = {source['id']: source for source in sources}
    for sid in ids:
        errors = collect_official_scholarship_link_errors(
            catalog[sid], source_lookup, f'{sid}.official_link')
        if errors:
            raise RuntimeError('Invalid MVP official scholarship link: ' + '; '.join(errors))
    from .scholarship_application_status import application_calendar_status
    rows = []
    for sid in ids:
        scholarship = catalog[sid]
        decision = evaluate_documented_target(
            scholarship, profile, "scholarship", sources=sources
        )
        if decision.get("target_id") != sid:
            raise RuntimeError("Scholarship evaluation target mismatch")
        performed = decision.get("evaluation_performed") is True
        if performed:
            if (decision.get("reasoning_engine") != "swi_prolog" or
                    decision.get("evidence_audit", {}).get("evidence_status") != "ready"):
                raise RuntimeError("A scholarship decision requires ready evidence and SWI-Prolog")
            raw = decision.get("status")
            status = PROLOG_DISPLAY_STATUSES.get(raw, raw)
            if status not in VALID_STATUSES:
                raise RuntimeError("Unexpected Prolog status")
        else:
            if decision.get("status") != "unknown":
                raise RuntimeError("Unverified scholarship cannot have a verdict")
            status = "unknown"
        # A release flag alone is not a decision. In particular, a promoted
        # Research award MUST execute its evidence-ready Prolog tree in the
        # same request; a missing/failed evaluation may not be counted as an
        # already released MVP scholarship. Missing SWI-Prolog fails closed.
        declared_ready = (scholarship.get("verification") or {}).get(
            "eligibility_automation_ready") is True
        if sid in {
            "oxford_clarendon_scholarship", "nus_research_scholarship",
            "nus_asean_research_scholarship", "monash_graduate_scholarship",
            "melbourne_graduate_research_2026_review",
        } and declared_ready and not performed:
            raise RuntimeError(
                f"Catalog release flag without evidence-ready SWI-Prolog evaluation: {sid}")
        if performed and not declared_ready:
            raise RuntimeError(
                f"Unreleased policy unexpectedly produced a Prolog verdict: {sid}")
        row = {
            **decision,
            "status": status,
            "name": scholarship.get("name", sid),
            "official_scholarship_url": scholarship.get("official_scholarship_url"),
            "official_scholarship_source_id": scholarship.get("official_scholarship_source_id"),
            "official_link_scope": scholarship.get("official_link_scope"),
            "funding_type": scholarship.get("funding_type"),
            "application_availability": "not_checked",
            "application_status_detail": application_calendar_status(
                scholarship, source_lookup),
            "award_received": "not_determined",
        }
        # Oxford already has a narrowly verified 2027/28 four-course Prolog
        # assessment. Reuse it INSIDE the focused MVP when the student has
        # selected a specific Oxford course. This adds useful applicant-stage
        # information without releasing the scheme-wide scholarship policy.
        # Never infer a course choice from the target field or the shortlist.
        if sid == "oxford_clarendon_scholarship" and not performed and (
            profile.get("preferred_course_code") is not None
            or profile.get("oxford_entry_cycle") is not None
        ):
            from .oxford_selected_course_assessment import assess_selected_oxford_course
            bounded = assess_selected_oxford_course(profile)
            if (bounded.get("overall_scholarship_eligibility") != "unknown"
                    or bounded.get("eligibility_automation_activated") is not False
                    or bounded.get("catalog_wide_release") is not False
                    or bounded.get("scholarship_id") != sid):
                raise RuntimeError("Oxford bounded course assessment crossed its release boundary")
            # Status remains UNKNOWN in all aggregate eligibility counters.
            # The nested result is an INITIAL-CONSIDERATION preview only.
            if status != "unknown" or performed:
                raise RuntimeError("Oxford is not approved for catalog-wide eligibility")
            row["oxford_selected_course_initial"] = bounded
        # An independently signed FOUR-COURSE 2027/28 initial-consideration
        # policy is released, but NOT the catalog-wide Clarendon policy.
        # Evaluate only the selected, verified course. Preserve the legacy
        # catalog-wide UNKNOWN status and its audited counters.
        # The evidence gate chooses catalog-wide release. An unreleased
        # scholarship may expose its independently signed bounded screen,
        # but never both for the same award. When the policy is *actually*
        # released later, do not invoke signoffs which intentionally fail
        # after a full release or present a contradictory UNKNOWN preview.
        if not performed and status == "unknown":
            if sid == "oxford_clarendon_scholarship":
                from .oxford_bounded_initial_release import evaluate_oxford_bounded_initial
                row["bounded_initial_scheme_eligibility"] = evaluate_oxford_bounded_initial(profile)
            elif sid in ('nus_research_scholarship', 'nus_asean_research_scholarship'):
                from .nus_bounded_initial_release import evaluate_nus_bounded_initial
                row['bounded_initial_scheme_eligibility'] = evaluate_nus_bounded_initial(sid, profile)
            elif sid in ('monash_graduate_scholarship', 'melbourne_graduate_research_2026_review'):
                from .research_it_2027_initial_release import evaluate_research_it_bounded_initial
                row['bounded_initial_scheme_eligibility'] = evaluate_research_it_bounded_initial(sid, profile)
        rows.append(row)
    counts = Counter(row["status"] for row in rows)
    # Derive release state from the same evidence-gated catalogue decision
    # instead of pinning the initial historical 10+5 milestone. No test or
    # Python orchestration can 'promote' an unpublished policy by itself.
    # A bounded screen is not a full eligibility evaluation.
    from .oxford_bounded_initial_release import released_oxford_initial_policy_info
    from .nus_bounded_initial_release import bounded_nus_scope_info
    from .research_it_2027_initial_release import POLICIES as RESEARCH_POLICIES, bounded_research_it_scope_info
    signoffs = {
        "oxford_clarendon_scholarship": released_oxford_initial_policy_info,
        "nus_research_scholarship": lambda: bounded_nus_scope_info("nus_research_scholarship"),
        "nus_asean_research_scholarship": lambda: bounded_nus_scope_info("nus_asean_research_scholarship"),
        **{sid: (lambda sid=sid: bounded_research_it_scope_info(sid)) for sid in RESEARCH_POLICIES},
    }
    bounded_policies = []
    for sid, signoff in signoffs.items():
        if sid not in ids:
            raise RuntimeError(f"Bounded policy is outside the 15 MVP awards: {sid}")
        if (catalog[sid].get("verification") or {}).get("eligibility_automation_ready") is True:
            # Catalog-wide release supersedes (and disables) bounded policy.
            continue
        info = signoff()
        if info.get("catalog_wide_release") is not False or info.get("released_for_reviewed_routes") is not True:
            raise RuntimeError(f"Invalid bounded policy signoff: {sid}")
        bounded_policies.append(info)

    existing_released = sum(
        (catalog[sid].get("verification") or {}).get("eligibility_automation_ready") is True
        for sid in ids
    )
    if existing_released + len(bounded_policies) != len(ids):
        raise RuntimeError("Each MVP award must have exactly one verified full or bounded policy scope")
    return {
        "scope": "focused_15_verified_scholarship_eligibility",
        "final_submission_ids": verified_catalog.final_submission_ids(scope),
        "catalog_count": len(catalog),
        "screened_count": len(rows),
        "released_catalog_wide_initial_policies_count": existing_released,
        "released_bounded_initial_policies_count": len(bounded_policies),
        "released_initial_policy_scopes_count": existing_released + len(bounded_policies),
        "bounded_releases": bounded_policies,
        "target_groups": {key: list(groups[key]) for key in ("bachelor", "coursework", "research")},
        "existing_catalog_only": True,
        "evaluated_count": sum(row["evaluation_performed"] is True for row in rows),
        "status_counts": {k: counts[k] for k in ("eligible", "ineligible", "conditional", "unknown")},
        "results": rows,
        "availability_checked": False,
        "application_status_counts": dict(Counter(
            row["application_status_detail"]["status"] for row in rows)),
        "application_status_as_of": (rows[0]["application_status_detail"]["as_of_date"]
                                    if rows else None),
        "award_selection_checked": False,
        "note": (
            "Eligible means published entry conditions are met, NOT that an award was granted. "
            "Unreviewed scholarship policies remain unknown. Expired cycles may be assessed."
        ),
    }
