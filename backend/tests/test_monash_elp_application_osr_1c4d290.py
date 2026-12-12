"""Dated certificate prerequisites; no report upload or catalog release."""
from datetime import date
import shutil
import pytest
from backend.app import research_it_2027_initial_release as au


def profile(certificate=None, **changes):
    return {**dict(degree_level='phd', research_entry_cycle='2027',
        selected_verified_programme_id=au.POLICIES[au.MONASH]['programme_id'],
        monash_proposed_commencement_date='2027-07-01',
        monash_application_submitted_date='2027-02-01',
        language_certificates=[certificate or cert()]), **changes}


def cert(**changes):
    return {**dict(certificate='IELTS Academic', score='7',reading='6',listening='7',
        speaking='7',writing='7',test_date='2026-12-01',test_centre='official_centre'), **changes}


def osr(**changes):
    return cert(**{'certificate':'IELTS Academic One Skill Retake','retake_date':'2027-01-10',**changes})


def test_prolog_gets_both_dates_and_uses_original_validity(monkeypatch):
    def inspect(rules, facts, resolver, sources):
        assert rules[0]['operator']=='any'
        children=rules[0]['rules'][0]['rules']
        assert [r['expected'] for r in children[:5]]==[6.5,6,6,6,6]
        leaves={r['field'].split('_1_',1)[1]:r for r in children}
        assert resolver(facts,leaves['test_within_two_years'])==date(2026,12,1).toordinal()
        assert leaves['test_within_two_years']['expected']==date(2025,7,2).toordinal()
        assert resolver(facts,leaves['test_not_after_application'])==date(2027,1,10).toordinal()
        assert leaves['test_not_after_application']['expected']==date(2027,2,1).toordinal()
        assert leaves['retake_within_sixty_days']['expected']==date(2026,12,1).toordinal()+60
        assert sources=={au.MONASH_IT_ELP_SOURCE_ID,au.MONASH_OSR_SOURCE_ID}
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    result=au.evaluate_monash_it_language_scores(profile(osr()),include_validity=True)
    assert result['status']=='unknown' and result['overall_scholarship_eligibility']=='unknown'


def test_no_application_date_is_explicitly_unknown(monkeypatch):
    def inspect(rules,facts,resolver,sources):
        leaf=rules[0]['rules'][0]['rules'][-1]
        assert leaf['field'].endswith('application_date_known')
        assert resolver(facts,leaf) is None
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    assert au.evaluate_monash_it_language_scores(profile(monash_application_submitted_date=None),include_validity=True)['status']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('certificate,changes,expected',[
    (cert(),{},'satisfied'),
    (cert(test_date='2027-03-01'),{},'violated'),
    (cert(),{'monash_application_submitted_date':None},'unknown'),
    (osr(),{},'satisfied'),
    (osr(retake_date=None),{},'unknown'),
    (osr(retake_date='2026-11-30'),{},'violated'),
    (osr(retake_date='2027-01-30'),{},'satisfied'),
    (osr(retake_date='2027-01-31'),{},'violated'),
    (osr(retake_date='2027-01-10'),{'monash_application_submitted_date':'2027-01-09'},'violated'),
    (osr(test_date='2025-07-01',retake_date='2025-07-15'),{},'violated'),
    (osr(test_date=None),{},'unknown'),
])
def test_actual_swipl(certificate,changes,expected):
    out=au.evaluate_monash_it_language_scores(profile(certificate,**changes),include_validity=True)
    assert out['status']==expected and out['reasoning_engine']=='swi_prolog'
    assert out['overall_scholarship_eligibility']=='unknown'


def test_general_training_not_inferred_as_academic():
    out=au.evaluate_monash_it_language_scores(profile(cert(certificate='IELTS General Training')))
    assert out['status']=='unknown' and out['reasoning_engine']=='not_evaluated'
