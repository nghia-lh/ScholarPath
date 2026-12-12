"""Official programme modes are discoverable without a scholarship eligibility claim."""
from backend.app import verified_catalog
from backend.app.research_it_2027_initial_release import (
    MONASH, MELBOURNE, POLICIES, bounded_research_it_scope_info,
)


def test_both_modes_are_recorded_in_verified_programme_discovery():
    sources = {source["id"]: source for source in verified_catalog.get_verified_sources()}
    discovered = {p["id"]: p for p in verified_catalog.search_verified_programs(degree_level="phd")}
    for sid in (MONASH, MELBOURNE):
        row = discovered[POLICIES[sid]["programme_id"]]
        assert row["study_mode_options"] == ["full_time", "part_time"]
        evidence = row["study_mode_evidence"]
        assert evidence["source_id"] == row["verification"]["source_id"]
        assert sources[evidence["source_id"]]["url"] == evidence["source_url"]
        assert evidence["evidence_excerpt"]
        assert evidence["indicative_duration_by_mode"]["part_time"]
        assert row["eligibility_rules"] == []
        assert row["verification"]["eligibility_automation_ready"] is False
        assert 'not guaranteed' in row['programme_discovery_funding_notice']

def test_scholarship_scope_is_not_silently_expanded_to_part_time():
    for sid in (MONASH, MELBOURNE):
        info = bounded_research_it_scope_info(sid)
        assert info['catalog_wide_release'] is False
        assert info['release_type'] == 'bounded_2027_new_applicant_IT_PhD_initial_prerequisites_only'
