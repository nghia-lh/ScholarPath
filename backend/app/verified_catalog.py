
import json
from pathlib import Path
from typing import Any

DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "verified"
)


def load_json(filename: str) -> list[dict[str, Any]]:
    """Đọc một danh sách dữ liệu JSON."""
    path = DATA_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"{filename} must contain a JSON array")

    return data


def get_verified_programs() -> list[dict[str, Any]]:
    return load_json("programs.json")


def get_verified_scholarships() -> list[dict[str, Any]]:
    return load_json("scholarships.json")


def get_verified_sources() -> list[dict[str, Any]]:
    return load_json("sources.json")


def search_verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
) -> list[dict[str, Any]]:
    """Tìm chương trình theo quốc gia, bậc học và ngành."""

    programs = get_verified_programs()

    # Hỗ trợ một hoặc nhiều quốc gia, cách nhau bằng dấu phẩy
    selected_countries = (
        {c.strip().casefold() for c in countries.split(",") if c.strip()}
        if countries
        else set()
    )

    results = []

    for program in programs:
        if selected_countries:
            if program.get("country", "").casefold() not in selected_countries:
                continue

        if degree_level:
            if program.get("degree_level", "").casefold() != degree_level.casefold():
                continue

        if field:
            program_fields = program.get(
                "fields",
                [program.get("field", "")]
            )
            if not isinstance(program_fields, list):
                program_fields = [program_fields]

            if not any(
                f.casefold() == field.casefold()
                for f in program_fields
                if isinstance(f, str)
            ):
                continue

        results.append(program)

    return results

def search_verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    """Tìm học bổng theo quốc gia, bậc học, loại tài trợ và từ khóa."""

    scholarships = get_verified_scholarships()

    selected_countries = {
        value.strip().casefold()
        for value in (countries or "").split(",")
        if value.strip()
    }

    def values(item: dict, plural: str, singular: str) -> list[str]:
        raw = item.get(plural, item.get(singular, []))

        if isinstance(raw, str):
            return [raw.casefold()]

        if isinstance(raw, list):
            return [
                str(value).casefold()
                for value in raw
            ]

        return []

    results = []

    for scholarship in scholarships:
        supported_countries = values(
            scholarship, "countries", "country"
        )

        supported_levels = values(
            scholarship, "eligible_degree_levels", "degree_level"
        )

        if selected_countries and not (
            selected_countries & set(supported_countries)
            or "all" in supported_countries
        ):
            continue

        if degree_level and degree_level.casefold() not in supported_levels:
            continue

        if funding_type and scholarship.get(
            "funding_type", ""
        ).casefold() != funding_type.casefold():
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
