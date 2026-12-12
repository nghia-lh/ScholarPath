"""Monash alternative English-study scope; no automatic ELP/award promotion."""
import shutil
from datetime import date

import pytest
from backend.app import research_it_2027_initial_release as au


def profile(**kwargs):
    return {**dict(degree_level='phd', research_entry_cycle='2027',
        selected_verified_programme_id=au.POLICIES[au.MONASH]['programme_id'],
        research_study_mode='full_time', research_campus='Clayton',
        is_international_student=True, is_currently_enrolled_research=False,
        is_deferred_research=False, monash_elp_prior_study_route='monash_qualification',
        monash_elp_prior_study_completed=True, monash_elp_prior_study_english=True,
        monash_elp_prior_study_fte_years='2', monash_elp_prior_study_completed_date='2022-02-01',
        monash_application_submitted_date='2027-02-01'), **kwargs}


def test_structure_and_dates(monkeypatch):
    def inspect(rules, facts, resolver, sources):
        assert sources == {au.MONASH_IT_ELP_SOURCE_ID}
        root = rules[0]
        assert root['operator'] == 'all'
        alternatives = root['rules'][2]
        assert alternatives['operator'] == 'any'
        assert [branch['rules'][0]['expected'] for branch in alternatives['rules']] == [1, 2]
        assert [branch['rules'][1]['expected'] for branch in alternatives['rules']] == [date(2025, 2, 1).toordinal(), date(2022, 2, 1).toordinal()]
        assert resolver(facts, alternatives['rules'][1]['rules'][1]) == date(2022, 2, 1).toordinal()
        return {'status': 'satisfied', 'reasoning_engine': 'swi_prolog', 'conditions': [{}]}
    monkeypatch.setattr(au, 'evaluate_verified_tree', inspect)
    result = au.evaluate_monash_it_prior_english_study(profile())
    assert result['status'] == 'satisfied' and result['overall_language_eligibility'] == 'unknown'


@pytest.mark.parametrize('change', [dict(research_entry_cycle='2026'), dict(degree_level='master'), dict(monash_elp_prior_study_route='unreviewed'), dict(selected_verified_programme_id='other')])
def test_scope_refusal(change, monkeypatch):
    def fail(*args):
        pytest.fail('unreviewed scope must not reach SWI-Prolog')
    monkeypatch.setattr(au, 'evaluate_verified_tree', fail)
    assert au.evaluate_monash_it_prior_english_study(profile(**change))['status'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('change,expected', [
    ({}, 'satisfied'),
    ({'monash_elp_prior_study_completed_date':'2022-01-31'}, 'violated'),
    ({'monash_elp_prior_study_fte_years':'1','monash_elp_prior_study_completed_date':'2025-02-01'}, 'satisfied'),
    ({'monash_elp_prior_study_fte_years':'1','monash_elp_prior_study_completed_date':'2025-01-31'}, 'violated'),
    ({'monash_elp_prior_study_fte_years':'1','monash_elp_prior_study_route':'approved_country_study'}, 'violated'),
    ({'monash_elp_prior_study_route':'recognised_english_only_institution'}, 'satisfied'),
    ({'monash_elp_prior_study_completed_date':'2027-02-02'}, 'violated'),
    ({'monash_application_submitted_date':None}, 'unknown'),
    ({'monash_elp_prior_study_english':None}, 'unknown'),
    ({'monash_elp_prior_study_english':False}, 'violated'),
    ({'monash_elp_prior_study_completed':False}, 'violated'),
    ({'monash_elp_prior_study_route':'first_language_approved_country','monash_elp_first_language_english':True,'monash_application_submitted_date':None}, 'satisfied'),
    ({'monash_elp_prior_study_route':'first_language_approved_country','monash_elp_first_language_english':None}, 'unknown'),
    ({'degree_level':'research_master','selected_verified_programme_id':au.MASTER_ROUTES[au.MONASH]['programme_id']}, 'satisfied'),
])
def test_real_prior_study(change, expected):
    out = au.evaluate_monash_it_prior_english_study(profile(**change))
    assert out['reasoning_engine'] == 'swi_prolog'
    assert out['status'] == expected
    assert out['overall_language_eligibility'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_satisfied_prior_study_does_not_override_elp_or_release():
    out = au.evaluate_research_it_bounded_initial(au.MONASH, profile())
    assert out['prior_english_study']['status'] == 'satisfied'
    assert out['status'] == 'unknown'
    assert out['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert out['catalog_wide_release'] is False
