import json
import shutil
from pathlib import Path
import pytest
from backend.app import research_it_2027_initial_release as au
from backend.app.research_official_funding_reference import official_research_application_award_terms
from scripts.audit_mvp_release_1c4d235 import audit


def profile(degree='phd', **changes):
    route = au.POLICIES[au.MELBOURNE] if degree == 'phd' else au.MASTER_ROUTES[au.MELBOURNE]
    return dict(degree_level=degree, selected_verified_programme_id=route['programme_id'],
                research_entry_cycle='2027', is_currently_enrolled_research=False,
                is_deferred_research=False, **changes)


def test_separate_tuition_review_and_release():
    ref = official_research_application_award_terms(au.MONASH)
    assert ref['separate_tuition_award_reference']['entitlement_inferred_from_MGS'] is False
    assert ref['selection_procedure_reference']['equivalent_government_fee_award_restriction_applies_to_tuition_sponsorship_not_MGS_stipend'] is True
    a = audit()
    assert a['valid'] and a['catalog_wide_released'] == 10
    row = next(x for x in a['rows'] if x['id'] == au.MONASH)
    assert row['unresolved_mandatory_review_items'] == 2
    assert not row['catalog_initial_released']


def test_melbourne_faculty_specific_and_post_award_terms():
    ref = official_research_application_award_terms(au.MELBOURNE)
    assert ref['faculty_reconsideration_reference']['other_faculties_vary'] is True
    assert ref['award_terms_reference']['historical_2026_terms_verified'] is False
    assert ref['eligibility_result'] == 'not_evaluated_here'


@pytest.mark.parametrize('change',[{'research_entry_cycle':'2026'}, {'is_deferred_research':True}, {'selected_verified_programme_id':'unknown'}, {'melbourne_scholarship_round': []}, {'melbourne_application_complete_date':'bad'}])
def test_bad_round_facts_unknown(change, monkeypatch):
    monkeypatch.setattr(au,'evaluate_verified_tree',lambda *a,**k: pytest.fail('unexpected inference'))
    p=profile(melbourne_scholarship_round='3')
    assert au.evaluate_melbourne_2027_round({**p,**change})['status']=='unknown'


@pytest.mark.parametrize('degree',['phd','research_master'])
@pytest.mark.parametrize('round_id,deadline',[('1','2026-07-19'),('2','2026-10-11'),('3','2027-01-17'),('4','2027-04-25')])
def test_exact_round_operands(degree,round_id,deadline,monkeypatch):
    from datetime import date
    def inspect(rules,facts,resolver,sources):
        assert rules[0]['expected']==date.fromisoformat(deadline).toordinal()
        assert facts['melbourne_application_complete_date']==date.fromisoformat(deadline).toordinal()
        return {'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_melbourne_2027_round(profile(degree,melbourne_scholarship_round=round_id,melbourne_application_complete_date=deadline))
    assert out['official_deadline_date']==deadline and out['scholarship_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('value,status',[('2027-01-17','satisfied'),('2027-01-18','violated'),(None,'unknown')])
def test_real_prolog_round_boundary(value,status):
    out=au.evaluate_melbourne_2027_round(profile('research_master',melbourne_scholarship_round='3',melbourne_application_complete_date=value))
    assert out['status']==status and out['reasoning_engine']=='swi_prolog'
    assert out['scholarship_eligibility']=='unknown'
