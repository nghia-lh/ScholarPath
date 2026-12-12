"""Official scholarship navigation: 54 records, owned source and HTTPS; never eligibility."""
from copy import deepcopy

from backend.app.knowledge_base_validator import collect_official_scholarship_link_errors
from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources


def test_all_54_have_owned_official_link():
    awards = get_verified_scholarships()
    lookup = {s["id"]: s for s in get_verified_sources()}
    assert len(awards) == 54
    for award in awards:
        assert collect_official_scholarship_link_errors(award, lookup, award["id"]) == []
        assert award["official_scholarship_url"] == lookup[award["official_scholarship_source_id"]]["url"]
        assert award["verification"]["eligibility_automation_ready"] is (award["id"] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_caldwell_link_goes_directly_to_university_not_directory():
    awards = {award["id"]: award for award in get_verified_scholarships()}
    award = awards["caldwell_international_student_academic"]
    assert award["official_scholarship_url"].startswith("https://www.caldwell.edu/")
    assert "educationusa" not in award["official_scholarship_url"]


def test_bad_or_unowned_student_link_is_rejected():
    awards = get_verified_scholarships()
    lookup = {s["id"]: s for s in get_verified_sources()}
    award = deepcopy(awards[0])
    award["official_scholarship_url"] = "javascript:alert(1)"
    assert collect_official_scholarship_link_errors(award, lookup, "test")
    award = deepcopy(awards[0])
    award["official_scholarship_source_id"] = "src_caldwell_international_academic_university_official"
    assert any("not owned" in msg for msg in collect_official_scholarship_link_errors(award, lookup, "test"))
    award = deepcopy(awards[0])
    award["official_scholarship_url"] = "https://example.com/invented"
    assert any("disagrees" in msg for msg in collect_official_scholarship_link_errors(award, lookup, "test"))
