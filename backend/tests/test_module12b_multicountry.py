
from backend.app.verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
    get_verified_source,
    search_verified_scholarships,
    source_ids_for_target,
)
from backend.app.knowledge_base_validator import (
    validate_knowledge_base,
)


CORE_COUNTRIES = {
    "Japan",
    "South Korea",
    "Germany",
    "Singapore",
}


def test_catalog_contains_multiple_countries():
    scholarships = get_verified_scholarships()

    countries = {
        item["country"]
        for item in scholarships
    }

    assert CORE_COUNTRIES.issubset(countries)


def test_scholarship_catalog_expanded():
    scholarships = get_verified_scholarships()

    assert len(scholarships) >= 11


def test_multiple_scholarships_per_country():
    scholarships = get_verified_scholarships()

    minimum_counts = {
        "Japan": 3,
        "South Korea": 2,
        "Germany": 3,
        "Singapore": 2,
    }

    for country, minimum in minimum_counts.items():
        count = sum(
            item["country"] == country
            for item in scholarships
        )

        assert count >= minimum, (
            f"{country}: expected at least {minimum}, "
            f"found {count}"
        )


def test_every_scholarship_has_official_source():
    scholarships = get_verified_scholarships()

    for scholarship in scholarships:
        references = source_ids_for_target(scholarship)

        assert references, scholarship["id"]

        for source_id in references:
            source = get_verified_source(source_id)

            assert source is not None, (
                scholarship["id"],
                source_id,
            )

            assert source["url"].startswith("https://")


def test_sources_have_unique_ids():
    sources = get_verified_sources()

    ids = [source["id"] for source in sources]

    assert len(ids) == len(set(ids))


def test_all_target_ids_unique():
    targets = (
        get_verified_programs()
        + get_verified_scholarships()
    )

    ids = [target["id"] for target in targets]

    assert len(ids) == len(set(ids))


def test_scholarship_search_by_country():
    results = search_verified_scholarships(
        countries="Japan"
    )

    assert len(results) >= 3

    assert all(
        item["country"] == "Japan"
        for item in results
    )


def test_scholarship_search_by_degree():
    results = search_verified_scholarships(
        countries="Singapore",
        degree_level="phd",
    )

    ids = {item["id"] for item in results}

    assert "nus_research_scholarship" in ids

    assert (
        "nus_asean_research_scholarship"
        in ids
    )


def test_all_new_scholarships_remain_provisional():
    scholarships = get_verified_scholarships()

    for scholarship in scholarships:
        verification = scholarship["verification"]

        assert (
            verification["eligibility_automation_ready"]
            is (scholarship["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        )

        assert (
            verification.get("requirements_complete")
            is (scholarship["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        )


def test_knowledge_base_is_structurally_valid():
    result = validate_knowledge_base()

    assert result["valid"], result["errors"]
    assert result["summary"]["errors"] == 0
