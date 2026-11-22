
from backend.app.knowledge_base_validator import (
    validate_knowledge_base,
)

from backend.app.verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
    get_verified_source,
    search_verified_programs,
    search_verified_scholarships,
)


def test_real_catalog_integrity():
    result = validate_knowledge_base()

    assert result["valid"], result["errors"]
    assert result["summary"]["errors"] == 0


def test_canonical_source_identifiers():
    sources = get_verified_sources()

    assert len(sources) >= 5

    for source in sources:
        assert isinstance(source["id"], str)
        assert source["id"]
        assert source["url"].startswith("https://")


def test_source_lookup():
    source = get_verified_source(
        "tuebingen_ml_admission_2027"
    )

    assert source is not None
    assert source["program_id"] == (
        "tuebingen_msc_machine_learning"
    )

    assert (
        get_verified_source("nonexistent_source")
        is None
    )


def test_missing_source_is_rejected():
    result = validate_knowledge_base(
        programs=[
            {
                "id": "test_program",
                "source_ids": ["missing_source"],
                "verification": {
                    "eligibility_automation_ready": False,
                },
            }
        ],
        scholarships=[],
        sources=[],
    )

    assert result["valid"] is False

    assert any(
        "unknown source ID" in error
        for error in result["errors"]
    )


def test_duplicate_source_id_is_rejected():
    sources = [
        {
            "id": "duplicate",
            "url": "https://example.org/one",
            "source_type": "test",
        },
        {
            "id": "duplicate",
            "url": "https://example.org/two",
            "source_type": "test",
        },
    ]

    result = validate_knowledge_base(
        programs=[],
        scholarships=[],
        sources=sources,
    )

    assert result["valid"] is False

    assert any(
        "duplicate source ID" in error
        for error in result["errors"]
    )


def test_automation_requires_complete_rules():
    source = {
        "id": "synthetic_source",
        "url": "https://example.org/source",
        "source_type": "test",
    }

    program = {
        "id": "synthetic_program",
        "source_ids": ["synthetic_source"],
        "verification": {
            "eligibility_automation_ready": True,
            "requirements_complete": False,
        },
        "eligibility_rules": [],
    }

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is False

    assert any(
        "automation ready" in error
        for error in result["errors"]
    )


def test_program_country_discovery():
    results = search_verified_programs(
        countries="Germany",
        degree_level="master",
        field="machine_learning",
    )

    assert any(
        program["id"]
        == "tuebingen_msc_machine_learning"
        for program in results
    )


def test_multinational_scholarship_candidate():
    strict = search_verified_scholarships(
        countries="Germany",
        degree_level="master",
    )

    expanded = search_verified_scholarships(
        countries="Germany",
        degree_level="master",
        include_multinational=True,
    )

    strict_ids = {
        item["id"]
        for item in strict
    }

    expanded_ids = {
        item["id"]
        for item in expanded
    }

    assert "daad_master_studies" in strict_ids

    assert (
        "erasmus_mundus_joint_masters"
        not in strict_ids
    )

    assert (
        "erasmus_mundus_joint_masters"
        in expanded_ids
    )


def test_existing_catalog_remains_provisional():
    programs = get_verified_programs()
    scholarships = get_verified_scholarships()

    # Module 12A must not silently activate
    # automated eligibility decisions.
    for item in programs + scholarships:
        assert (
            item.get("verification", {}).get(
                "eligibility_automation_ready"
            )
            is not True
        )
