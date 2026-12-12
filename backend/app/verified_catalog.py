
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "verified"
)

ALLOWED_FILES = {
    "programs.json",
    "scholarships.json",
    "sources.json",
}


# ============================================================
# 1. DATA LOADING
# ============================================================

def load_json(filename: str) -> list[dict[str, Any]]:
    """
    Load one supported verified catalog file.

    Filenames are controlled by backend code,
    never by unvalidated user-provided paths.
    """

    if filename not in ALLOWED_FILES:
        raise ValueError(
            f"Unsupported catalog filename: {filename}"
        )

    path = DATA_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(
            f"{filename} must contain a JSON array"
        )

    if not all(isinstance(item, dict) for item in data):
        raise ValueError(
            f"{filename} must contain JSON objects"
        )

    return data


def get_verified_programs() -> list[dict[str, Any]]:
    return load_json("programs.json")


def get_verified_scholarships() -> list[dict[str, Any]]:
    return load_json("scholarships.json")


def get_mvp_scope() -> dict[str, Any]:
    """Curated review/discovery scope; NOT a claim of reviewed eligibility."""
    path = DATA_DIR / "mvp_scope_1c4d99.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    catalog_ids = {item["id"] for item in get_verified_scholarships()}
    groups = (data["primary_ids"], data["reserve_ids"], data["archived_ids"])
    if sum(map(len, groups)) != len(catalog_ids) or set().union(*map(set,groups)) != catalog_ids or any(len(group) != len(set(group)) for group in groups):
        raise ValueError("MVP scope is out of sync with the verified scholarship catalog")
    return data


def final_submission_ids(scope: dict[str, Any] | None = None) -> list[str]:
    """Frozen submission scope, independent of applicant eligibility and legacy review scope."""
    scope = get_mvp_scope() if scope is None else scope
    final = scope['final_submission_target_10']
    groups = final['groups']
    expected = {'bachelor': 4, 'coursework': 4, 'research': 2}
    ids = final['ids']
    if (set(groups) != set(expected) or
            any(len(groups[k]) != expected[k] for k in expected) or
            len(ids) != 10 or len(set(ids)) != 10 or
            sum((groups[k] for k in expected), []) != ids or
            any(not set(groups[k]) <= set(scope['completion_target_15']['groups'][k]) for k in expected)):
        raise ValueError('Invalid final submission scope: expected 10 unique 4+4+2 reviewed catalog IDs')
    return list(ids)


def get_verified_sources() -> list[dict[str, Any]]:
    return load_json("sources.json")


# ============================================================
# 2. SOURCE LOOKUP
# ============================================================

def get_verified_source(
    source_id: str,
) -> dict[str, Any] | None:
    """
    Find one source by its canonical ID.

    A matching source ID does not automatically
    prove that an individual rule was reviewed.
    """

    if not isinstance(source_id, str) or not source_id:
        return None

    for source in get_verified_sources():
        if source.get("id") == source_id:
            return source

    return None


def source_ids_for_target(
    target: dict[str, Any],
) -> list[str]:
    """
    Read direct source references from either schema:

    - scholarship.source_ids
    - program.verification.source_id

    Does not invent references for individual rules.
    """

    result: list[str] = []

    raw_ids = target.get("source_ids", [])

    if isinstance(raw_ids, list):
        result.extend(
            value.strip()
            for value in raw_ids
            if isinstance(value, str) and value.strip()
        )

    verification = target.get("verification", {})

    if isinstance(verification, dict):
        source_id = verification.get("source_id")

        if isinstance(source_id, str) and source_id.strip():
            result.append(source_id.strip())

    return list(dict.fromkeys(result))


def sources_for_target(
    target: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Return recorded source documents attached to a target.

    Missing references are omitted here, but detected
    separately by the evidence audit.
    """

    requested_ids = set(source_ids_for_target(target))

    return [
        source
        for source in get_verified_sources()
        if source.get("id") in requested_ids
    ]


# ============================================================
# 3. EVIDENCE AUDIT INTEGRATION
# ============================================================

def get_target_evidence_audit(
    target: dict[str, Any],
) -> dict[str, Any]:
    """
    Audit a program or scholarship against the
    complete source registry.

    Important:
    The audit does not evaluate applicant eligibility.
    SWI-Prolog remains responsible for that decision.
    """

    from .source_evidence import audit_target_evidence

    return audit_target_evidence(
        target=target,
        sources=get_verified_sources(),
    )


def get_verified_catalog_evidence_summary() -> dict[str, Any]:
    """
    Audit the whole current Knowledge Base.

    Historical records remain included.
    No deadline or opening-date filtering.
    """

    from .source_evidence import audit_target_evidence

    programs = get_verified_programs()
    scholarships = get_verified_scholarships()
    sources = get_verified_sources()

    results: list[dict[str, Any]] = []

    for target_type, collection in (
        ("admission", programs),
        ("scholarship", scholarships),
    ):
        for target in collection:
            audit = audit_target_evidence(
                target=target,
                sources=sources,
            )

            results.append({
                **audit,
                "target_type": target_type,
                "name": (
                    target.get("program_name")
                    or target.get("name")
                ),
                "source_ids": source_ids_for_target(target),
            })

    counts = Counter(
        item["evidence_status"]
        for item in results
    )

    return {
        "evaluation_scope": "documented_requirements",
        "availability_checked": False,
        "summary": {
            "programs": len(programs),
            "scholarships": len(scholarships),
            "sources": len(sources),
            "total_targets": len(results),
            "ready": counts["ready"],
            "needs_review": counts["needs_review"],
            "incomplete": counts["incomplete"],
        },
        "results": results,
    }


# ============================================================
# 4. CONSERVATIVE COUNTRY NORMALIZATION
# ============================================================

def normalize_country(value: str) -> str:
    """
    Normalize country text for exact catalog searches.

    This does not assume two countries are equivalent.
    """

    return value.strip().casefold()


def parse_countries(
    countries: str | None,
) -> set[str]:
    if not countries:
        return set()

    return {
        normalize_country(value)
        for value in countries.split(",")
        if value.strip()
    }


def string_values(
    item: dict[str, Any],
    plural: str,
    singular: str,
) -> list[str]:
    """
    Read either plural or singular catalog fields.
    """

    raw = item.get(plural)

    if raw is None:
        raw = item.get(singular, [])

    if isinstance(raw, str):
        return [raw.casefold()]

    if isinstance(raw, list):
        return [
            value.casefold()
            for value in raw
            if isinstance(value, str)
        ]

    return []


# ============================================================
# 5. VERIFIED PROGRAM DISCOVERY
# ============================================================

def search_verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    """
    Search recorded university programs.

    Discovery never guarantees admission eligibility.
    Deadline and application status are not filters.
    """

    programs = get_verified_programs()
    selected_countries = parse_countries(countries)

    results: list[dict[str, Any]] = []

    phrase = q.strip().casefold() if isinstance(q, str) else None

    for program in programs:
        if phrase:
            searchable = " ".join(
                str(program.get(key, "")) for key in
                ("program_name", "university", "field", "country")
            ).casefold()
            # Include structured field aliases but not arbitrary requirements.
            fields = program.get("fields", [])
            if isinstance(fields, list):
                searchable += " " + " ".join(
                    value.casefold() for value in fields if isinstance(value, str)
                )
            if phrase not in searchable:
                continue

        country = program.get("country", "")

        if selected_countries:
            if not isinstance(country, str):
                continue

            if (
                normalize_country(country)
                not in selected_countries
            ):
                continue

        if degree_level:
            level = program.get("degree_level", "")

            if (
                not isinstance(level, str)
                or level.casefold() != degree_level.casefold()
            ):
                continue

        if field:
            program_fields = program.get(
                "fields",
                [program.get("field", "")],
            )

            if isinstance(program_fields, str):
                program_fields = [program_fields]

            if not isinstance(program_fields, list):
                program_fields = []

            if not any(
                isinstance(value, str)
                and value.casefold() == field.casefold()
                for value in program_fields
            ):
                continue

        results.append(program)

    return results


# ============================================================
# 6. VERIFIED SCHOLARSHIP DISCOVERY
# ============================================================

def search_verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
    include_multinational: bool = False,
    scope: str = "all",
) -> list[dict[str, Any]]:
    """
    Search recorded scholarships.

    Country filtering remains strict by default.
    Multinational opportunities are only provisional
    discovery candidates, not confirmed matches.

    Deadline and live availability are not filters.
    """

    scholarships = get_verified_scholarships()
    if scope not in {"all", "mvp", "reserve", "archived"}:
        raise ValueError("Unknown scholarship discovery scope")
    if scope != "all":
        manifest = get_mvp_scope()
        group = {"mvp": "primary_ids", "reserve": "reserve_ids", "archived": "archived_ids"}[scope]
        included = set(manifest[group])
        scholarships = [s for s in scholarships if s["id"] in included]
    selected_countries = parse_countries(countries)

    uncertain_scope_labels = {
        "multiple countries",
        "international",
        "global",
        "worldwide",
    }

    results: list[dict[str, Any]] = []

    for scholarship in scholarships:
        supported_countries = string_values(
            scholarship,
            "countries",
            "country",
        )

        supported_levels = string_values(
            scholarship,
            "eligible_degree_levels",
            "degree_level",
        )

        if selected_countries:
            exact_match = bool(
                selected_countries & set(supported_countries)
            )

            explicitly_all = (
                "all" in supported_countries
            )

            uncertain_scope = bool(
                uncertain_scope_labels
                & set(supported_countries)
            )

            include_as_candidate = (
                include_multinational and uncertain_scope
            )

            if not (
                exact_match
                or explicitly_all
                or include_as_candidate
            ):
                continue

        if degree_level:
            if degree_level.casefold() not in supported_levels:
                continue

        if funding_type:
            recorded_funding = scholarship.get(
                "funding_type",
                "",
            )

            if (
                not isinstance(recorded_funding, str)
                or recorded_funding.casefold()
                != funding_type.casefold()
            ):
                continue

        if q:
            searchable = " ".join([
                str(scholarship.get("name", "")),
                str(scholarship.get("university", "")),
                str(scholarship.get("provider", "")),
                str(scholarship.get("funding_type", "")),
            ]).casefold()

            if q.casefold() not in searchable:
                continue

        results.append(scholarship)

    return results
