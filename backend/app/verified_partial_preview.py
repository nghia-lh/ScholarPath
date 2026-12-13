"""Preview SOURCE-REVIEWED staged criteria with SWI-Prolog, without releasing eligibility.

The result from evaluating *some* rules must never be presented as a scholarship
eligibility decision. This module never modifies the catalog or Evidence Gate.
"""
from __future__ import annotations

from typing import Any
import json
from pathlib import Path

from . import verified_catalog
from .nus_asean_programme_context import resolve_nus_asean_programme_fact
from .nus_computing_admission_preview import preview_nus_computing_admission
from .nus_research_computing_route import preview_nus_research_computing_route

from .profile_evaluator import get_actual_value
from .scholarship_followup_service import (
    _explanation_matches, _leaves, _supplied_input_for_rule, SPECIALIZED_FIELDS,
    _has_comparable_input, _followup_identity,
)
from .requirement_normalizer import normalize_review
from .source_evidence import audit_target_evidence
from .verified_tree_bridge import evaluate_verified_tree
from .oxford_clarendon_route_preview import (
    preview_oxford_course_funding_deadline,
    preview_oxford_verified_course_initial_scope,
)


class PartialPreviewError(ValueError):
    """Unsafe or unsupported partial-eligibility preview request."""


def _unresolved_staged_inputs(rules: list[dict[str, Any]],
                              explanations: list[dict[str, Any]],
                              profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Describe unknown facts proved by Prolog, not hypothetical eligibility.

    Reuse the existing follow-up explanation traversal, including its handling
    of NOT, OR and conditional applicability. Do not construct candidate rules
    or compare GPA/test thresholds in Python. This is preview metadata ONLY.
    """
    if (len(rules) != len(explanations) or
            not all(_explanation_matches(r, e) for r, e in zip(rules, explanations))):
        raise PartialPreviewError("Staged Prolog explanation does not match its reviewed rules")

    items: list[dict[str, Any]] = []
    seen: dict[tuple[Any, ...], dict] = {}
    for rule, explanation in zip(rules, explanations):
        for leaf, result in _leaves(rule, explanation):
            if result.get("status") != "unknown":
                continue
            field = leaf.get("field")
            if not isinstance(field, str) or not field:
                raise PartialPreviewError("Staged explanation has no valid profile field")
            key = _followup_identity(leaf)
            if key in seen:
                # A later occurrence may establish that this same fact is
                # an applicability prerequisite. Do not lose that priority.
                if leaf.get("_unresolved_scope"):
                    seen[key]["is_applicability_prerequisite"] = True
                continue
            # An explicit raw field may be present but invalid/incomparable.
            # In that case, do NOT tell the student it was never supplied.
            has_raw = _supplied_input_for_rule(profile, leaf)
            comparable = _has_comparable_input(profile, leaf)
            item = {
                "field": field,
                "certificate": leaf.get("certificate"),
                "subject_code": leaf.get("subject_code"),
                "course_id": leaf.get("course_id"),
                "scale": leaf.get("scale"),
                "source_ids": list(leaf.get("source_ids") or []),
                "is_applicability_prerequisite": bool(leaf.get("_unresolved_scope")),
                "input_state": ("supplied_but_unresolved" if has_raw or comparable
                                else "missing_or_not_comparable"),
                "credit_system": leaf.get("credit_system"),
                "degree_level": leaf.get("degree_level"),
                "test_date_not_before": leaf.get("test_date_not_before"),
                "test_date_not_after": leaf.get("test_date_not_after"),
            }
            seen[key] = item
            items.append(item)
    return items



def plan_staged_followups(unresolved: list[dict[str, Any]] | None,
                          staged_status: str) -> dict[str, Any]:
    """Order source-reviewed, Prolog-identified unknowns for staged UI only.

    Never turn a staged subset into a full eligibility verdict. When a staged
    hard requirement is violated, no further applicant questions are required
    for that subset; other unreviewed rules still prevent a scholarship verdict.
    """
    base = {
        "scope": "staged_subset_only_NOT_overall_eligibility",
        "questions": [],
        "known_but_unresolved_fields": [],
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
    }
    if unresolved is None:
        return {**base, "stage": "explanation_unavailable"}
    if staged_status == "violated":
        return {**base, "stage": "staged_hard_requirement_violated"}
    if staged_status == "satisfied":
        return {**base, "stage": "no_staged_questions"}
    if staged_status != "unknown":
        raise PartialPreviewError("Unexpected staged Prolog status")

    def priority(item: dict[str, Any]) -> int:
        if item["is_applicability_prerequisite"]:
            return 0
        if item["field"] not in SPECIALIZED_FIELDS:
            return 1
        return 2

    ordered = sorted(unresolved, key=priority)
    supplied = [item for item in ordered if item["input_state"] == "supplied_but_unresolved"]
    # The old input_state name intentionally covers both missing inputs and
    # incomparable values. Do NOT call these guaranteed missing; the resolver
    # may reject a submitted but incompatible GPA scale or source-scoped claim.
    candidates = [item for item in ordered if item["input_state"] != "supplied_but_unresolved"]
    if not candidates:
        stage = "review_supplied_values" if supplied else "unknown_without_questions"
    elif candidates[0]["is_applicability_prerequisite"]:
        stage = "applicability_inputs_required"
    elif candidates[0]["field"] not in SPECIALIZED_FIELDS:
        stage = "basic_inputs_required"
    else:
        stage = "specialized_inputs_required"
    return {
        **base, "stage": stage, "questions": candidates,
        "known_but_unresolved_fields": supplied,
        "notice": "Questions concern reviewed staged rules only; not a scholarship eligibility decision.",
    }


def preview_staged_requirements(
    catalog: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    reviews: dict[str, Any],
    scholarship_id: str,
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Use Prolog for already-reviewed rule claims, NEVER for full eligibility.

    The evidence gate remains closed even if every staged criterion is satisfied.
    No GPA conversion or work-experience assumptions are made here: the
    application's existing resolver and verified tree bridge apply their guards.
    """
    if not isinstance(catalog, list) or not isinstance(reviews, dict):
        raise PartialPreviewError("Catalog/reviews must have expected types")
    if not isinstance(profile, dict):
        raise PartialPreviewError("Profile must be a JSON object")
    if not isinstance(scholarship_id, str) or not scholarship_id:
        raise PartialPreviewError("A scholarship ID is required")
    ids = [item.get("id") for item in catalog if isinstance(item, dict)]
    if len(ids) != len(catalog) or len(set(ids)) != len(ids):
        raise PartialPreviewError("Catalog contains invalid/duplicate IDs")
    matches = [item for item in catalog if item["id"] == scholarship_id]
    if not matches:
        raise PartialPreviewError("Scholarship ID not in verified catalog")
    scholarship = matches[0]
    if scholarship_id not in reviews:
        return _unavailable(scholarship_id, "no_requirement_review")

    review = reviews[scholarship_id]
    normalized = normalize_review(scholarship, review, sources)
    if normalized["status"] == "ready_for_human_release_review":
        # Released scholarships are handled by the verified evaluation API.
        # Never re-evaluate a live, completed rule tree as a *partial* preview,
        # nor turn this dashboard endpoint into another eligibility engine.
        verification = scholarship.get("verification") or {}
        if (verification.get("requirements_complete") is True
                and verification.get("eligibility_automation_ready") is True
                and scholarship.get("eligibility_rules") == normalized["proposed_eligibility_rules"]):
            return {
                **_unavailable(scholarship_id, "released_use_verified_eligibility_api"),
                "published_initial_policy_assessment": None,
                "release_scope": verification.get("review_scope"),
                "notice": "This scholarship has verified initial eligibility rules. "
                          "Use the verified scholarship evaluation endpoint; "
                          "award selection is not guaranteed.",
            }
        raise PartialPreviewError("Complete review requires verified catalog release signoff")
    if normalized["status"] != "incomplete_review":
        raise PartialPreviewError("Unexpected review status")
    if normalized["eligibility_automation_activated"]:
        raise PartialPreviewError("Partial preview must not activate eligibility")

    rules = normalized["proposed_eligibility_rules"]
    if not rules:
        return _unavailable(scholarship_id, "no_verified_staged_criteria",
                            normalized["unresolved_mandatory_requirements"])

    # A review locator is not a quotation of the actual source. Do not send
    # metadata-incomplete claims to Prolog, even for a partial preview.
    # This gate verifies metadata integrity, NOT the truth of the external page.
    evidence = audit_target_evidence({
        "id": scholarship_id,
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": rules,
    }, sources)
    if evidence["evidence_status"] != "ready":
        result = _unavailable(
            scholarship_id, "staged_evidence_not_ready",
            normalized["unresolved_mandatory_requirements"],
        )
        result["staged_requirement_count"] = len(normalized["source_trace"])
        result["source_trace"] = normalized["source_trace"]
        result["missing_attestations"] = normalized["missing_attestations"]
        result["evidence_metadata_issues"] = evidence["issues"]
        result["warning"] = (
            "Staged claims lack required traceable evidence metadata. "
            "No Prolog evaluation was run; overall eligibility is unknown."
        )
        return result

    # Batch 229: optional evidence-gated programme identity. This only
    # supplies an input FACT to the existing Prolog rule. It is not eligibility
    # reasoning, a new hard criterion or a scholarship admission decision.
    evaluation_profile = profile
    nus_asean_programme_context = None
    if scholarship_id == "nus_asean_research_scholarship":
        evaluation_profile, nus_asean_programme_context = resolve_nus_asean_programme_fact(
            profile, verified_catalog.get_verified_programs(), sources,
        )
    verified_sources = set(scholarship.get("source_ids") or [])
    atomic_output = evaluate_verified_tree(
        rules, evaluation_profile, get_actual_value, verified_sources
    )
    if atomic_output.get("reasoning_engine") != "swi_prolog":
        raise PartialPreviewError("Only SWI-Prolog may evaluate rules")
    explanations = atomic_output.get("conditions")
    if not isinstance(explanations, list):
        raise PartialPreviewError("Missing SWI-Prolog explanations for staged conditions")
    # Older API consumers and synthetic test bridges may omit explanations.
    # Never fabricate missing fields from rules without SWI-Prolog evidence.
    unresolved = (_unresolved_staged_inputs(rules, explanations, evaluation_profile)
                  if explanations else None)

    # Published initial-applicant conditions may be complete even though
    # award selection, bespoke letters and administrative release are NOT.
    # Only show this extra decision when a separately reviewed, exactly
    # matching evidence matrix covers every staged leaf, and Prolog supplied
    # the answer. Do not promote this status into overall scholarship eligibility.
    published_initial = None
    audit = ((review.get("policy_family_reviews") or {})
             .get("initial_public_eligibility_completeness") or {})
    covered_ids = audit.get("mapped_requirement_ids")
    trace_ids = [leaf.get("id") for leaf in normalized["source_trace"]]
    # An audited initial-policy subset may explicitly cover only coursework
    # degree applicants. That is a PRESENTATION SCOPE CHECK, not an eligibility
    # judgement; SWI-Prolog still owns every requirement status. Missing or
    # outside-scope degrees never receive a published-complete label.
    scoped_levels = audit.get("applicability_degree_levels")
    in_audited_scope = (
        not isinstance(scoped_levels, list)
        or (bool(scoped_levels)
            and isinstance(profile.get("degree_level") or profile.get("target_degree_level"), str)
            and (profile.get("degree_level") or profile.get("target_degree_level")) in scoped_levels)
    )
    # A named pending finding may be excluded ONLY when it concerns the
    # explicitly excluded Diploma route, while all other findings remain
    # blocking. Never let this scoped public label waive a release gate.
    out_of_scope_keys = audit.get("excluded_out_of_scope_finding_keys", [])
    findings = review.get("research_findings") or []
    excluded_out_of_scope_valid = (
        isinstance(out_of_scope_keys, list)
        and len(set(out_of_scope_keys)) == len(out_of_scope_keys)
        and (not out_of_scope_keys or (
            isinstance(scoped_levels, list)
            and set(scoped_levels) == {"bachelor", "master_coursework"}
            and all(any(f.get("key") == key and "Diploma" in f.get("statement", "")
                        for f in findings if isinstance(f, dict))
                    for key in out_of_scope_keys)
        ))
    )
    blocking_in_scope = any(
        link["eligibility_blocking"]
        and (not excluded_out_of_scope_valid
             or not isinstance(link.get("finding_index"), int)
             or findings[link["finding_index"]].get("key") not in out_of_scope_keys)
        for link in normalized["finding_links"]
    )
    if (audit.get("reviewed") is True
            and excluded_out_of_scope_valid
            and in_audited_scope
            and audit.get("automated_eligibility_release_attested") is False
            and audit.get("individual_scholarship_agreement_attested") is False
            and isinstance(covered_ids, list)
            and len(covered_ids) == len(trace_ids) > 0
            and len(set(covered_ids)) == len(covered_ids)
            and set(covered_ids) == set(trace_ids)
            and isinstance(audit.get("source_ids"), list)
            and set(audit["source_ids"]) == {
                source for leaf in normalized["source_trace"]
                for source in leaf.get("source_ids", [])
            }
            and audit.get("initial_requirement_count") == len(trace_ids)
            and not blocking_in_scope
            and atomic_output.get("status") in {"satisfied", "violated", "unknown"}):
        labels = {"satisfied": "meets_published_initial_conditions",
                  "violated": "fails_published_initial_conditions",
                  "unknown": "insufficient_applicant_information"}
        published_initial = {
            "scope": "reviewed_public_initial_applicant_conditions_only",
            "status": labels[atomic_output["status"]],
            "prolog_status": atomic_output["status"],
            "reasoning_engine": "swi_prolog",
            "checked_requirement_count": len(trace_ids),
            "award_selection_verified": False,
            "overall_scholarship_eligibility": "unknown",
            "notice": "Published initial conditions only. Competitive award selection, "
                      "individual agreement and release have not been verified.",
        }

    # Supplemental verified route-deadline test. SWI-Prolog compares normalized
    # UTC timestamps; this never overrides the staged scheme outcome or
    # opens an eligibility release. Only the two 2027/28 audited CS routes apply.
    course_route_preview = None
    verified_course_initial_scope_preview = None
    if scholarship_id == "oxford_clarendon_scholarship":
        course_route_preview = preview_oxford_course_funding_deadline(
            scholarship, sources, review, profile,
        )
        verified_course_initial_scope_preview = preview_oxford_verified_course_initial_scope(
            scholarship, sources, review, profile, rules,
            verified_deadline_preview=course_route_preview,
        )

    # Oxford 2027/28: fail CLOSED for presentation. An unverified course (or
    # omitted course) cannot borrow the scheme-wide self-reported yes/no answer
    # and appear "satisfied". The generic staged tree remains visible for
    # traceability, but the source-scoped route tree is always the preferred
    # initial preview, even when it safely returns UNKNOWN.
    #
    # No Python eligibility reasoning: for a verified route the preferred
    # status is copied unchanged from the SWI-Prolog tree; otherwise the scoped
    # gate returns UNKNOWN without making any course-eligibility determination.
    initial_preview_presentation = None
    if scholarship_id == "oxford_clarendon_scholarship":
        route_preview = verified_course_initial_scope_preview or {}
        has_verified_route = (
            route_preview.get("reason")
                == "verified_course_initial_rule_tree_evaluated_by_prolog"
            and route_preview.get("reasoning_engine") == "swi_prolog"
        )
        # A route result must never be silently promoted through the generic
        # self-report branch if its evidence, timestamp or rule tree is absent.
        selected_status = route_preview.get("status", "unknown")
        if selected_status not in {"satisfied", "violated", "unknown"}:
            raise PartialPreviewError("Unexpected Oxford route Prolog status")
        if not has_verified_route and selected_status != "unknown":
            raise PartialPreviewError("Unverified Oxford route must stay UNKNOWN")
        course_code = profile.get("preferred_course_code")
        reason = route_preview.get("reason", "course_code_required")
        initial_preview_presentation = {
            "preferred_result_key": "verified_course_initial_scope_preview",
            "preferred_status": selected_status,
            "basis": (
                "verified_course_prolog_tree" if has_verified_route
                else "route_not_verified_or_applicant_facts_unresolved"
            ),
            "route_evidence_status": (
                "source_verified" if has_verified_route else "unknown"
            ),
            "reason": reason,
            "requested_course_code": (
                course_code if isinstance(course_code, str) else None
            ),
            "scope": "partial_initial_preview_only_NOT_overall_eligibility",
            "overall_scholarship_eligibility": "unknown",
            "eligibility_automation_activated": False,
            "notice": (
                "Only the source-scoped SWI-Prolog course tree can be preferred "
                "for Oxford initial-conditions display. Generic self-reported "
                "results are retained as diagnostic detail, never substituted "
                "when the course route is unknown. This is NOT scholarship release."
            ),
        }

    # NUS ASEAN: show reviewed application/selection stages alongside the
    # *separate* SWI-Prolog staged eligibility output. These strings are
    # source-bound information, NOT Python eligibility rules or GPA cutoffs.
    nus_asean_policy_stages = None
    if scholarship_id == "nus_asean_research_scholarship":
        policy = review.get("policy_stage_boundaries_1c4d228") or {}
        source_matches = [src for src in sources if isinstance(src, dict)
                          and src.get("id") == "src_nus_asean"]
        required_ids = {
            "nus_asean_research_phd_scope",
            "nus_asean_research_not_singapore",
            "nus_asean_research_verified_asean_country_membership",
            "nus_asean_research_upper_honours_equivalence",
            "nus_asean_research_at_nus",
        }
        if (policy.get("reviewed") is True
                and policy.get("overall_eligibility_released") is False
                and policy.get("award_decision_claimed") is False
                and policy.get("source_id") == "src_nus_asean"
                and len(source_matches) == 1
                and source_matches[0].get("url") == policy.get("source_url")
                and set(policy.get("phd_initial_staged_rule_ids") or []) == required_ids
                and len(policy.get("phd_initial_staged_rule_ids") or []) == len(required_ids)
                and required_ids.issubset(set(trace_ids))
                and policy.get("compulsory_admissions_assessment_items") == [
                    "relevant_degree_gpa", "statement_of_purpose",
                    "recommendation_letters", "curriculum_vitae"]
                and policy.get("optional_competitive_evidence_items") == [
                    "gre", "research_publications_or_projects", "toefl_or_ielts"]
                and policy.get("faculty_intake_application_deadline") == "faculty_specific_not_global"
                and policy.get("master_terms_ambiguity") ==
                    "terms_refer_to_masters_but_eligibility_listing_phd_only_do_not_extrapolate"
                and atomic_output.get("reasoning_engine") == "swi_prolog"):
            nus_asean_policy_stages = {
                "scope": "official_NUS_ASEAN_PhD_policy_stages_NOT_overall_eligibility",
                "source_id": "src_nus_asean",
                "source_url": policy["source_url"],
                "staged_prolog_status": atomic_output["status"],
                "compulsory_admissions_assessment_items": list(
                    policy["compulsory_admissions_assessment_items"]),
                "optional_competitive_evidence_items": list(
                    policy["optional_competitive_evidence_items"]),
                "additional_selection_factors": list(
                    policy["additional_selection_factors"]),
                "postaward_terms": list(policy["postaward_terms"]),
                "verified_funding_2026": dict(policy["verified_funding_2026"]),
                "application_deadline_scope": "faculty_specific_intake",
                "master_applicability": "not_inferred_from_general_terms",
                "overall_scholarship_eligibility": "unknown",
                "eligibility_automation_activated": False,
                "award_guaranteed": False,
                "notice": "Compulsory application materials and optional selection factors "
                          "are not additional hard Prolog eligibility cutoffs. "
                          "Scholarship award selection is independent.",
            }

    # Independently evaluated NUS Computing programme admission subset.
    # This is programme-level research advice, never a scholarship gate or
    # full admission decision. Only call for an explicitly selected programme.
    nus_computing_admission_preview = None
    if (scholarship_id in {"nus_asean_research_scholarship", "nus_research_scholarship"}
            and profile.get("selected_verified_programme_id") is not None):
        nus_computing_admission_preview = preview_nus_computing_admission(
            profile, verified_catalog.get_verified_programs(), sources,
        )

    nus_research_computing_route_preview = None
    if scholarship_id == "nus_research_scholarship":
        nus_research_computing_route_preview = preview_nus_research_computing_route(
            scholarship, profile, verified_catalog.get_verified_programs(), sources,
        )

    return {
        "nus_research_computing_route_preview": nus_research_computing_route_preview,
        "nus_computing_admission_preview": nus_computing_admission_preview,
        "nus_asean_programme_context": nus_asean_programme_context,
        "nus_asean_policy_stages": nus_asean_policy_stages,
        "initial_preview_presentation": initial_preview_presentation,
        "verified_course_initial_scope_preview": verified_course_initial_scope_preview,
        "course_route_deadline_preview": course_route_preview,
        "published_initial_policy_assessment": published_initial,
        "scholarship_id": scholarship_id,
        "scope": "staged_requirements_only_NOT_overall_eligibility",
        "status": "partial_prolog_preview",
        "staged_requirements_result": atomic_output,
        "unresolved_staged_inputs": unresolved,
        "staged_followup_plan": plan_staged_followups(unresolved, atomic_output.get("status")),
        "unresolved_staged_inputs_status": (
            "from_prolog_explanation" if unresolved is not None
            else "explanation_unavailable"
        ),
        "staged_requirement_count": len(normalized["source_trace"]),
        "source_trace": normalized["source_trace"],
        "missing_attestations": normalized["missing_attestations"],
        "unresolved_mandatory_requirements": normalized["unresolved_mandatory_requirements"],
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "catalog_mutated": False,
        "warning": (
            "A satisfied staged subset is NOT evidence of overall scholarship "
            "eligibility. All mandatory programme/cycle/exception requirements "
            "must pass the Evidence Gate first."
        ),
    }


def _unavailable(scholarship_id: str, reason: str,
                 unresolved: list[str] | None = None) -> dict[str, Any]:
    return {
        "scholarship_id": scholarship_id,
        "scope": "staged_requirements_only_NOT_overall_eligibility",
        "status": reason,
        "staged_requirements_result": None,
        "staged_requirement_count": 0,
        "unresolved_mandatory_requirements": unresolved or [],
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "catalog_mutated": False,
    }


def compare_student_to_staged_catalog(
    profile: dict[str, Any], scholarship_id: str | None = None,
) -> dict[str, Any]:
    """Compare a student with source-gated staged rules using SWI-Prolog.

    This is a *partial evidence preview*, never an eligibility verdict. Every
    scholarship is visited for a catalog-wide call, including historical cycles
    and scholarships with no staged rules. Source or rule errors fail closed.
    """
    if not isinstance(profile, dict):
        raise PartialPreviewError("Profile must be a JSON object")
    catalog = verified_catalog.get_verified_scholarships()
    sources = verified_catalog.get_verified_sources()
    path = Path(__file__).resolve().parents[2] / "reports" / "requirement_reviews.json"
    with path.open(encoding="utf-8") as handle:
        reviews = json.load(handle)
    if not isinstance(reviews, dict):
        raise PartialPreviewError("Requirement reviews must be a mapping")
    ids = [item.get("id") for item in catalog]
    if (any(not isinstance(sid, str) or not sid.strip() for sid in ids)
            or len(ids) != len(set(ids))):
        raise PartialPreviewError("Invalid or duplicate scholarship IDs")
    if set(reviews) - set(ids):
        raise PartialPreviewError("Orphan scholarship requirement reviews")
    if scholarship_id is not None:
        if not isinstance(scholarship_id, str) or not scholarship_id.strip():
            raise PartialPreviewError("Scholarship ID must be nonempty")
        if scholarship_id not in ids:
            raise PartialPreviewError("Scholarship ID not in verified catalog")
        selected = [scholarship_id]
    else:
        selected = ids
    results = [preview_staged_requirements(catalog, sources, reviews, sid, profile)
               for sid in selected]
    return {
        "scope": "staged_subset_only_NOT_overall_eligibility",
        "catalog_count": len(ids),
        "selected_count": len(results),
        "results": results,
        "overall_scholarship_eligibility": "unknown",
        "eligibility_automation_activated": False,
        "notice": (
            "Each evaluated condition comes from a staged reviewed subset and is "
            "reasoned by SWI-Prolog. A passed or failed subset is NOT the final "
            "scholarship eligibility outcome. Unreviewed conditions remain unknown."
        ),
    }
