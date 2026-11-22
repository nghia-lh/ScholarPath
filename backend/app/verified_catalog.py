
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "verified"
)


def load_json(filename: str) -> list[dict[str, Any]]:
    """
    Load a verified catalog JSON file.

    Filenames are controlled by backend code,
    not taken directly from arbitrary API inputs.
    """

    allowed_files = {
        "programs.json",
        "scholarships.json",
        "sources.json",
    }

    if filename not in allowed_files:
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


def get_verified_sources() -> list[dict[str, Any]]:
    return load_json("sources.json")


def get_verified_source(
    source_id: str,
) -> dict[str, Any] | None:
    """
    Look up one source by its canonical ID.

    Return None when no matching source exists.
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
    Return source references attached directly to a
    program or scholarship.

    This does not imply that every eligibility rule
    has sufficient evidence.
    """

    result: list[str] = []

    raw_ids = target.get("source_ids", [])

    if isinstance(raw_ids, list):
        result.extend(
            value
            for value in raw_ids
            if isinstance(value, str) and value.strip()
        )

    verification = target.get("verification", {})

    if isinstance(verification, dict):
        source_id = verification.get("source_id")

        if isinstance(source_id, str) and source_id.strip():
            result.append(source_id)

    return list(dict.fromkeys(result))


def normalize_country(value: str) -> str:
    """
    Simple country normalization for catalog searches.

    This function is intentionally conservative:
    it does not invent geographic equivalences.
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


def search_verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
) -> list[dict[str, Any]]:
    """
    Search recorded university programs.

    Discovery does not imply admission eligibility.
    """

    programs = get_verified_programs()
    selected_countries = parse_countries(countries)

    results: list[dict[str, Any]] = []

    for program in programs:
        country = program.get("country", "")

        if selected_countries:
            if not isinstance(country, str):
                continue

            if normalize_country(country) not in selected_countries:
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


def search_verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
    include_multinational: bool = False,
) -> list[dict[str, Any]]:
    """
    Search recorded scholarships.

    By default, country filtering remains strict for
    backward compatibility.

    include_multinational=True additionally includes
    opportunities with unspecified multinational
    coverage as provisional discovery candidates.

    These candidates are NOT confirmed geographically
    eligible for the selected destination.
    """

    scholarships = get_verified_scholarships()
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
