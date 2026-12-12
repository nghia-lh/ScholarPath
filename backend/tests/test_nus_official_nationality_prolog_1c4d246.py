"""NUS 2026/27 verified programme routes: sourced nationality eligibility in SWI-Prolog."""
import shutil
import pytest

from backend.app.nus_bounded_initial_release import bounded_nus_scope_info, evaluate_nus_bounded_initial

CS = 'nus_computing_phd_computer_science_2026_27'
RESEARCH = 'nus_research_scholarship'
ASEAN = 'nus_asean_research_scholarship'
HONOURS = {
    RESEARCH: 'has_nus_research_upper_honours_or_equivalent',
    ASEAN: 'has_nus_asean_official_upper_honours_or_equivalent',
}


def profile(nationality, sid):
    return {'nationality': nationality, 'degree_level': 'phd',
            'nus_entry_cycle': '2026/27',
            'selected_verified_programme_id': CS, HONOURS[sid]: True}


@pytest.mark.parametrize('sid', [RESEARCH, ASEAN])
def test_real_policy_scope_not_incorrectly_vietnam_only(sid):
    info = bounded_nus_scope_info(sid)
    assert info['catalog_wide_release'] is False
    assert info['applicant_scope'] == 'official_NUS_nationality_policy_verified_Computing_PhD_full_time'
    assert info['competitive_award_selection'] == 'not_evaluated'


@pytest.mark.parametrize('sid,nationality,expected', [
    (RESEARCH, 'Vietnam', 'eligible'),
    (RESEARCH, 'Singapore', 'eligible'),
    (RESEARCH, 'France', 'eligible'),
    (ASEAN, 'Vietnam', 'eligible'),
    (ASEAN, 'Malaysia', 'eligible'),
    (ASEAN, 'Indonesia', 'eligible'),
    (ASEAN, 'Timor-Leste', 'eligible'),
    (ASEAN, 'Singapore', 'ineligible'),
    (ASEAN, 'France', 'ineligible'),
    (ASEAN, None, 'unknown'),
])
def test_nationality_eligibility_is_real_swi_prolog(sid, nationality, expected):
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog required to validate official nationality rules')
    result = evaluate_nus_bounded_initial(sid, profile(nationality,sid))
    assert result['evaluation_performed'] is True
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['conditions']
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['award_received'] == 'not_determined'


def test_out_of_scope_still_unknown_even_when_nationality_known():
    result = evaluate_nus_bounded_initial(
        ASEAN, {'nus_entry_cycle':'2027/28', 'degree_level':'phd',
                'selected_verified_programme_id':CS, 'nationality':'Malaysia'})
    assert result['status']=='unknown'
    assert result['evaluation_performed'] is False


def test_invalid_nationality_does_not_crash_or_fake_verdict():
    result = evaluate_nus_bounded_initial(ASEAN, profile(['Malaysia'], ASEAN))
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'not_evaluated'
