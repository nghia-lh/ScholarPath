
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .source_evidence import audit_target_evidence
from .qualification_dates import validate_test_date_window
from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
    source_ids_for_target,
)


SUPPORTED_OPERATORS = {
    "minimum",
    "maximum",
    "equals",
    "one_of",
}

GROUP_OPERATORS = {"all", "any"}


def valid_source_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False

    if not value or any(
        char.isspace() for char in value
    ):
        return False

    try:
        parsed = urlparse(value)

        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
        )

    except ValueError:
        return False


def source_identifier(
    source: dict[str, Any],
) -> str | None:
    value = source.get("id")

    if isinstance(value, str) and value.strip():
        return value

    return None


def collect_rule_errors(
    rule: Any,
    source_ids: set[str],
    path: str,
) -> list[str]:
    """
    Recursively validate rule structure and source IDs.

    Structural validation does not prove that a source
    supports a factual scholarship requirement.
    """

    errors: list[str] = []

    if not isinstance(rule, dict):
        return [
            f"{path}: rule must be an object"
        ]

    operator = rule.get("operator")

    if not isinstance(operator, str):
        return [
            f"{path}: unsupported operator type"
        ]

    if operator == "not":
        if not isinstance(rule.get("rule"), dict):
            return [
                f"{path}: not requires one child rule"
            ]

        return collect_rule_errors(
            rule["rule"],
            source_ids,
            f"{path}.rule",
        )

    if operator == "at_least":
        children = rule.get("rules")
        count = rule.get("count")

        if (
            not isinstance(children, list) or not children
            or isinstance(count, bool)
            or not isinstance(count, int)
            or not 1 <= count <= len(children)
        ):
            return [
                f"{path}: invalid at_least count or children"
            ]

        for index, child in enumerate(children):
            errors.extend(
                collect_rule_errors(
                    child,
                    source_ids,
                    f"{path}.rules[{index}]",
                )
            )

        return errors

    if operator in GROUP_OPERATORS:
        children = rule.get("rules")

        if (
            not isinstance(children, list)
            or not children
        ):
            return [
                f"{path}: rule group must have children"
            ]

        for index, child in enumerate(children):
            errors.extend(
                collect_rule_errors(
                    child,
                    source_ids,
                    f"{path}.rules[{index}]",
                )
            )

        return errors

    if operator not in SUPPORTED_OPERATORS:
        errors.append(
            f"{path}: unsupported operator {operator!r}"
        )

    field = rule.get("field")

    if (
        not isinstance(field, str)
        or not field.strip()
    ):
        errors.append(
            f"{path}: missing rule field"
        )

    # Optional certificate-date constraints require a valid,
    # explicitly specified date window, never an assumed expiry.
    if field in {"language_certificates", "academic_tests"}:
        try:
            validate_test_date_window(rule)
        except ValueError as exc:
            errors.append(f"{path}: {exc}")
    elif any(rule.get(key) is not None for key in (
        "test_date_not_before", "test_date_not_after",
    )):
        errors.append(f"{path}: test-date bounds require a certificate rule")

    if rule.get("verified") is not True:
        errors.append(
            f"{path}: rule is not marked verified"
        )

    references = rule.get("source_ids")

    if (
        not isinstance(references, list)
        or not references
    ):
        errors.append(
            f"{path}: rule has no evidence references"
        )
        return errors

    for reference in references:
        if (
            not isinstance(reference, str)
            or not reference.strip()
        ):
            errors.append(
                f"{path}: invalid source ID"
            )

        elif reference not in source_ids:
            errors.append(
                f"{path}: unknown source ID {reference!r}"
            )

    return errors


def validate_knowledge_base(
    programs: list[dict[str, Any]] | None = None,
    scholarships: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Validate the recorded verified catalog.

    No data is modified.
    No applicant eligibility is evaluated.

    For automation-ready records, apply the same
    evidence metadata policy as the evaluation service.
    """

    if programs is None:
        programs = get_verified_programs()

    if scholarships is None:
        scholarships = get_verified_scholarships()

    if sources is None:
        sources = get_verified_sources()

    errors: list[str] = []
    warnings: list[str] = []

    # ======================================================
    # 1. SOURCE REGISTRY
    # ======================================================

    known_source_ids: set[str] = set()

    for index, source in enumerate(sources):
        path = f"sources[{index}]"

        if not isinstance(source, dict):
            errors.append(
                f"{path}: source must be an object"
            )
            continue

        source_id = source_identifier(source)

        if source_id is None:
            errors.append(
                f"{path}: missing canonical source id"
            )
            continue

        if source_id in known_source_ids:
            errors.append(
                f"{path}: duplicate source ID {source_id!r}"
            )

        known_source_ids.add(source_id)

        if not valid_source_url(
            source.get("url")
        ):
            errors.append(
                f"{path}: source URL must be a valid HTTPS URL"
            )

        if not source.get("source_type"):
            errors.append(
                f"{path}: missing source_type"
            )

    # ======================================================
    # 2. PROGRAMS AND SCHOLARSHIPS
    # ======================================================

    known_target_ids: set[str] = set()

    for catalog_name, records in (
        ("programs", programs),
        ("scholarships", scholarships),
    ):
        for index, record in enumerate(records):
            path = f"{catalog_name}[{index}]"

            if not isinstance(record, dict):
                errors.append(
                    f"{path}: record must be an object"
                )
                continue

            target_id = record.get("id")

            if (
                not isinstance(target_id, str)
                or not target_id.strip()
            ):
                errors.append(
                    f"{path}: missing target id"
                )
                continue

            if target_id in known_target_ids:
                errors.append(
                    f"{path}: duplicate target ID {target_id!r}"
                )

            known_target_ids.add(target_id)

            # ----------------------------------------------
            # Direct source references
            # ----------------------------------------------

            direct_sources = source_ids_for_target(
                record
            )

            if not direct_sources:
                warnings.append(
                    f"{path}: no direct source references"
                )

            for reference in direct_sources:
                if reference not in known_source_ids:
                    errors.append(
                        f"{path}: unknown source ID {reference!r}"
                    )

            # ----------------------------------------------
            # Verification metadata
            # ----------------------------------------------

            verification = record.get(
                "verification",
                {},
            )

            if not isinstance(verification, dict):
                errors.append(
                    f"{path}: verification must be an object"
                )
                continue

            ready = (
                verification.get(
                    "eligibility_automation_ready"
                ) is True
            )

            complete = (
                verification.get(
                    "requirements_complete"
                ) is True
            )

            # ----------------------------------------------
            # Rule structure
            # ----------------------------------------------

            rules = record.get(
                "eligibility_rules",
                [],
            )

            if not isinstance(rules, list):
                errors.append(
                    f"{path}: eligibility_rules must be a list"
                )
                continue

            for rule_index, rule in enumerate(rules):
                errors.extend(
                    collect_rule_errors(
                        rule,
                        known_source_ids,
                        (
                            f"{path}.eligibility_rules"
                            f"[{rule_index}]"
                        ),
                    )
                )

            # ----------------------------------------------
            # Readiness consistency
            # ----------------------------------------------

            if ready and not complete:
                errors.append(
                    f"{path}: automation ready but "
                    "requirements_complete is not true"
                )

            if ready and not rules:
                errors.append(
                    f"{path}: automation ready without rules"
                )

            # ----------------------------------------------
            # Evidence Gate consistency
            # ----------------------------------------------

            # Do not duplicate the evidence validation
            # logic inside this file.
            #
            # Reuse the same policy used by the
            # Verified Evaluation Service.
            #
            # This only audits metadata; SWI-Prolog
            # remains responsible for eligibility.

            if ready and complete and rules:
                audit = audit_target_evidence(
                    record,
                    sources,
                )

                if audit["evidence_status"] != "ready":
                    for issue in audit["issues"]:
                        errors.append(
                            f"{path}: evidence not ready: {issue}"
                        )

            if not ready:
                warnings.append(
                    f"{path}: automated eligibility unavailable"
                )

            # ----------------------------------------------
            # Multinational scope warning
            # ----------------------------------------------

            if (
                catalog_name == "scholarships"
                and "multiple countries" in [
                    str(country).casefold()
                    for country in record.get(
                        "countries",
                        [],
                    )
                ]
            ):
                warnings.append(
                    f"{path}: multinational geographic "
                    "scope requires programme-specific checks"
                )

    # ======================================================
    # 3. VALIDATION RESULT
    # ======================================================

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "programs": len(programs),
            "scholarships": len(scholarships),
            "sources": len(sources),
            "errors": len(errors),
            "warnings": len(warnings),
        },
    }


def main() -> None:
    import json
    import sys

    result = validate_knowledge_base()

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )

    if not result["valid"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
