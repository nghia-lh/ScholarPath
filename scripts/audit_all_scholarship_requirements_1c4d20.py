"""1C.4d.20: Read-only, full-catalog requirement evidence gap matrix.

This is a REVIEW / RELEASE SAFETY audit, NOT an eligibility engine.
It never interprets applicant profiles, converts GPA, creates rules from prose,
or changes Prolog or the verified knowledge base. Only SWI-Prolog can decide
eligibility from reviewed and released rules.

Run:
    python3 scripts/audit_all_scholarship_requirements_1c4d20.py --dry-run
    python3 scripts/audit_all_scholarship_requirements_1c4d20.py --apply

--apply only writes reports/eligibility_gap_matrix_1c4d20.json (idempotent).
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "reports" / "eligibility_gap_matrix_1c4d20.json"
SIGNOFFS = (
    "mandatory_requirements_exhaustive",
    "exceptions_reviewed",
    "programme_routes_reviewed",
    "cycle_evidence_reviewed",
)
# These families are a review checklist, NOT requirements automatically imposed
# on any individual award. The absence of evidence is NOT "not applicable".
CHECKLIST = (
    "nationality_or_residency", "degree_and_study_mode", "academic_grade",
    "subject_grade", "language_qualification", "standardized_or_subject_test",
    "experience", "research_qualification", "admission_or_offer",
    "eligible_programme_or_route", "documents", "exceptions",
    "application_cycle", "funding_components", "other_mandatory",
)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _unique_ids(rows: list[dict[str, Any]], label: str) -> set[str]:
    if not isinstance(rows, list) or any(not isinstance(x, dict) for x in rows):
        raise ValueError(f"{label} must be a list of objects")
    ids = [r.get("id") for r in rows]
    if any(not isinstance(i, str) or not i.strip() for i in ids):
        raise ValueError(f"{label} includes an empty/invalid ID")
    if len(ids) != len(set(ids)):
        raise ValueError(f"{label} includes duplicate IDs")
    return set(ids)


def _valid_source_ids(value: Any, registered: set[str], owned: set[str]) -> bool:
    return (isinstance(value, list) and bool(value) and
            all(isinstance(s, str) and s in registered and s in owned for s in value)
            and len(value) == len(set(value)))


def _finding_family(finding: dict[str, Any]) -> str | None:
    """Only explicit structured family tags are categorized; never NLP-guess."""
    family = finding.get("family")
    return family if isinstance(family, str) and family in CHECKLIST else None



def _walk_atomic_claims(node: dict[str, Any], path: str,
                        problems: list[str]):
    """Walk the exact review tree shape; groups are never treated as leaves.

    This is a structural/evidence audit only, not a rule evaluator. A malformed
    group is marked problematic instead of silently treating it as no rule.
    """
    if not isinstance(node, dict):
        problems.append(f"{path}_invalid_node")
        return
    operator = node.get("operator")
    if operator in ("all", "any", "at_least"):
        children = node.get("rules")
        if not isinstance(children, list) or not children:
            problems.append(f"{path}_invalid_group_children")
            return
        if operator == "at_least":
            count = node.get("count")
            if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= len(children):
                problems.append(f"{path}_invalid_at_least_count")
        for i, child in enumerate(children):
            yield from _walk_atomic_claims(child, f"{path}.rules[{i}]", problems)
        return
    if operator == "not":
        child = node.get("rule")
        if not isinstance(child, dict):
            problems.append(f"{path}_invalid_not_rule")
            return
        yield from _walk_atomic_claims(child, f"{path}.rule", problems)
        return
    if operator == "conditional":
        for branch in ("condition", "rule"):
            child = node.get(branch)
            if not isinstance(child, dict):
                problems.append(f"{path}_invalid_conditional_{branch}")
            else:
                yield from _walk_atomic_claims(child, f"{path}.{branch}", problems)
        return
    if operator not in ("minimum", "maximum", "equals", "one_of"):
        problems.append(f"{path}_unknown_operator")
        return
    yield path, node


def build_matrix(
    scholarships: list[dict[str, Any]], sources: list[dict[str, Any]],
    reviews: dict[str, Any], gpa_rules: list[dict[str, Any]],
) -> dict[str, Any]:
    ids = _unique_ids(scholarships, "scholarships")
    source_registry = _unique_ids(sources, "sources")
    if not isinstance(reviews, dict):
        raise ValueError("reviews must be an ID-to-review mapping")
    if not isinstance(gpa_rules, list) or any(not isinstance(x, dict) for x in gpa_rules):
        raise ValueError("gpa_rules must be a list of objects")
    orphans = sorted(set(reviews) - ids)
    if orphans:
        raise ValueError(f"orphan review IDs: {orphans}")
    gpa_orphans = sorted({r.get('scholarship_id') for r in gpa_rules
                          if r.get('scholarship_id') not in ids}, key=str)
    if gpa_orphans:
        raise ValueError(f"orphan GPA reference IDs: {gpa_orphans}")

    rows = []
    for scholarship in scholarships:
        sid = scholarship["id"]
        owned_raw = scholarship.get("source_ids", [])
        owned = set(owned_raw) if isinstance(owned_raw, list) and all(
            isinstance(x, str) for x in owned_raw) else set()
        problems: list[str] = []
        if not _valid_source_ids(owned_raw, source_registry, owned):
            problems.append("catalog_sources_missing_or_invalid")
        review = reviews.get(sid)
        if review is not None and not isinstance(review, dict):
            raise ValueError(f"{sid}: review must be an object")
        review = review or {}
        claims = review.get("requirements", [])
        findings = review.get("research_findings", [])
        unresolved = review.get("unresolved_mandatory_requirements", [])
        if not isinstance(claims, list) or any(not isinstance(x, dict) for x in claims):
            raise ValueError(f"{sid}: requirements must be a list of objects")
        if not isinstance(findings, list) or any(not isinstance(x, dict) for x in findings):
            raise ValueError(f"{sid}: research_findings must be a list of objects")
        if not isinstance(unresolved, list) or any(not isinstance(x, str) for x in unresolved):
            raise ValueError(f"{sid}: unresolved_mandatory_requirements must be strings")
        category = {c: {"reviewed_rule_claims": 0, "unmapped_findings": 0,
                        "assessment": "not_assessed"} for c in CHECKLIST}
        claim_ids: set[str] = set()
        claim_list = []
        for i, root_claim in enumerate(claims):
            for path, claim in _walk_atomic_claims(root_claim, f"requirement[{i}]", problems):
                cid = claim.get("id")
                if not isinstance(cid, str) or not cid.strip() or cid in claim_ids:
                    problems.append(f"{path}_missing_or_duplicate_id")
                else:
                    claim_ids.add(cid)
                family = claim.get("family")
                if family not in CHECKLIST:
                    problems.append(f"{path}_unknown_family")
                else:
                    category[family]["reviewed_rule_claims"] += 1
                source_ok = _valid_source_ids(claim.get("source_ids"), source_registry, owned)
                evidence_ok = (claim.get("evidence_reviewed") is True and
                               isinstance(claim.get("evidence_locator"), str) and
                               bool(claim["evidence_locator"].strip()))
                if not source_ok or not evidence_ok:
                    problems.append(f"{path}_unverified_source_or_evidence")
                claim_list.append({"id": cid, "family": family,
                                   "kind": claim.get("kind"),
                                   "path": path,
                                   "source_trace_valid": source_ok and evidence_ok})
                if claim.get("kind") != "mandatory":
                    problems.append(f"{path}_not_mandatory")
        unmapped = []
        for i, finding in enumerate(findings):
            mapping = finding.get("mapping_status")
            # Only rules in review.requirements can be considered staged.
            # A narrative with mapping_status alone is NOT a compiled rule.
            if mapping not in ("mapped_to_reviewed_rule", "fully_mapped"):
                fam = _finding_family(finding)
                if fam:
                    category[fam]["unmapped_findings"] += 1
                source_ok = _valid_source_ids(finding.get("source_ids"), source_registry, owned)
                if not source_ok:
                    problems.append(f"finding[{i}]_source_unverified")
                unmapped.append({"index": i, "kind": finding.get("kind"),
                                 "family": fam, "mapping_status": mapping,
                                 "source_trace_valid": source_ok})
        for cat in category.values():
            if cat["reviewed_rule_claims"] and cat["unmapped_findings"]:
                cat["assessment"] = "partially_structured_needs_review"
            elif cat["reviewed_rule_claims"]:
                cat["assessment"] = "has_reviewed_claim_not_released"
            elif cat["unmapped_findings"]:
                cat["assessment"] = "finding_pending_mapping"
            # "not_assessed" intentionally does NOT mean "not required".
        flags = scholarship.get("verification", {})
        flags = flags if isinstance(flags, dict) else {}
        complete = (sid in reviews and bool(claim_list)
                    and all(review.get(k) is True for k in SIGNOFFS)
                    and not unresolved and not problems and not unmapped)
        # This is NOT a release decision even if complete.
        rows.append({
            "scholarship_id": sid,
            "application_cycle": review.get("application_cycle"),
            "review_exists": sid in reviews,
            "reviewed_claim_count": len(claim_list),
            "claims": claim_list,
            "unmapped_finding_count": len(unmapped),
            "unmapped_findings": unmapped,
            "unresolved_mandatory_requirements": unresolved,
            "missing_signoffs": [k for k in SIGNOFFS if review.get(k) is not True],
            "gpa_reference_rules": [r.get("rule_id") for r in gpa_rules
                                     if r.get("scholarship_id") == sid],
            "criterion_checklist": category,
            "audit_problems": sorted(set(problems)),
            "candidate_for_additional_release_review": complete,
            "catalog_automation_ready": flags.get("eligibility_automation_ready") is True,
            "eligibility_decision": "not_evaluated_by_audit",
        })
    # Every criterion is accounted for on all catalog IDs. Presence of a
    # staged rule proves neither exhaustive coverage nor non-applicability.
    family_coverage = {
        family: {
            "total_scanned": len(rows),
            "with_staged_atomic_claims": sum(
                row["criterion_checklist"][family]["reviewed_rule_claims"] > 0
                for row in rows
            ),
            "unresolved_or_not_fully_reviewed": sum(
                row["criterion_checklist"][family]["assessment"] != "verified_complete"
                for row in rows
            ),
            "verified_complete": 0,
        }
        for family in CHECKLIST
    }
    return {
        "audit_version": "1C.4d.20",
        "scope": "all_catalog_records_read_only_no_student_eligibility_inference",
        "scholarship_count": len(rows),
        "source_count": len(sources),
        "review_count": sum(x["review_exists"] for x in rows),
        "total_reviewed_claims": sum(x["reviewed_claim_count"] for x in rows),
        "total_unmapped_findings": sum(x["unmapped_finding_count"] for x in rows),
        "candidate_release_review_count": sum(x["candidate_for_additional_release_review"] for x in rows),
        "catalog_automation_ready_count": sum(x["catalog_automation_ready"] for x in rows),
        "audit_problem_count": sum(len(x["audit_problems"]) for x in rows),
        "criterion_family_coverage": family_coverage,
        "rows": rows,
        "knowledge_base_modified": False,
        "prolog_eligibility_executed": False,
    }


def run(root: Path = ROOT) -> dict[str, Any]:
    return build_matrix(
        read_json(root / "data/verified/scholarships.json"),
        read_json(root / "data/verified/sources.json"),
        read_json(root / "reports/requirement_reviews.json"),
        read_json(root / "data/verified/gpa_reference_rules.json"),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    result = run()
    content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.apply:
        DEFAULT_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_OUTPUT.write_text(content, encoding="utf-8")
        print(f"Report written: {DEFAULT_OUTPUT}")
    else:
        print(content)


if __name__ == "__main__":
    main()
