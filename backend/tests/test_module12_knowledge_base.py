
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


# ============================================================
# 1. EXISTING KNOWLEDGE BASE TESTS
# ============================================================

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

    for item in programs + scholarships:
        assert (
            item.get("verification", {}).get(
                "eligibility_automation_ready"
            )
            is (item["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        )


# ============================================================
# 2. NEW EVIDENCE GATE CONSISTENCY TESTS
# ============================================================

def synthetic_ready_program():
    """
    Build a synthetic, metadata-complete program.

    No real Knowledge Base data is modified.
    """

    source = {
        "id": "test_source",
        "url": "https://example.org/official",
        "source_type": "test",
    }

    program = {
        "id": "synthetic_ready_program",
        "source_ids": ["test_source"],
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": [
            {
                "field": "nationality",
                "operator": "equals",
                "expected": "Vietnam",
                "verified": True,
                "evidence_reviewed": True,
                "evidence_excerpt": (
                    "Synthetic reviewed evidence."
                ),
                "source_ids": ["test_source"],
            }
        ],
    }

    return program, source


def test_ready_catalog_evidence_is_accepted():
    program, source = synthetic_ready_program()

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is True, result["errors"]


def test_ready_catalog_missing_review_is_rejected():
    program, source = synthetic_ready_program()

    program["eligibility_rules"][0][
        "evidence_reviewed"
    ] = False

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is False

    assert any(
        "evidence not reviewed" in error
        for error in result["errors"]
    )


def test_ready_catalog_missing_excerpt_is_rejected():
    program, source = synthetic_ready_program()

    program["eligibility_rules"][0][
        "evidence_excerpt"
    ] = ""

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is False

    assert any(
        "missing evidence excerpt" in error
        for error in result["errors"]
    )


def test_ready_catalog_with_malformed_source_url_is_rejected():
    program, source = synthetic_ready_program()

    source["url"] = "https://"

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is False

    assert any(
        "source URL" in error
        for error in result["errors"]
    )


def test_malformed_ipv6_url_returns_validation_error_not_exception():
    program, source = synthetic_ready_program()

    source["url"] = "https://[not-valid-ipv6"

    result = validate_knowledge_base(
        programs=[program],
        scholarships=[],
        sources=[source],
    )

    assert result["valid"] is False

    assert any(
        "source URL" in error
        for error in result["errors"]
    )

def test_new_group_structure_validator_rejects_invalid_count():
    from backend.app.knowledge_base_validator import (
        collect_rule_errors,
    )

    atom = {
        "operator": "equals",
        "field": "nationality",
        "expected": "Vietnam",
        "verified": True,
        "source_ids": ["synthetic_source"],
    }

    assert collect_rule_errors(
        {
            "operator": "not",
            "rule": atom,
        },
        {"synthetic_source"},
        "rule",
    ) == []

    assert collect_rule_errors(
        {
            "operator": "at_least",
            "count": 1,
            "rules": [atom],
        },
        {"synthetic_source"},
        "rule",
    ) == []

    assert collect_rule_errors(
        {
            "operator": "at_least",
            "count": 0,
            "rules": [atom],
        },
        {"synthetic_source"},
        "rule",
    )
