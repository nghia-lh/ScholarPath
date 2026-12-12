import shutil
from datetime import date
import pytest
from backend.app import research_it_2027_initial_release as au


def profile(**kw):
    return {**dict(degree_level='phd', research_entry_cycle='2027',
        selected_verified_programme_id=au.POLICIES[au.MONASH]['programme_id'],
        research_study_mode='full_time',research_campus='Clayton',
        is_international_student=True,is_currently_enrolled_research=False,is_deferred_research=False,
        monash_proposed_commencement_date='2027-07-01',monash_application_submitted_date='2027-02-01',language_certificates=[cert()]),**kw}


def cert(**kw):
    return {**dict(certificate='IELTS Academic',score='7',reading='6',listening='6',speaking='6',writing='6',test_date='2026-07-01',test_centre='official_centre'),**kw}


@pytest.mark.parametrize('kind,limits,scores',[
    ('PTE Academic',[58,50,50,50,50],['58','50','50','50','50']),
    ('Cambridge C1 Advanced',[176,169,169,169,169],['176','169','169','169','169'])])
def test_new_score_and_validity_rules(kind,limits,scores,monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert sources=={au.MONASH_IT_ELP_SOURCE_ID}
        leaves=rules[0]['rules'][0]['rules']
        assert [r['expected'] for r in leaves[:5]]==limits
        assert [resolver(facts,r) for r in leaves[5:]]==[True,date(2026,7,1).toordinal(),date(2026,7,1).toordinal(),date(2026,7,1).toordinal()]
        assert leaves[6]['expected']==date(2025,7,2).toordinal()
        assert leaves[7]['expected']==date(2027,7,1).toordinal()
        return {'status':'satisfied','reasoning_engine':'swi_prolog','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    c=cert(certificate=kind,**dict(zip(('score','reading','listening','speaking','writing'),scores)))
    out=au.evaluate_monash_it_language_scores(profile(language_certificates=[c]),include_validity=True)
    assert out['status']=='satisfied' and out['overall_scholarship_eligibility']=='unknown'


def test_joint_scope_preserved(monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert sources=={au.MONASH_JOINT_SOURCE_ID}
        assert rules[0]['expected']=='monash_home'
        assert resolver(facts,rules[0])=='monash_host'
        return {'status':'violated','reasoning_engine':'swi_prolog','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_research_it_bounded_initial(au.MONASH,profile(monash_joint_award_role='monash_host'))
    assert out['status']=='unknown' and out['evaluation_performed'] is False
    assert out['joint_home_role_preview']['status']=='violated'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('changes,expected',[
    ({},'satisfied'),({'test_date':'2025-07-01'},'violated'),({'test_date':'2025-07-02'},'satisfied'),
    ({'test_date':'2027-07-02'},'violated'),({'test_centre':'home_or_online'},'violated'),
    ({'test_centre':''},'unknown'),({'test_date':''},'unknown'),({'test_year':2025},'unknown'),
    ({'reading':'5.5'},'violated')])
def test_real_validity(changes,expected):
    out=au.evaluate_monash_it_language_scores(profile(language_certificates=[cert(**changes)]),include_validity=True)
    assert out['status']==expected and out['reasoning_engine']=='swi_prolog'
    assert out['overall_language_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('role,claim,expected',[('monash_home',None,'satisfied'),('monash_host',None,'violated'),('unknown',None,'unknown'),('monash_home',False,'unknown')])
def test_real_joint(role,claim,expected):
    out=au.evaluate_research_it_bounded_initial(au.MONASH,profile(monash_joint_award_role=role,is_monash_mgs_joint_research_with_monash_home_institution=claim))
    assert out['joint_home_role_preview']['status']==expected
    assert out['overall_catalog_scholarship_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('claim,changes,expected',[(None,{},'eligible'),(False,{},'unknown'),(None,{'test_centre':'home_or_online'},'unknown'),(True,{'test_centre':'home_or_online'},'eligible')])
def test_real_bounded_language_fact(claim,changes,expected):
    out=au.evaluate_research_it_bounded_initial(au.MONASH,profile(meets_monash_mgs_english_proficiency=claim,language_certificates=[cert(**changes)]))
    assert out['status']==expected
    assert out['overall_catalog_scholarship_eligibility']=='unknown'
