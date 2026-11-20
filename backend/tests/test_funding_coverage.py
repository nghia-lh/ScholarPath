
from backend.app.scholarship_matching import (
    assess_program_coverage,
)


PROGRAM = {
    "id": "test_master_ai",
    "country": "Germany",
    "degree_level": "master",
}


def test_explicit_program_match():
    scholarship = {
        "id": "funding_a",
        "applicable_program_ids": ["test_master_ai"],
    }

    result = assess_program_coverage(PROGRAM, scholarship)

    assert result["coverage_status"] == "verified_match"
    assert result["eligibility_evaluated"] is False


def test_unknown_program_coverage():
    scholarship = {
        "id": "funding_b",
        "country": "Germany",
        "eligible_degree_levels": ["master"],
    }

    result = assess_program_coverage(PROGRAM, scholarship)

    assert result["coverage_status"] == "needs_verification"


def test_excluded_program():
    scholarship = {
        "id": "funding_c",
        "excluded_program_ids": ["test_master_ai"],
    }

    result = assess_program_coverage(PROGRAM, scholarship)

    assert result["coverage_status"] == "not_applicable"
