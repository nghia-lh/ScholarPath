
"""Evidence metadata audit for documented ScholarPath requirements.

This module never evaluates applicant eligibility. It checks whether a
complete, reviewed rule tree can safely be passed to SWI-Prolog. It does
not independently verify the content of an external source website.
Deadline and live application availability are outside this audit.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse


GROUP_OPERATORS = {"all", "any"}
ATOMIC_OPERATORS = {
    "minimum",
    "maximum",
    "equals",
    "one_of",
}


def _valid_source_url(value: Any) -> bool:
    """Require a structurally valid HTTPS URL without embedded credentials."""
    if not isinstance(value, str) or not value:
        return False

    try:
        parsed = urlparse(value)

        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
            and not any(char.isspace() for char in value)
        )
    except ValueError:
        return False


def audit_target_evidence(
    target: dict[str, Any],
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assess rule evidence metadata; never decide student eligibility.

    Statuses:
      * incomplete: requirements have not been certified complete/ready,
        or the rule tree is missing;
      * needs_review: purportedly complete rule tree contains bad evidence;
      * ready: all required metadata checks pass.

    "ready" is a metadata status, not independent external verification.
    """

    issues: list[str] = []
    reviewed_rules = 0
    total_rules = 0

    verification = target.get("verification", {})

    if not isinstance(verification, dict):
        verification = {}

    complete = (
        verification.get("requirements_complete") is True
        and verification.get("eligibility_automation_ready") is True
    )

    rules = target.get("eligibility_rules", [])

    registry: dict[str, dict[str, Any]] = {}
    duplicates: set[str] = set()

    for source in sources:
        if not isinstance(source, dict):
            continue

        source_id = source.get("id")

        if not isinstance(source_id, str) or not source_id.strip():
            continue

        if source_id in registry:
            duplicates.add(source_id)
        else:
            registry[source_id] = source

    for source_id in duplicates:
        registry.pop(source_id, None)

    # Catalog scholarships have explicit source ownership. Synthetic rule
    # fixtures and legacy non-catalog trees remain metadata-only; actual
    # published award records must use their own reviewed official sources.
    catalog_award = "official_scholarship_url" in target or "official_scholarship_source_id" in target
    owned_sources = target.get("source_ids")
    if catalog_award and (not isinstance(owned_sources, list)
                          or not owned_sources
                          or any(not isinstance(v, str) or not v.strip() for v in owned_sources)):
        issues.append("Catalog scholarship has no valid owned source registry")
        owned_sources = []

    def check_rule(rule: Any, path: str) -> None:
        nonlocal reviewed_rules, total_rules

        if not isinstance(rule, dict):
            issues.append(f"{path}: invalid rule object")
            return

        operator = rule.get("operator")

        if not isinstance(operator, str):
            issues.append(f"{path}: unsupported operator")
            return

        if not isinstance(operator, str):
            issues.append(
                f"{path}: unsupported operator type"
            )
            return

        if operator == "conditional":
            if not isinstance(rule.get("condition"), dict) or not isinstance(rule.get("rule"), dict):
                issues.append(f"{path}: conditional requires condition and rule objects")
                return
            check_rule(rule["condition"], f"{path}.condition")
            check_rule(rule["rule"], f"{path}.rule")
            return

        if operator == "not":
            if not isinstance(rule.get("rule"), dict):
                issues.append(
                    f"{path}: not requires one child rule"
                )
                return

            check_rule(
                rule["rule"],
                f"{path}.rule",
            )
            return

        if operator == "at_least":
            children = rule.get("rules")
            count = rule.get("count")

            if (
                not isinstance(children, list) or not children
                or isinstance(count, bool)
                or not isinstance(count, int)
                or not 1 <= count <= len(children)
            ):
                issues.append(
                    f"{path}: invalid at_least count or children"
                )
                return

            for index, child in enumerate(children):
                check_rule(
                    child,
                    f"{path}.{index}",
                )

            return

        if operator in GROUP_OPERATORS:
            children = rule.get("rules")

            if not isinstance(children, list) or not children:
                issues.append(f"{path}: empty logical group")
                return

            for index, child in enumerate(children):
                check_rule(child, f"{path}.{index}")

            return

        if operator not in ATOMIC_OPERATORS:
            issues.append(f"{path}: unsupported operator")
            return

        total_rules += 1
        valid = True

        if rule.get("verified") is not True:
            issues.append(f"{path}: unverified rule")
            valid = False

        if rule.get("evidence_reviewed") is not True:
            issues.append(f"{path}: evidence not reviewed")
            valid = False

        excerpt = rule.get("evidence_excerpt")

        if not isinstance(excerpt, str) or not excerpt.strip():
            issues.append(f"{path}: missing evidence excerpt")
            valid = False

        source_ids = rule.get("source_ids")

        if not isinstance(source_ids, list) or not source_ids:
            issues.append(f"{path}: missing source IDs")
            valid = False
        else:
            seen: set[str] = set()

            for source_id in source_ids:
                if not isinstance(source_id, str) or not source_id.strip():
                    issues.append(f"{path}: invalid source ID")
                    valid = False
                    continue

                if source_id in seen:
                    issues.append(
                        f"{path}: duplicate rule source ID {source_id}"
                    )
                    valid = False
                    continue

                seen.add(source_id)
                source = registry.get(source_id)

                if source is None:
                    issues.append(
                        f"{path}: missing or duplicate source {source_id}"
                    )
                    valid = False
                    continue

                if catalog_award:
                    if source_id not in owned_sources:
                        issues.append(f"{path}: rule source is not owned by this scholarship: {source_id}")
                        valid = False
                    if (source.get("status") not in {"official_source_reviewed", "official_cycle_specific_evidence_reviewed", "cycle_specific_document_reviewed"}
                            or not isinstance(source.get("source_type"), str)
                            or not source["source_type"].startswith("official_")):
                        issues.append(f"{path}: source is not a reviewed official policy: {source_id}")
                        valid = False
                    if (source.get("scholarship_id") not in (None, target.get("id"))
                            or source.get("program_id") is not None
                            or (target.get("country") and source.get("country") != target["country"])):
                        issues.append(f"{path}: source ownership or country mismatch: {source_id}")
                        valid = False

                if not _valid_source_url(source.get("url")):
                    issues.append(
                        f"{path}: invalid source URL {source_id}"
                    )
                    valid = False

        if valid:
            reviewed_rules += 1

    if not isinstance(rules, list) or not rules:
        issues.append("Target has no eligibility rules")
        complete = False
    else:
        for index, rule in enumerate(rules):
            check_rule(rule, f"rule.{index}")

    if not complete:
        status = "incomplete"

        issues.insert(
            0,
            "The complete eligibility requirements have not been verified.",
        )
    elif issues:
        status = "needs_review"
    else:
        status = "ready"

    return {
        "target_id": target.get("id"),
        "evidence_status": status,
        "requirements_complete": complete,
        "total_atomic_rules": total_rules,
        "reviewed_atomic_rules": reviewed_rules,
        "issues": issues,
        "evaluation_scope": "documented_requirements",
        "availability_checked": False,
    }
