"""Normalize source-reviewed scholarship requirement claims into Prolog rule DSL.

This module only validates and compiles *reviewed* human-entered claims.
It does not evaluate student eligibility, extract scholarship facts, mutate the
verified catalog, or set automation-ready flags. SWI-Prolog remains the sole
eligibility and explanation engine.

Review input is a mapping of scholarship IDs to cycle-specific claims, e.g.:
{
  "award_id": {
    "application_cycle": "2025/2026",
    "requirements": [
      {"id":"r1", "family":"academic_grade", "kind":"mandatory",
       "field":"gpa", "operator":"minimum", "expected":3.5,
       "scale":"4.0", "source_ids":["official_source_id"],
       "evidence_locator":"Eligibility section, paragraph 2",
       "evidence_reviewed":true}
    ],
    "mandatory_requirements_exhaustive":true,
    "exceptions_reviewed":true,
    "programme_routes_reviewed":true,
    "cycle_evidence_reviewed":true,
    "reviewer_signoff":"Reviewer and date",
    "unresolved_mandatory_requirements":[]
  }
}
The numbers above are a synthetic schema example, not any real scholarship.
"""
from __future__ import annotations

from collections import Counter
from typing import Any

from .profile_evaluator import validate_rule
from .source_evidence import audit_target_evidence

SUPPORTED_FAMILIES = frozenset({
    "nationality_or_residency", "degree_and_study_mode", "academic_grade",
    "language_qualification", "age_or_graduation_date", "research_qualification",
    "experience", "admission_or_offer", "prior_funding_or_enrolment",
    "eligible_programme_or_route", "documents", "exceptions",
    "application_cycle", "funding_components", "other_mandatory",
})
GROUP_OPERATORS = frozenset({"all", "any", "not", "at_least", "conditional"})
LEAF_OPERATORS = frozenset({"minimum", "maximum", "equals", "one_of"})

# These observations belong to other DSS stages, not initial hard eligibility.
# They remain in the review and must be completed for the relevant funding,
# ranking, admissions workflow, or post-award module. Unknown kinds FAIL CLOSED.
NON_ELIGIBILITY_FINDING_KINDS = frozenset({
    "funding", "award_amount", "competitive", "optional_competitive",
    "selection", "retention", "post_award", "informational",
    "application_cycle", "application_route", "evidence",
})


class RequirementReviewError(ValueError):
    """A review input is invalid (never an eligibility result)."""


def _nonblank(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_unique(items: list[dict], key: str, label: str) -> None:
    values = [item.get(key) for item in items]
    if any(not _nonblank(v) for v in values) or len(set(values)) != len(values):
        raise RequirementReviewError(f"Duplicate/missing {label} {key}")


def _normalize_claim(node: dict[str, Any], trusted_ids: set[str], path: str,
                     leaves: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(node, dict):
        raise RequirementReviewError(f"{path}: requirement must be an object")
    op = node.get("operator")
    if op == "conditional":
        condition = node.get("condition")
        consequence = node.get("rule")
        if not isinstance(condition, dict) or not isinstance(consequence, dict):
            raise RequirementReviewError(f"{path}: conditional needs condition and rule")
        return {
            "operator": "conditional",
            "condition": _normalize_claim(
                condition, trusted_ids, f"{path}.condition", leaves
            ),
            "rule": _normalize_claim(
                consequence, trusted_ids, f"{path}.rule", leaves
            ),
        }

    if op in GROUP_OPERATORS:
        if op == "not":
            child = node.get("rule")
            if not isinstance(child, dict):
                raise RequirementReviewError(f"{path}: not needs rule")
            return {"operator": "not", "rule": _normalize_claim(child, trusted_ids, f"{path}.rule", leaves)}
        children = node.get("rules")
        if not isinstance(children, list) or not children:
            raise RequirementReviewError(f"{path}: group needs nonempty rules")
        result = {"operator": op, "rules": [
            _normalize_claim(child, trusted_ids, f"{path}.rules[{i}]", leaves)
            for i, child in enumerate(children)
        ]}
        if op == "at_least":
            count = node.get("count")
            if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= len(children):
                raise RequirementReviewError(f"{path}: invalid at_least count")
            result["count"] = count
        return result

    if op not in LEAF_OPERATORS:
        raise RequirementReviewError(f"{path}: unsupported operator {op!r}")
    if not _nonblank(node.get("id")):
        raise RequirementReviewError(f"{path}: atomic requirement needs id")
    if node.get("kind") != "mandatory":
        raise RequirementReviewError(f"{path}: competitive/manual conditions cannot enter eligibility rules")
    if node.get("family") not in SUPPORTED_FAMILIES:
        raise RequirementReviewError(f"{path}: unknown criterion family")
    if node.get("evidence_reviewed") is not True or not _nonblank(node.get("evidence_locator")):
        raise RequirementReviewError(f"{path}: source text and review must be recorded")
    source_ids = node.get("source_ids")
    if (not isinstance(source_ids, list) or not source_ids or
        any(not _nonblank(s) or s not in trusted_ids for s in source_ids)):
        raise RequirementReviewError(f"{path}: unknown or missing official source reference")
    if len(set(source_ids)) != len(source_ids):
        raise RequirementReviewError(f"{path}: duplicate source IDs")
    rule = {k: node[k] for k in ("field", "operator", "expected", "scale", "certificate",
        "degree_level", "subject_code", "course_id", "credit_system", "calculation_method",
        "test_date_not_before", "test_date_not_after",
        "experience_relevance_required", "experience_as_of_date") if k in node}
    # Preserve the evidence payload expected by the independent Evidence Gate.
    # The locator identifies a passage; it is NOT itself the source excerpt.
    # Older partial reviews may omit excerpts and may still be staged, but
    # cannot become release-ready until the passage has been reviewed.
    rule.update({
        "verified": True,
        "evidence_reviewed": True,
        "source_ids": list(source_ids),
    })
    if _nonblank(node.get("evidence_excerpt")):
        rule["evidence_excerpt"] = node["evidence_excerpt"]
    try:
        validate_rule(rule)  # Validate against the ACTUAL evaluator schema; do not evaluate.
    except (TypeError, ValueError) as exc:
        raise RequirementReviewError(f"{path}: {exc}") from exc
    leaves.append({
        "id": node["id"], "family": node["family"],
        "evidence_locator": node["evidence_locator"],
        "evidence_excerpt_present": _nonblank(node.get("evidence_excerpt")),
        "source_ids": list(source_ids),
    })
    return rule



def reconcile_research_findings(review: dict[str, Any],
                                claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cross-check EVERY research observation with an explicitly linked claim.

    Text descriptions or mapping_status labels cannot prove that a mandatory
    scholarship policy was encoded. A finding is reconciled only when the
    reviewed claim ID AND the source IDs match. Never infer IDs from prose.
    Shared by normalization and catalog-wide staging so their gates agree.
    """
    found = review.get("research_findings", [])
    if not isinstance(found, list):
        raise RequirementReviewError("research_findings must be a list")
    by_id = {c.get("id"): c for c in claims if isinstance(c, dict)}
    if len(by_id) != len(claims) or any(not _nonblank(k) for k in by_id):
        raise RequirementReviewError("Duplicate/missing reviewed claim ID")
    links = []
    for i, finding in enumerate(found):
        if not isinstance(finding, dict):
            raise RequirementReviewError("research_findings must contain objects")
        target = finding.get("requirement_id")
        raw_status = finding.get("mapping_status")
        status = raw_status if isinstance(raw_status, str) else None
        asserted = status in {"mapped_to_reviewed_rule", "fully_mapped"}
        problems = []
        if asserted and (not isinstance(target, str) or target not in by_id):
            problems.append("mapped_finding_missing_explicit_existing_requirement_id")
        if isinstance(target, str) and target:
            claim = by_id.get(target)
            if claim is None:
                problems.append("finding_references_missing_requirement")
            else:
                f_sources = finding.get("source_ids", [])
                c_sources = claim.get("source_ids", [])
                # A match requires explicit, unique, nonempty source IDs on
                # *both* sides. Malformed lists must fail closed rather than
                # raising TypeError or being treated as an empty-set match.
                def valid_ids(value):
                    return (isinstance(value, list) and bool(value)
                            and all(_nonblank(v) for v in value)
                            and len(value) == len(set(value)))

                if (not valid_ids(f_sources) or not valid_ids(c_sources)
                        or set(f_sources) != set(c_sources)):
                    problems.append("finding_claim_source_mismatch")
        linked = (isinstance(target, str) and target in by_id and not problems)
        raw_kind = finding.get("kind")
        kind = raw_kind if isinstance(raw_kind, str) else None
        # An invalid taxonomy label must never be certified as reconciled,
        # even if the ID and source happen to match a reviewed claim.
        pending = not (asserted and linked) or kind is None
        links.append({
            "finding_index": i, "kind": kind, "mapping_status": status,
            "linked_requirement_id": target if isinstance(target, str) else None,
            "link_verified": linked,
            "problems": problems,
            "pending_human_review": pending,
            # Only eligibility-relevant findings block the eligibility gate.
            # Missing/unknown kind is NOT an excuse to bypass review.
            "eligibility_blocking": pending and kind not in NON_ELIGIBILITY_FINDING_KINDS,
        })
    return links


def normalize_review(scholarship: dict[str, Any], review: dict[str, Any],
                     sources: list[dict[str, Any]]) -> dict[str, Any]:
    """Produce a safe, non-activated rule proposal for one real scholarship."""
    if not isinstance(scholarship, dict) or not _nonblank(scholarship.get("id")):
        raise RequirementReviewError("Scholarship needs an ID")
    if not isinstance(review, dict) or not isinstance(sources, list):
        raise RequirementReviewError("Invalid review or source registry")
    source_entries = [s for s in sources if isinstance(s, dict)]
    _check_unique(source_entries, "id", "source")
    # A registered source is not necessarily a verified official source:
    # a human reviewer must verify its content and evidence locator.
    ids = {s["id"] for s in source_entries}
    allowed = set(scholarship.get("source_ids") or [])
    claims = review.get("requirements", [])
    if not isinstance(claims, list):
        raise RequirementReviewError("requirements must be a list")
    leaves: list[dict[str, Any]] = []
    rules = [_normalize_claim(x, ids & allowed, f"requirements[{i}]", leaves)
             for i, x in enumerate(claims)]
    _check_unique(leaves, "id", "requirement")
    finding_links = reconcile_research_findings(review, leaves)
    if any(not _nonblank(review.get(k)) for k in ("application_cycle", "reviewer_signoff")):
        raise RequirementReviewError("Application cycle and reviewer signoff required")
    outstanding = review.get("unresolved_mandatory_requirements")
    if not isinstance(outstanding, list) or any(not _nonblank(x) for x in outstanding):
        raise RequirementReviewError("Explicit unresolved_mandatory_requirements list required")
    attestations = (
        "mandatory_requirements_exhaustive", "exceptions_reviewed",
        "programme_routes_reviewed", "cycle_evidence_reviewed",
    )
    # Signoffs alone cannot satisfy the metadata Evidence Gate. Evaluate the
    # exact normalized proposal against the same source-evidence validator
    # used by the real evaluation service. This validates metadata only and
    # never claims that an external official page has been rechecked.
    evidence_audit = audit_target_evidence({
        "id": scholarship["id"],
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": rules,
    }, sources)
    evidence_issues = list(evidence_audit.get("issues", []))
    complete = (
        all(review.get(k) is True for k in attestations)
        and not outstanding
        and not any(link["eligibility_blocking"] for link in finding_links)
        and bool(leaves)
        and evidence_audit["evidence_status"] == "ready"
    )
    return {
        "scholarship_id": scholarship["id"],
        "application_cycle": review["application_cycle"],
        "status": "ready_for_human_release_review" if complete else "incomplete_review",
        "proposed_eligibility_rules": rules,
        "source_trace": leaves,
        "finding_links": finding_links,
        "unreconciled_finding_count": sum(link["pending_human_review"] for link in finding_links),
        "eligibility_blocking_finding_count": sum(link["eligibility_blocking"] for link in finding_links),
        "evidence_gate_status": evidence_audit["evidence_status"],
        "evidence_metadata_issues": evidence_issues,
        "source_content_reverified_in_this_run": False,
        "unresolved_mandatory_requirements": outstanding,
        "missing_attestations": [k for k in attestations if review.get(k) is not True],
        "reviewer_signoff": review["reviewer_signoff"],
        # NEVER mutate a live catalog/activate a scholarship based on this report.
        "catalog_mutated": False,
        "eligibility_automation_activated": False,
    }


def normalize_all(scholarships: list[dict[str, Any]], sources: list[dict[str, Any]],
                  reviews: dict[str, Any]) -> dict[str, Any]:
    """Include every catalog record, even when no review or expired."""
    if not isinstance(scholarships, list) or not isinstance(reviews, dict):
        raise RequirementReviewError("Expected scholarship list and review mapping")
    _check_unique(scholarships, "id", "scholarship")
    unknown_review_ids = set(reviews) - {s["id"] for s in scholarships}
    if unknown_review_ids:
        raise RequirementReviewError(f"Reviews for unknown scholarship IDs: {sorted(unknown_review_ids)}")
    results = []
    for scholarship in scholarships:
        sid = scholarship["id"]
        if sid not in reviews:
            results.append({"scholarship_id": sid, "status": "not_reviewed",
                            "proposed_eligibility_rules": [], "catalog_mutated": False,
                            "eligibility_automation_activated": False})
        else:
            results.append(normalize_review(scholarship, reviews[sid], sources))
    return {"catalog_count": len(results), "status_counts": dict(Counter(x["status"] for x in results)),
            "scholarships": results, "live_catalog_mutated": False}
