"""Official competitive criteria remain separate from SWI-Prolog eligibility.

These are real university source statements, not simulated thresholds or award predictions.
"""
from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info
from backend.app.nus_bounded_initial_release import bounded_nus_scope_info
from backend.app.research_it_2027_initial_release import bounded_research_it_scope_info


def test_oxford_no_universal_37_gpa_cutoff():
    result = released_oxford_initial_policy_info()
    competitive = result['official_competitive_selection']
    assert competitive['numeric_gpa_cutoff'] is None
    assert '3.7/4' in competitive['note']
    assert competitive['award_selection_status'] == 'not_evaluated'
    assert result['catalog_wide_release'] is False


def test_nus_selection_separate_from_eligibility():
    ordinary = bounded_nus_scope_info('nus_research_scholarship')
    asean = bounded_nus_scope_info('nus_asean_research_scholarship')
    for info in (ordinary, asean):
        policy = info['official_competitive_selection']
        assert policy['gre_ielts_or_publication_numeric_cutoff'] is None
        assert policy['award_selection_status'] == 'not_evaluated'
        assert info['catalog_wide_release'] is False
    assert 'commitment_to_contributing_to_asean_region' in asean['official_competitive_selection']['factors']
    assert 'commitment_to_contributing_to_asean_region' not in ordinary['official_competitive_selection']['factors']


def test_australia_real_selection_not_automatic_award():
    monash = bounded_research_it_scope_info('monash_graduate_scholarship')
    melbourne = bounded_research_it_scope_info('melbourne_graduate_research_2026_review')
    for info in (monash, melbourne):
        competitive = info['official_competitive_selection']
        assert competitive['universal_numeric_gpa_or_publications_cutoff'] is None
        assert competitive['award_package_not_guaranteed'] is True
        assert competitive['award_selection_status'] == 'not_evaluated'
        assert info['catalog_wide_release'] is False
    assert 'research_outputs' in monash['official_competitive_selection']['factors']
    assert 'research_potential_in_field' in melbourne['official_competitive_selection']['factors']
