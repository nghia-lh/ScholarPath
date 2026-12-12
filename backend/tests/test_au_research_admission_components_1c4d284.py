import shutil
import pytest
from backend.app import research_it_2027_initial_release as au


def profile(records):
    return dict(degree_level='research_master', research_entry_cycle='2027', selected_verified_programme_id=au.MASTER_ROUTES[au.MONASH]['programme_id'], language_certificates=records)


def cert(kind='IELTS Academic', **kwargs):
    return {'certificate':kind,'score':'7','reading':'6','listening':'6','speaking':'6','writing':'6',**kwargs}


@pytest.mark.parametrize('record,expected',[
    (cert(),[6.5,6,6,6,6]),
    (cert('TOEFL iBT',test_date='2026-01-20',score='79',reading='13',listening='12',speaking='18',writing='21'),[79,13,12,18,21]),
    (cert('TOEFL iBT',test_date='2026-01-21',score='4',reading='3.5',listening='3',speaking='3.5',writing='4.5'),[4,3.5,3,3.5,4.5]),
])
def test_source_thresholds(record,expected,monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert sources == {au.MONASH_IT_ELP_SOURCE_ID}
        tree=rules[0]; assert tree['operator']=='any'
        group=tree['rules'][0]; assert group['operator']=='all'
        assert [x['expected'] for x in group['rules']]==expected
        assert all(resolver(facts,x) is not None for x in group['rules'])
        return {'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_monash_it_language_scores(profile([record]))
    assert out['status']=='satisfied' and out['overall_language_eligibility']=='unknown'
    assert out['overall_scholarship_eligibility']=='unknown'


@pytest.mark.parametrize('record',[cert('TOEFL iBT'),cert('TOEFL iBT',test_date='2026-01-20',test_year=2025),cert('IELTS General Training')])
def test_unsupported_test_not_compared(record,monkeypatch):
    monkeypatch.setattr(au,'evaluate_verified_tree',lambda *a,**k: pytest.fail('unsupported test'))
    assert au.evaluate_monash_it_language_scores(profile([record]))['status']=='unknown'


def test_no_cross_certificate_merge(monkeypatch):
    def inspect(rules,facts,resolver,sources):
        first,second=[g['rules'] for g in rules[0]['rules']]
        assert resolver(facts,first[1]) is None
        assert resolver(facts,second[2]) is None
        assert first[1]['field'] != second[1]['field']
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    assert au.evaluate_monash_it_language_scores(profile([cert(reading=True),cert(listening='')]))['status']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('records,status',[([cert()],'satisfied'),([cert(reading='5.5')],'violated'),([cert(reading='')],'unknown'),([cert(reading='5.5'),cert(writing='5.5')],'violated'),([cert(reading='5.5'),cert()],'satisfied')])
def test_real_prolog_language(records,status):
    out=au.evaluate_monash_it_language_scores(profile(records))
    assert out['status']==status and out['reasoning_engine']=='swi_prolog'
    assert out['overall_language_eligibility']=='unknown'


def melbourne(applied,completed='2027-01-17'):
    return dict(degree_level='research_master',selected_verified_programme_id=au.MASTER_ROUTES[au.MELBOURNE]['programme_id'],research_entry_cycle='2027',is_currently_enrolled_research=False,is_deferred_research=False,melbourne_scholarship_round='3',melbourne_application_complete_date=completed,has_applied_for_melbourne_research_degree=applied)


def test_consideration_separate_from_timing(monkeypatch):
    calls=[]
    def inspect(rules,facts,resolver,sources):
        calls.append(rules)
        if len(rules)==2: assert resolver(facts,rules[0]) is False
        return {'reasoning_engine':'swi_prolog','status':'satisfied' if len(rules)==1 else 'violated','conditions':[{} for _ in rules]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_melbourne_2027_round(melbourne(False))
    assert out['status']=='satisfied' and out['automatic_consideration']['status']=='violated'
    assert out['automatic_consideration']['overall_scholarship_eligibility']=='unknown'
    assert [len(r) for r in calls]==[1,2]


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('applied,completed,status',[(True,'2027-01-17','satisfied'),(False,'2027-01-17','violated'),(None,'2027-01-17','unknown'),(True,'2027-01-18','violated')])
def test_real_prolog_consideration(applied,completed,status):
    out=au.evaluate_melbourne_2027_round(melbourne(applied,completed))
    assert out['automatic_consideration']['status']==status
    assert out['scholarship_eligibility']=='unknown'
