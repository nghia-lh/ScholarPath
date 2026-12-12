"""Close evidence gaps without confusing admission/award and applicant eligibility."""
from datetime import date
import json
import shutil
from pathlib import Path
import pytest
from backend.app import research_it_2027_initial_release as au
from backend.app.research_official_funding_reference import official_research_application_award_terms


def profile(**changes):
    return {**dict(degree_level='phd', research_entry_cycle='2027',
        selected_verified_programme_id=au.POLICIES[au.MONASH]['programme_id'],
        monash_elp_prior_study_route='monash_english_standard',
        monash_elp_prior_study_completed=True,
        monash_elp_prior_study_completed_date='2026-12-01',
        monash_proposed_commencement_date='2027-07-01',
        monash_application_submitted_date='2027-02-01'), **changes}


def test_standard_english_routes_are_prolog_comparisons(monkeypatch):
    def inspect(rules, facts, resolver, sources):
        children=rules[0]['rules']
        assert rules[0]['operator']=='all'
        assert [r['operator'] for r in children]==['equals','minimum','maximum','maximum']
        assert [r['expected'] for r in children]==[True,date(2025,7,1).toordinal(),date(2027,7,1).toordinal(),date(2027,2,1).toordinal()]
        assert resolver(facts, children[1])==date(2026,12,1).toordinal()
        assert sources=={au.MONASH_IT_ELP_SOURCE_ID,'src_monash_research_admissions_procedure_20261212'}
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    result=au.evaluate_monash_it_prior_english_study(profile())
    assert result['status']=='unknown' and result['overall_language_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('changes,expected', [({},'satisfied'),
    ({'monash_elp_prior_study_completed_date':'2025-06-30'},'violated'),
    ({'monash_elp_prior_study_completed_date':'2025-07-01'},'satisfied'),
    ({'monash_elp_prior_study_completed_date':'2027-02-02'},'violated'),
    ({'monash_elp_prior_study_completed':False},'violated'),
    ({'monash_elp_prior_study_completed_date':None},'unknown'),
    ({'monash_application_submitted_date':None},'unknown'),
    ({'monash_proposed_commencement_date':None},'unknown')])
def test_standard_programme_completion(changes,expected):
    result=au.evaluate_monash_it_prior_english_study(profile(**changes))
    assert result['status']==expected and result['reasoning_engine']=='swi_prolog'
    assert result['overall_language_eligibility']=='unknown'


def test_award_compatibility_not_guaranteed_and_conditions_separate():
    terms=official_research_application_award_terms(au.MONASH)
    ref=terms['selection_procedure_reference']
    assert ref['concurrent_stipends_permitted'] is True
    assert ref['concurrent_stipends_automatically_compatible'] is False
    assert '6.3.7' in ref['concurrent_stipends_termination_exception_locator']
    assert '3.5' in ref['external_mode_reference'] and '4.44' in ref['part_time_reference']
    assert terms['eligibility_result']=='not_evaluated_here'


def test_both_original_review_items_remain_until_course_and_cycle_coverage():
    row=json.loads((Path(__file__).resolve().parents[2]/'reports/requirement_reviews.json').read_text())[au.MONASH]
    review=row['policy_family_reviews']['batch_289_two_review_items_reconciliation']
    assert review['original_items']==row['unresolved_mandatory_requirements']
    assert len(row['unresolved_mandatory_requirements'])==2
    assert review['review_item_1']['remaining'] and review['review_item_2']['remaining']
    assert row['automated_eligibility_allowed'] is False
    assert review['catalog_wide_release'] is False
