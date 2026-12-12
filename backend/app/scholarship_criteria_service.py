"""Catalog-wide, fail-closed criterion applicability for ScholarPath.

This is a source/review *index*, never an eligibility evaluator. It neither
creates criteria from prose nor skips a criterion merely because no evidence
was found. Actual candidate eligibility remains solely with SWI-Prolog.
"""
from __future__ import annotations

from typing import Any

from .requirement_normalizer import SUPPORTED_FAMILIES

FAMILIES = tuple(sorted(SUPPORTED_FAMILIES))

# Explicit schema mapping, NOT free-text interpretation. Unknown keys remain
# unclassified rather than being silently assigned a meaning.
OBSERVATION_FAMILIES = {
    "age": "age_or_graduation_date",
    "education": "degree_and_study_mode",
    "degree": "degree_and_study_mode",
    "nationality": "nationality_or_residency",
    "academic": "academic_grade",
    "gpa": "academic_grade",
    "gre": "other_mandatory",
    "examination": "other_mandatory",
    "documents": "documents",
    "research": "research_qualification",
    "work_experience": "experience",
    "experience": "experience",
    "programme_scope": "eligible_programme_or_route",
    "application_route": "eligible_programme_or_route",
    "application_window": "application_cycle",
    "funding": "funding_components",
    "commitment": "other_mandatory",
    "scholarship_selection": "other_mandatory",
}


class CriterionCoverageError(ValueError):
    """Malformed catalog/review/evidence references: fail closed."""


def _index(rows: list[dict], label: str) -> dict[str, dict]:
    if not isinstance(rows, list):
        raise CriterionCoverageError(f"{label} must be a list")
    result = {}
    for row in rows:
        sid = row.get("id") if isinstance(row, dict) else None
        if not isinstance(sid, str) or not sid.strip() or sid in result:
            raise CriterionCoverageError(f"Missing/duplicate {label} ID")
        result[sid] = row
    return result


def _sources_owned(ids: Any, scholarship: dict, registry: dict, location: str) -> list[str]:
    if not isinstance(ids, list) or not ids or len(ids) != len(set(ids)):
        raise CriterionCoverageError(f"{location}: invalid source IDs")
    if any(not isinstance(s, str) or s not in registry or s not in (scholarship.get("source_ids") or []) for s in ids):
        raise CriterionCoverageError(f"{location}: unowned/unregistered source")
    return list(ids)


def _classify(kind: str) -> str:
    if kind in {"optional_competitive", "competitive"}:
        return "competitive"
    if kind in {"post_award", "informational", "no_citizenship_exclusion_listed"}:
        return "informational_not_an_exemption"
    return "requirement_observation"


def _claim_leaves(node: dict, sid: str, path: str = "requirements") -> list[dict]:
    """Index leaves of validated review trees; never infer eligibility in Python.

    Conditional guards are separate reviewed atomic claims, not a blanket
    eligibility requirement. Any malformed nesting fails closed across catalog.
    """
    if not isinstance(node, dict):
        raise CriterionCoverageError(f"Malformed structured claim: {sid} {path}")
    op = node.get("operator")
    if op == "conditional":
        if not isinstance(node.get("condition"), dict) or not isinstance(node.get("rule"), dict):
            raise CriterionCoverageError(f"Malformed conditional: {sid} {path}")
        return (_claim_leaves(node["condition"], sid, f"{path}.condition")
                + _claim_leaves(node["rule"], sid, f"{path}.rule"))
    if op == "not":
        if not isinstance(node.get("rule"), dict):
            raise CriterionCoverageError(f"Malformed negation: {sid} {path}")
        return _claim_leaves(node["rule"], sid, f"{path}.rule")
    if op in {"all", "any", "at_least"}:
        children = node.get("rules")
        if not isinstance(children, list) or not children:
            raise CriterionCoverageError(f"Empty structured group: {sid} {path}")
        if op == "at_least":
            n = node.get("count")
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(children):
                raise CriterionCoverageError(f"Invalid at_least group: {sid} {path}")
        leaves: list[dict] = []
        for i, child in enumerate(children):
            leaves.extend(_claim_leaves(child, sid, f"{path}[{i}]"))
        return leaves
    if op not in {"minimum", "maximum", "equals", "one_of"}:
        raise CriterionCoverageError(f"Unsupported structured operator: {sid} {path}")
    return [node]


def build_criteria_matrix(
    catalog: list[dict], sources: list[dict], reviews: dict[str, dict],
    evidence_batches: tuple[dict, ...] = (),
    *,
    gpa_reference_rules: list[dict] | None = None,
) -> dict[str, Any]:
    """Return one row for every (scholarship, criterion family).

    States: structured_claim_unreleased, observed_needs_rule_review,
    unknown_not_verified. No `not_required` without explicit reviewed negative
    evidence AND cycle-completeness attestations (not present in current data).
    Importantly, this matrix never evaluates a student's profile.
    """
    awards = _index(catalog, "scholarship")
    registry = _index(sources, "source")
    if not isinstance(reviews, dict) or set(reviews) - set(awards):
        raise CriterionCoverageError("Orphan/invalid requirement review")
    # Cross-reference the EXISTING, independently reviewed GPA registry.
    # A conversion table is supporting evidence, NOT evidence that every
    # degree/programme under the scholarship requires GPA conversion.
    gpa_by_award: dict[str, list[dict]] = {sid: [] for sid in awards}
    seen_gpa_rules: set[str] = set()
    if gpa_reference_rules is not None:
        if not isinstance(gpa_reference_rules, list):
            raise CriterionCoverageError("GPA registry must be a list")
        seen_scope: set[tuple[str, str, str]] = set()
        for r in gpa_reference_rules:
            if not isinstance(r, dict):
                raise CriterionCoverageError("Malformed GPA reference")
            rid, sid = r.get("rule_id"), r.get("scholarship_id")
            if not isinstance(rid, str) or not rid.strip() or rid in seen_gpa_rules:
                raise CriterionCoverageError("Duplicate/missing GPA reference ID")
            seen_gpa_rules.add(rid)
            if sid not in awards:
                raise CriterionCoverageError("Orphan GPA reference")
            if r.get("verification_status") != "official_rule_reviewed":
                continue  # Never promote a draft to reviewed evidence.
            cycle, qualification = r.get("academic_cycle"), r.get("qualification_type")
            if not all(isinstance(v, str) and v.strip() for v in (cycle, qualification)):
                raise CriterionCoverageError("Reviewed GPA rule lacks cycle/qualification")
            scope = (sid, cycle, qualification)
            if scope in seen_scope:
                raise CriterionCoverageError("Ambiguous GPA references for same scope")
            seen_scope.add(scope)
            url = r.get("source_url")
            if not isinstance(url, str) or not url.startswith("https://"):
                raise CriterionCoverageError("Reviewed GPA reference lacks HTTPS source URL")
            # Registry URL is not itself proof the webpage still says this.
            gpa_by_award[sid].append({"rule_id": rid, "academic_cycle": cycle,
                                      "qualification_type": qualification,
                                      "source_url": url, "status": "reviewed_reference_not_eligibility"})

    batches = {}
    for batch in evidence_batches:
        if not isinstance(batch, dict) or not isinstance(batch.get("records"), list):
            raise CriterionCoverageError("Invalid evidence batch")
        for item in batch["records"]:
            sid = item.get("scholarship_id") if isinstance(item, dict) else None
            if sid not in awards:
                raise CriterionCoverageError("Orphan evidence batch scholarship")
            if item.get("eligibility_automation_ready") is True:
                raise CriterionCoverageError("Unexpected eligibility release in observation")
            if batch.get("schema_version") == "1C.4d.26" and batch.get("automatic_eligibility_released") is not False:
                raise CriterionCoverageError("Batch 26 must remain unreleased")
            batches.setdefault(sid, []).append(item)

    output = []
    for sid, award in awards.items():
        review = reviews.get(sid, {})
        if not isinstance(review, dict):
            raise CriterionCoverageError(f"Invalid review for {sid}")
        cells = {family: {"family": family, "status": "unknown_not_verified",
                          "structured_claim_ids": [], "observations": [],
                          "source_ids": []} for family in FAMILIES}
        # Reference information never changes criterion applicability status.
        cells["academic_grade"]["gpa_reference_support"] = list(gpa_by_award[sid])
        unclassified = []
        seen = set()
        seen_observations = set()

        for root_index, claim in enumerate(review.get("requirements", [])):
            for leaf in _claim_leaves(claim, sid, f"requirements[{root_index}]"):
                family = leaf.get("family")
                if family not in cells:
                    raise CriterionCoverageError(f"Unsupported structured family: {sid} {family}")
                reqid = leaf.get("id")
                if not isinstance(reqid, str) or not reqid.strip() or ("claim", reqid) in seen:
                    raise CriterionCoverageError(f"Duplicate/missing claim: {sid}")
                seen.add(("claim", reqid))
                owned = _sources_owned(leaf.get("source_ids"), award, registry, reqid)
                cell = cells[family]
                cell["structured_claim_ids"].append(reqid)
                cell["source_ids"].extend(owned)
                cell["status"] = "structured_claim_unreleased"

        observations = []
        for index, f in enumerate(review.get("research_findings", [])):
            if not isinstance(f, dict):
                raise CriterionCoverageError(f"Malformed finding: {sid}")
            observations.append((f.get("key") or f.get("family"), f.get("family"), f.get("kind", "unclassified"),
                                 f.get("statement"), f.get("source_ids"),
                                 f"review:{index}", f.get("mapping_status"),
                                 f.get("application_cycle") or review.get("application_cycle"),
                                 f.get("evidence_locator")))
        for record in batches.get(sid, []):
            registered = record.get("registered_source_id") or record.get("source_id")
            _sources_owned([registered], award, registry, f"batch:{sid}")
            scope = record.get("review_scope") or record.get("application_cycle")
            if not isinstance(scope, str) or not scope.strip():
                raise CriterionCoverageError(f"Batch missing scope: {sid}")
            for index, obs in enumerate(record.get("observations", [])):
                if not isinstance(obs, dict):
                    raise CriterionCoverageError(f"Invalid batch observation: {sid}")
                observations.append((obs.get("key") or obs.get("category"), obs.get("family"),
                                     obs.get("classification") or obs.get("kind", "unclassified"),
                                     obs.get("statement") or obs.get("fact"), [registered],
                                     f"batch:{scope}:{index}",
                                     obs.get("status") or obs.get("mapping_status"), scope,
                                     obs.get("evidence_locator")))

        for key, explicit_family, kind, statement, refs, location, mapping, cycle, locator in observations:
            if not isinstance(statement, str) or not statement.strip():
                raise CriterionCoverageError(f"Missing observation text: {sid} {location}")
            owned = _sources_owned(refs, award, registry, location)
            # Dedupe only identical observations within the SAME cycle/scope.
            # Equal wording in distinct cycles is not evidence duplication.
            scope_id = str(cycle) if cycle else (location.rsplit(":", 1)[0] if location.startswith("batch:") else "original_review")
            fingerprint = (scope_id, str(key), statement.strip(), tuple(sorted(owned)))
            if fingerprint in seen_observations:
                raise CriterionCoverageError(f"Duplicate evidence observation: {sid} {location}")
            seen_observations.add(fingerprint)
            family = explicit_family if explicit_family in cells else (key if key in cells else OBSERVATION_FAMILIES.get(key))
            observation = {"location": location, "classification": _classify(str(kind)),
                           "kind": kind, "key": key, "family": family, "source_ids": owned,
                           "mapping_status": mapping, "application_cycle": cycle,
                           "evidence_locator": locator}
            if family not in cells:
                unclassified.append(observation)
                continue
            cell = cells[family]
            cell["observations"].append(observation)
            cell["source_ids"].extend(owned)
            if cell["status"] == "unknown_not_verified":
                cell["status"] = "observed_needs_rule_review"
        for cell in cells.values():
            cell["source_ids"] = sorted(set(cell["source_ids"]))
        output.append({
            "scholarship_id": sid,
            "application_cycle": review.get("application_cycle"),
            "cycle_verified": review.get("cycle_evidence_reviewed") is True,
            "criteria": cells,
            "unclassified_observations": unclassified,
            "unclassified_count": len(unclassified),
            "criterion_review_complete": False,  # no coverage attestation exists yet
            "eligibility_automation_activated": False,
        })
    return {"catalog_count": len(output), "families": list(FAMILIES),
            "gpa_reference_registry_checked": gpa_reference_rules is not None,
            "gpa_reference_count": sum(len(x) for x in gpa_by_award.values()),
            "unclassified_total": sum(x["unclassified_count"] for x in output),
            "scholarships": output, "eligibility_decisions_made": 0,
            "notes": "Unknown means not verified, never not-required. Observations and structured claims are not released Prolog rules."}
