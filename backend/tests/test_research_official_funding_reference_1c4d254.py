"""Real source-derived funding facts; never use them to infer eligibility."""
import pytest

from backend.app.research_official_funding_reference import official_research_funding_reference

IDS = (
    'oxford_clarendon_scholarship',
    'nus_research_scholarship',
    'nus_asean_research_scholarship',
    'monash_graduate_scholarship',
    'melbourne_graduate_research_2026_review',
)

@pytest.mark.parametrize('sid', IDS)
def test_five_source_provenanced_reference_only(sid):
    row = official_research_funding_reference(sid)
    assert row['source_id'].startswith('src_')
    assert row['source_url'].startswith('https://')
    assert row['award_received'] == 'not_determined'
    assert row['awarded_amount_for_applicant'] is None
    assert row['amount_not_a_prolog_eligibility_input'] is True
    assert row['funding_stage'] == 'published_reference_only_not_award_or_eligibility'


def test_oxford_historical_amount_never_mislabeled_as_target_year():
    row = official_research_funding_reference(IDS[0])
    assert row['reference_rate_cycle'] == '2025/26'
    assert row['scholarship_cycle'] == '2027/28'
    assert row['full_time_living_grant_minimum_is_for_target_cycle'] is False
    assert row['full_time_living_grant_minimum_per_year'] == 20780


def test_nus_2026_rates_and_conditional_qualifying_exam():
    regular = official_research_funding_reference(IDS[1])
    asean = official_research_funding_reference(IDS[2])
    assert regular['rate_effective_from'] == asean['rate_effective_from'] == '2026-01-01'
    assert regular['monthly_stipends']['phd']['international'] == 3000
    assert regular['monthly_stipends']['research_master']['international'] == 2900
    assert asean['monthly_stipends']['phd']['eligible_international_asean'] == 3000
    assert asean['post_exam_increase_requires_passed_exam'] is True
    assert asean['post_phd_qualifying_exam_monthly_increase'] == 500


def test_monash_stipend_not_tuition_and_melbourne_two_package_distinction():
    monash = official_research_funding_reference(IDS[3])
    melbourne = official_research_funding_reference(IDS[4])
    assert monash['living_stipend_per_year'] == 41100
    assert 'not_included' in monash['tuition']
    assert melbourne['stipend_and_fee_offset_living_per_year'] == 41100
    assert melbourne['published_packages'] == ['fee_offset_only', 'stipend_and_fee_offset']
    assert melbourne['stipend_max_years']['phd'] == 3.5
    assert melbourne['fee_offset_max_years']['phd'] == 4


def test_mutation_isolation():
    row = official_research_funding_reference(IDS[1])
    row['monthly_stipends']['phd']['international'] = 99
    assert official_research_funding_reference(IDS[1])['monthly_stipends']['phd']['international'] == 3000


def test_unknown_id_cannot_get_fabricated_terms():
    with pytest.raises(ValueError):
        official_research_funding_reference('fabricated_scholarship')
