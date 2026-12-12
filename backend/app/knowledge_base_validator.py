
from __future__ import annotations

from typing import Any
from pathlib import Path
import json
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


def collect_official_scholarship_link_errors(
    record: dict[str, Any], source_lookup: dict[str, dict[str, Any]], path: str,
) -> list[str]:
    """Student-facing link must be the exact HTTPS URL of an owned official source.

    Structural source checks do not verify live HTTP reachability or all policy terms.
    """
    problems: list[str] = []
    source_id = record.get("official_scholarship_source_id")
    url = record.get("official_scholarship_url")
    scope = record.get("official_link_scope")
    if not isinstance(source_id, str) or not source_id:
        problems.append(f"{path}: missing official scholarship source ID")
    if not valid_source_url(url):
        problems.append(f"{path}: missing/invalid official scholarship HTTPS URL")
    if scope not in {"scholarship_page", "official_scheme_or_programme_page"}:
        problems.append(f"{path}: missing/invalid official scholarship link scope")
    if isinstance(source_id, str) and source_id:
        if source_id not in source_ids_for_target(record):
            problems.append(f"{path}: official scholarship source is not owned by record")
        entry = source_lookup.get(source_id)
        if not entry:
            problems.append(f"{path}: unknown official scholarship source")
        else:
            if url != entry.get("url"):
                problems.append(f"{path}: official scholarship URL disagrees with source registry")
            if not str(entry.get("source_type", "")).startswith("official_"):
                problems.append(f"{path}: scholarship link source is not marked official")
    return problems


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

    if operator == "conditional":
        condition, consequent = rule.get("condition"), rule.get("rule")
        if not isinstance(condition, dict) or not isinstance(consequent, dict):
            return [f"{path}: conditional requires condition and rule objects"]
        return (collect_rule_errors(condition, source_ids, f"{path}.condition")
                + collect_rule_errors(consequent, source_ids, f"{path}.rule"))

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


# Funding amounts and tuition coverage are NOT applicant eligibility rules.
# These checks validate attribution and schema only; they never infer funding
# from the provider/category name or allow Python to decide eligibility.
ALLOWED_FUNDING_CLASSES = {
    "tuition_plus_stipend", "tuition_and_health_cover", "government_multi_component",
    "partial_tuition", "full_tuition_only", "fixed_grant", "other_verified", "unknown",
}


def collect_funding_errors(record: dict[str, Any], known_source_ids: set[str], path: str) -> list[str]:
    details = record.get("funding_details")
    if details is None:
        return []  # Unreviewed funding is missing data, never an inferred zero award.
    issues: list[str] = []
    if not isinstance(details, dict):
        return [f"{path}.funding_details: must be an object"]
    if details.get("coverage_class") not in ALLOWED_FUNDING_CLASSES:
        issues.append(f"{path}.funding_details: unrecognized coverage_class")
    if not isinstance(details.get("policy_scope"), str) or not details["policy_scope"].strip():
        issues.append(f"{path}.funding_details: missing policy_scope")
    ref_ids = details.get("source_ids")
    target_sources = set(source_ids_for_target(record))
    if not isinstance(ref_ids, list) or not ref_ids:
        issues.append(f"{path}.funding_details: funding claims need source_ids")
    else:
        if len(ref_ids) != len(set(ref_ids)):
            issues.append(f"{path}.funding_details: duplicate source_ids")
        for source_id in ref_ids:
            if not isinstance(source_id, str) or source_id not in known_source_ids or source_id not in target_sources:
                issues.append(f"{path}.funding_details: unowned or unknown source {source_id!r}")
    tuition = details.get("tuition")
    if tuition is not None:
        if not isinstance(tuition, dict) or not isinstance(tuition.get("coverage"), str):
            issues.append(f"{path}.funding_details.tuition: missing coverage")
        else:
            percent = tuition.get("percent")
            if percent is not None and (isinstance(percent, bool) or not isinstance(percent, (int, float)) or not 0 <= percent <= 100):
                issues.append(f"{path}.funding_details.tuition: invalid percent")
            if tuition.get("coverage") == "full_waiver" and percent != 100:
                issues.append(f"{path}.funding_details.tuition: full waiver must have percent=100")
    # Some awards provide mutually exclusive funding offers (e.g. a 100% tuition
    # waiver OR a fixed annual tuition contribution). Never merge them into one
    # inferred value. Validate each option independently without choosing one.
    options = details.get("award_options")
    if options is not None:
        if not isinstance(options, list) or len(options) < 2:
            issues.append(f"{path}.funding_details.award_options: expected multiple alternatives")
        else:
            seen_options: set[str] = set()
            for option in options:
                if not isinstance(option, dict) or not isinstance(option.get("option_id"), str) or not option["option_id"]:
                    issues.append(f"{path}.funding_details.award_options: option_id required")
                    continue
                key = option["option_id"]
                if key in seen_options:
                    issues.append(f"{path}.funding_details.award_options: duplicate option_id {key!r}")
                seen_options.add(key)
                if ("tuition" in option) == ("fixed_tuition_contribution" in option):
                    issues.append(f"{path}.funding_details.award_options: each option needs exactly one funding mechanism")
                variant_tuition = option.get("tuition")
                if variant_tuition is not None:
                    if not isinstance(variant_tuition, dict) or not isinstance(variant_tuition.get("coverage"), str):
                        issues.append(f"{path}.funding_details.award_options: missing tuition coverage")
                    else:
                        pct = variant_tuition.get("percent")
                        if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 <= pct <= 100:
                            issues.append(f"{path}.funding_details.award_options: invalid tuition percent")
                        if variant_tuition["coverage"] == "full_waiver" and pct != 100:
                            issues.append(f"{path}.funding_details.award_options: full waiver must have percent=100")
                fixed = option.get("fixed_tuition_contribution")
                if fixed is not None:
                    if (not isinstance(fixed, dict)
                            or isinstance(fixed.get("amount"), bool)
                            or not isinstance(fixed.get("amount"), (int, float))
                            or fixed["amount"] <= 0
                            or not isinstance(fixed.get("currency"), str)
                            or len(fixed["currency"]) != 3
                            or fixed.get("frequency") not in {"annual", "monthly", "once"}):
                        issues.append(f"{path}.funding_details.award_options: invalid fixed contribution")
    if options is not None and details.get("tuition") is not None:
        issues.append(f"{path}.funding_details: award_options and unconditional tuition cannot coexist")
    stipend = details.get("stipend")
    if stipend is not None:
        if not isinstance(stipend, dict) or not stipend.get("currency") or stipend.get("frequency") not in {"monthly", "annual", "once"}:
            issues.append(f"{path}.funding_details.stipend: missing currency or frequency")
        else:
            rates = stipend.get("rates")
            if not isinstance(rates, list) or not rates:
                issues.append(f"{path}.funding_details.stipend: missing rates")
            else:
                seen = set()
                for rate in rates:
                    if not isinstance(rate, dict):
                        issues.append(f"{path}.funding_details.stipend: rate must be an object")
                        continue
                    amount = rate.get("amount")
                    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
                        issues.append(f"{path}.funding_details.stipend: invalid amount")
                    key = (rate.get("degree"), rate.get("citizenship"))
                    if key in seen:
                        issues.append(f"{path}.funding_details.stipend: duplicate degree/citizenship variant")
                    seen.add(key)
    return issues


def audit_all_scholarship_funding(scholarships: list[dict[str, Any]]) -> dict[str, Any]:
    """Structural funding coverage across *every* catalog scholarship.

    A documented component is NOT evidence that all award benefits, cycles,
    renewal conditions, or exclusions have been completely checked. Missing
    funding details are unresolved, never proof that funding is absent.
    This audit does not inspect source page content and does not grant eligibility.
    """
    by_id: dict[str, str] = {}
    for record in scholarships:
        if not isinstance(record, dict):
            continue
        sid = record.get("id")
        if isinstance(sid, str) and sid:
            by_id[sid] = (
                "documented_components_not_exhaustive"
                if record.get("funding_details") is not None
                else "unresolved_no_structured_terms"
            )
    return {
        "total_scanned": len(scholarships),
        "documented_components": sum(v == "documented_components_not_exhaustive" for v in by_id.values()),
        "unresolved_no_structured_terms": sum(v == "unresolved_no_structured_terms" for v in by_id.values()),
        "all_terms_verified": 0,  # No exhaustive funding policy signoff exists in this schema.
        "status_by_scholarship": by_id,
    }


def audit_staged_review_coverage(
    scholarships: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    reviews: dict[str, Any],
) -> dict[str, Any]:
    """Audit EVERY scholarship's staged evidence metadata without evaluating eligibility.

    'metadata_ready_partial' means only that evidence *fields* passed the same
    checks used by the staged preview. It is NOT a full requirements signoff,
    confirmation of external source truth, or application availability.
    Expired historical cycles are deliberately included in this audit.
    """
    from .requirement_normalizer import RequirementReviewError, normalize_review

    if not isinstance(reviews, dict):
        raise ValueError("Requirement reviews must be a mapping")

    status_by_scholarship: dict[str, str] = {}
    issues_by_scholarship: dict[str, list[str]] = {}
    atomic_rules_by_scholarship: dict[str, int] = {}
    records = {item.get("id"): item for item in scholarships if isinstance(item, dict)}
    orphan_ids = sorted(set(reviews) - set(records))

    for scholarship in scholarships:
        sid = scholarship.get("id")
        if not isinstance(sid, str) or not sid:
            continue
        review = reviews.get(sid)
        if review is None:
            status_by_scholarship[sid] = "no_review"
            atomic_rules_by_scholarship[sid] = 0
            continue
        try:
            normalized = normalize_review(scholarship, review, sources)
        except (RequirementReviewError, ValueError, TypeError, KeyError) as exc:
            status_by_scholarship[sid] = "invalid_review"
            issues_by_scholarship[sid] = [str(exc)]
            atomic_rules_by_scholarship[sid] = 0
            continue
        count = len(normalized["source_trace"])
        atomic_rules_by_scholarship[sid] = count
        if not count:
            status_by_scholarship[sid] = "no_staged_rules"
        elif normalized["evidence_gate_status"] == "ready":
            status_by_scholarship[sid] = "metadata_ready_partial"
        else:
            status_by_scholarship[sid] = "metadata_blocked"
            issues_by_scholarship[sid] = normalized["evidence_metadata_issues"]

    values = list(status_by_scholarship.values())
    return {
        "total_scanned": len(scholarships),
        "staged_trees": sum(n > 0 for n in atomic_rules_by_scholarship.values()),
        "metadata_ready_partial": values.count("metadata_ready_partial"),
        "metadata_blocked": values.count("metadata_blocked"),
        "no_staged_rules": values.count("no_staged_rules"),
        "no_review": values.count("no_review"),
        "invalid_review": values.count("invalid_review"),
        "atomic_rules_staged": sum(atomic_rules_by_scholarship.values()),
        "full_eligibility_verified": 0,  # Staged metadata is NEVER full eligibility.
        "source_content_reverified_in_this_run": False,
        "availability_checked": False,
        "orphan_review_ids": orphan_ids,
        "issues_by_scholarship": issues_by_scholarship,
        "status_by_scholarship": status_by_scholarship,
    }


def validate_knowledge_base(
    programs: list[dict[str, Any]] | None = None,
    scholarships: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    reviews: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Validate the recorded verified catalog.

    No data is modified.
    No applicant eligibility is evaluated.

    For automation-ready records, apply the same
    evidence metadata policy as the evaluation service.
    """

    audit_default_staged = (programs is None and scholarships is None and sources is None)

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

    source_lookup = {item.get("id"): item for item in sources if isinstance(item, dict)}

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

            if catalog_name == "scholarships":
                errors.extend(collect_funding_errors(record, known_source_ids, path))
                errors.extend(collect_official_scholarship_link_errors(record, source_lookup, path))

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
    # 3. STAGED EVIDENCE AUDIT (not a Prolog eligibility verdict)
    # ======================================================

    staged_coverage = None
    if reviews is not None or audit_default_staged:
        if reviews is None:
            review_path = Path(__file__).resolve().parents[2] / "reports" / "requirement_reviews.json"
            with review_path.open(encoding="utf-8") as handle:
                reviews = json.load(handle)
        staged_coverage = audit_staged_review_coverage(scholarships, sources, reviews)
        for sid, problems in staged_coverage["issues_by_scholarship"].items():
            for problem in problems:
                errors.append(f"staged review {sid}: {problem}")
        for sid in staged_coverage["orphan_review_ids"]:
            errors.append(f"staged review orphan: {sid}")

    # ======================================================
    # 4. VALIDATION RESULT
    # ======================================================

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "funding_coverage": audit_all_scholarship_funding(scholarships),
        "staged_evidence_coverage": staged_coverage,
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
