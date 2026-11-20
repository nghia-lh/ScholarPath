
from backend.app.scholarship_matching import (
    match_scholarships,
    find_program_scholarships,
)


def test_same_country_and_degree():
    program = {
        "country": "Germany",
        "degree_level": "master",
    }
    scholarships = [
        {
            "id": "test_daad",
            "name": "Test DAAD",
            "country": "Germany",
            "eligible_degree_levels": ["master"],
        }
    ]

    results = match_scholarships(program, scholarships)

    assert len(results) == 1
    assert results[0]["match_status"] == "potential_unverified"


def test_different_country_excluded():
    program = {
        "country": "Germany",
        "degree_level": "master",
    }
    scholarships = [
        {
            "id": "test_japan",
            "country": "Japan",
            "eligible_degree_levels": ["master"],
        }
    ]

    assert match_scholarships(program, scholarships) == []


def test_different_degree_excluded():
    program = {
        "country": "Germany",
        "degree_level": "master",
    }
    scholarships = [
        {
            "id": "test_bachelor",
            "country": "Germany",
            "eligible_degree_levels": ["bachelor"],
        }
    ]

    assert match_scholarships(program, scholarships) == []


def test_unknown_program():
    try:
        find_program_scholarships("nonexistent_program_id")
    except ValueError as error:
        assert str(error) == "Program not found"
    else:
        assert False, "Expected ValueError"


def test_real_catalog():
    result = find_program_scholarships(
        "tuebingen_msc_machine_learning"
    )

    assert result["program_id"] == "tuebingen_msc_machine_learning"
    assert result["eligibility_evaluated"] is False
    assert result["reasoning_engine"] == "preliminary_scope_filter"
    assert isinstance(result["candidates"], list)
