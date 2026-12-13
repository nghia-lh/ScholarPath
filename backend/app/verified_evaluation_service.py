
"""
ScholarPath - Verified Evaluation Service.

Evidence-gated eligibility evaluation for documented
university programs and scholarships.

Architecture:

    FastAPI
       |
       v
    Verified Evaluation Service
       |
       v
    Source Evidence Audit
       |
       +-- Incomplete / unreviewed -> UNKNOWN
       |
       +-- Ready -> Profile Evaluator
                       |
                       v
                   SWI-Prolog

Important:
- SWI-Prolog is the authoritative reasoning engine.
- Python does not independently decide eligibility.
- Deadlines and live application availability are
  outside the current evaluation scope.
- Missing or unverified evidence must not produce
  a definitive eligibility result.
"""

from __future__ import annotations

from typing import Any

from . import profile_evaluator
from . import verified_catalog

from .source_evidence import (
    audit_target_evidence,
)

from .scholarship_prolog_bridge import (
    combine_with_prolog,
)


# ============================================================
# 1. EVALUATION POLICY
# ============================================================

EVALUATION_SCOPE = "documented_requirements"

DISCLAIMER = (
    "This assessment compares the applicant profile "
    "with documented admission or scholarship requirements. "
    "It does not establish current application availability, "
    "guarantee admission, or confirm a scholarship award."
)


# ============================================================
# 2. UNKNOWN RESULT FOR INSUFFICIENT EVIDENCE
# ============================================================

def _unknown_result(
    target: dict[str, Any],
    target_type: str,
    audit: dict[str, Any],
) -> dict[str, Any]:
    """
    Return UNKNOWN without evaluating applicant eligibility.

    This is an evidence-gate decision, not a
    SWI-Prolog eligibility conclusion.
    """

    return {
        "target_id": target.get("id"),
        "target_type": target_type,
        "name": (
            target.get("program_name")
            or target.get("name")
        ),
        "status": "unknown",
        "reasoning_engine": "not_evaluated",
        "conditions": [],
        "evaluation_performed": False,
        "reason": (
            "The documented eligibility requirements "
            "have not passed evidence verification."
        ),
        "evidence_audit": audit,
        "evaluation_scope": EVALUATION_SCOPE,
        "availability_checked": False,
        "availability_status": "not_evaluated",
        "disclaimer": DISCLAIMER,
    }


# ============================================================
# 3. EVALUATE ONE DOCUMENTED TARGET
# ============================================================

def evaluate_documented_target(
    target: dict[str, Any],
    profile: dict[str, Any],
    target_type: str,
    *,
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Evaluate one documented admission or scholarship target.

    Steps:
        1. Validate input.
        2. Audit requirement evidence.
        3. Return UNKNOWN if evidence is insufficient.
        4. Otherwise invoke the unified Prolog evaluator.

    The optional sources parameter is intended for
    internal use and isolated tests. Public API callers
    must not supply their own trusted source registry.
    """

    if target_type not in {
        "admission",
        "scholarship",
    }:
        raise ValueError(
            "target_type must be admission or scholarship"
        )

    if not isinstance(target, dict):
        raise ValueError(
            "target must be a dictionary"
        )

    if not isinstance(profile, dict):
        raise ValueError(
            "profile must be a dictionary"
        )

    if sources is None:
        sources = verified_catalog.get_verified_sources()

    # --------------------------------------------------------
    # Evidence gate
    # --------------------------------------------------------

    audit = audit_target_evidence(
        target,
        sources,
    )

    if audit["evidence_status"] != "ready":
        return _unknown_result(
            target,
            target_type,
            audit,
        )

    # Griffith's 2027 strategic/project-specific allocations can amend award
    # eligibility.  The released standard-policy screening MUST retain its
    # explicit scope metadata; deleting it cannot silently widen the review.
    if (target.get("id") in {"griffith_guiprs", "griffith_guprs"}
            and (target.get("verification") or {}).get("eligibility_automation_ready") is True):
        scope = (target.get("verification") or {}).get("policy_scope")
        if (not isinstance(scope, dict)
                or scope.get("id") != "griffith_published_standard_2027"
                or scope.get("profile_field") != "scholarship_policy_variant"):
            return {
                **_unknown_result(target, target_type, {
                    **audit,
                    "evidence_status": "missing_required_policy_scope",
                }),
                "reason": "The mandatory reviewed standard-policy scope is missing or invalid; no eligibility verdict was computed.",
            }

    # Explicitly unreviewed degree pathways are outside this policy audit.
    # For example UNSW ISA landing-page Diploma vs binding coursework-degree
    # terms: do not let an unrelated hard violation create a false ineligible
    # scholarship verdict for an applicant in the unreviewed pathway.
    review = target.get("verification") or {}
    excluded_degree_routes = review.get("excluded_unverified_degree_routes")
    if excluded_degree_routes is not None:
        if (not isinstance(excluded_degree_routes, list)
                or not excluded_degree_routes
                or not all(isinstance(route, str) and route.strip()
                           for route in excluded_degree_routes)):
            raise ValueError("Invalid unreviewed degree route evidence scope")
        degree = profile_evaluator.declared_target_degree(profile)
        # An ambiguous alias must not bypass an evidence-scope exclusion.
        supplied_routes = [profile.get(k) for k in ("degree_level", "target_degree_level")]
        if degree is None:
            degree = next((v for v in supplied_routes if isinstance(v, str) and v.strip().casefold() in {r.strip().casefold() for r in excluded_degree_routes}), None)
        if (isinstance(degree, str) and degree.strip().casefold()
                in {route.strip().casefold() for route in excluded_degree_routes}):
            return {
                **_unknown_result(target, target_type, {
                    **audit, "evidence_status": "out_of_reviewed_degree_route_scope",
                    "supplied_degree_route": degree,
                }),
                "reason": "This degree route has conflicting or unverified official policy; no eligibility verdict was computed.",
            }

    # Scope of independently reviewed application rounds is an EVIDENCE gate,
    # never a Python eligibility rule. A cycle not covered by the official
    # review is UNKNOWN, not a rejection; SWI-Prolog alone decides inside scope.
    review = target.get("verification") or {}
    reviewed_rounds = review.get("reviewed_application_rounds")
    if reviewed_rounds is not None:
        field = review.get("reviewed_intake_profile_field")
        if (not isinstance(reviewed_rounds, list) or not reviewed_rounds
                or not all(isinstance(v, str) and v for v in reviewed_rounds)
                or not isinstance(field, str) or not field):
            raise ValueError("Invalid verified application-round evidence scope")
        supplied_round = profile.get(field)
        if supplied_round is not None and supplied_round not in reviewed_rounds:
            return {
                **_unknown_result(target, target_type, {
                    **audit, "evidence_status": "out_of_reviewed_application_cycle_scope",
                    "verified_application_rounds": list(reviewed_rounds),
                    "supplied_application_round": supplied_round,
                }),
                "reason": "This application round has no independently verified cycle-specific policy; no eligibility verdict was computed.",
            }

    # Only the published STANDARD policy of certain scholarship families has
    # been audited. Strategic/project-specific/packaged award variants may have
    # additional unpublished clauses. A variant scope is evidence, not an
    # applicant eligibility criterion: unknown policy returns UNKNOWN *before*
    # Prolog; inside the standard scope SWI-Prolog is the only decision engine.
    policy_scope = review.get("policy_scope")
    if policy_scope is not None:
        if (not isinstance(policy_scope, dict)
                or not isinstance(policy_scope.get("id"), str)
                or not isinstance(policy_scope.get("profile_field"), str)
                or not isinstance(policy_scope.get("description"), str)
                or not policy_scope["id"].strip()
                or not policy_scope["profile_field"].strip()
                or not policy_scope["description"].strip()):
            raise ValueError("Invalid scholarship policy-scope evidence metadata")
        variant_field = policy_scope["profile_field"]
        variant = profile.get(variant_field)
        if variant is not None:
            # An explicit variant other than the certified standard scope must
            # not inherit the standard policy's preliminary verdict.
            if (not isinstance(variant, str)
                    or variant.strip().casefold() not in {
                        "standard", "standard_2027", "published_standard_2027"
                    }):
                return {
                    **_unknown_result(target, target_type, {
                        **audit,
                        "evidence_status": "out_of_reviewed_scholarship_policy_scope",
                        "supplied_policy_variant": variant,
                        "verified_policy_scope": policy_scope["id"],
                    }),
                    "policy_scope": policy_scope["id"],
                    "reason": "This scholarship variant is not covered by the reviewed standard policy; no eligibility verdict was computed.",
                }

    # --------------------------------------------------------
    # Authoritative eligibility reasoning
    # --------------------------------------------------------

    # IMPORTANT:
    # Do not implement eligibility comparisons here.
    #
    # profile_evaluator.evaluate_target() forwards the
    # verified requirement tree to SWI-Prolog.
    #
    # Runtime failures are deliberately propagated.

    decision = profile_evaluator.evaluate_target(
        target,
        profile,
        target_type,
    )

    # A successful metadata audit is not itself a successful inference.
    # Reject a broken/incorrect evaluator response rather than presenting
    # it as an evaluated or missing-applicant-fact result.
    if (not isinstance(decision, dict)
            or decision.get("target_id") != target.get("id")
            or decision.get("target_type") != target_type
            or decision.get("evaluation_performed") is not True
            or decision.get("reasoning_engine") != "swi_prolog"
            or decision.get("status") not in ("satisfied", "violated", "unknown")
            or not isinstance(decision.get("conditions"), list)
            or not decision["conditions"]):
        raise RuntimeError("Evidence-ready target did not return an authoritative SWI-Prolog explanation")

    return {
        **decision,
        "evidence_audit": audit,
        "evaluation_scope": EVALUATION_SCOPE,
        "availability_checked": False,
        "availability_status": "not_evaluated",
        "disclaimer": DISCLAIMER,
        **({
            "policy_scope": policy_scope["id"],
            "policy_scope_note": policy_scope["description"],
        } if policy_scope is not None else {}),
    }


# ============================================================
# 4. LOOK UP A DOCUMENTED TARGET BY ID
# ============================================================

def _find_target(
    target_id: str,
    targets: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Resolve one exact catalog ID.

    Duplicate identifiers are rejected to avoid
    silently selecting the wrong opportunity.
    """

    matches = [
        target
        for target in targets
        if target.get("id") == target_id
    ]

    if not matches:
        raise ValueError(
            f"Unknown target ID: {target_id}"
        )

    if len(matches) > 1:
        raise ValueError(
            f"Duplicate target ID: {target_id}"
        )

    return matches[0]


# ============================================================
# 5. EVALUATE ONE OR TWO SELECTED TARGETS
# ============================================================

def evaluate_documented_by_id(
    profile: dict[str, Any],
    *,
    program_id: str | None = None,
    scholarship_id: str | None = None,
) -> dict[str, Any]:
    """
    Public-facing evaluation workflow.

    Supported:
        - One university program
        - One scholarship
        - A selected program and scholarship together

    The applicant may select target IDs, but cannot
    introduce or override authoritative eligibility rules.

    Admission and scholarship eligibility are assessed
    independently. Their logical conjunction does not
    establish funding compatibility.
    """

    if not isinstance(profile, dict):
        raise ValueError(
            "profile must be a dictionary"
        )

    if program_id is None and scholarship_id is None:
        raise ValueError(
            "program_id or scholarship_id is required"
        )

    for name, value in (
        ("program_id", program_id),
        ("scholarship_id", scholarship_id),
    ):
        if value is None:
            continue

        if (
            not isinstance(value, str)
            or not value.strip()
        ):
            raise ValueError(
                f"{name} must be a non-empty string"
            )

    sources = verified_catalog.get_verified_sources()

    results: list[dict[str, Any]] = []

    # --------------------------------------------------------
    # University admission requirements
    # --------------------------------------------------------

    if program_id is not None:
        program = _find_target(
            program_id,
            verified_catalog.get_verified_programs(),
        )

        admission = evaluate_documented_target(
            program,
            profile,
            "admission",
            sources=sources,
        )

        results.append(admission)

    # --------------------------------------------------------
    # Scholarship requirements
    # --------------------------------------------------------

    if scholarship_id is not None:
        scholarship = _find_target(
            scholarship_id,
            verified_catalog.get_verified_scholarships(),
        )

        scholarship_result = evaluate_documented_target(
            scholarship,
            profile,
            "scholarship",
            sources=sources,
        )

        results.append(scholarship_result)

    # --------------------------------------------------------
    # Overall logical combination using SWI-Prolog
    # --------------------------------------------------------

    statuses = [
        result["status"]
        for result in results
    ]

    overall_status = combine_with_prolog(
        statuses,
        mode="and",
    )

    return {
        "overall_status": overall_status,
        "reasoning_engine": "swi_prolog",
        "results": results,
        "evaluation_scope": EVALUATION_SCOPE,
        "availability_checked": False,
        "availability_status": "not_evaluated",
        "program_scholarship_coverage_checked": False,
        "note": (
            "Admission and scholarship eligibility "
            "are evaluated independently. Their combined "
            "logical status does not confirm that the "
            "selected scholarship can fund the program."
        ),
        "disclaimer": DISCLAIMER,
    }
