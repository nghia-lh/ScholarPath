"""Reuse structured self-declarations; preserve the source-scoped Prolog tree."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as readiness
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_catalog import get_verified_scholarships
from backend.app.staged_what_if import compare_verified_what_if
from scripts.demo_mvp_prolog_1c4d235 import catalog_acceptance_cases, explanation_leaves

REAL = pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
AWARDS = {'griffith_guiprs':'has_guiprs_2027_honours_2a_or_equivalent',
          'griffith_guprs':'has_guprs_2027_first_class_honours'}

def record(**changes):
    return {'degree_level':'bachelor','status':'completed','award_country':'Australia',
            'australian_aqf8_honours':'yes','honours_classification':'Class IIA',**changes}

def leaf(sid):
    award=next(a for a in get_verified_scholarships() if a['id']==sid)
    def walk(nodes):
        for n in nodes:
            yield n
            if isinstance(n.get('rules'),list): yield from walk(n['rules'])
    return next(r for r in walk(award['eligibility_rules']) if r.get('field')==AWARDS[sid])

@pytest.mark.parametrize('changes',[{'status':'in_progress'},{'degree_level':'master'},
    {'award_country':'Vietnam'},{'australian_aqf8_honours':'no'}, {'honours_classification':''}])
def test_not_comparable_never_calls_prolog(monkeypatch, changes):
    monkeypatch.setattr(readiness,'_griffith_standard_research_paths',lambda *a,**k:pytest.fail('not a reviewed direct pathway'))
    assert readiness.direct_griffith_honours_fact({'academic_history':[record(**changes)]}) is None

def test_missing_source_blocks_structured_inference(monkeypatch):
    monkeypatch.setattr(readiness,'get_verified_sources',lambda:[])
    monkeypatch.setattr(readiness,'_griffith_standard_research_paths',lambda *a,**k:pytest.fail('untrusted source'))
    assert readiness.direct_griffith_honours_fact({'academic_history':[record()]}) is None

def test_resolver_scope_and_conflicts(monkeypatch):
    calls=[]
    def derived(profile, *, first_class):
        calls.append(first_class); return True
    monkeypatch.setattr(readiness,'direct_griffith_honours_fact',derived)
    sid='griffith_guiprs'; rule=leaf(sid); p={'academic_history':[record()]}
    before=deepcopy(p)
    assert get_actual_value(p,rule) is True
    assert p==before and calls==[False]
    assert get_actual_value(p, {**rule,'source_ids':['src_griffith_guprs']}) is None
    assert get_actual_value({**p,'institutional_claims':{sid:{AWARDS[sid]:False}}},rule) is None
    assert get_actual_value({**p,'institutional_claims':{sid:{AWARDS[sid]:'yes'}}},rule) is None
    assert get_actual_value(p,leaf('griffith_guprs')) is True and calls[-1] is True

@REAL
@pytest.mark.parametrize('sid,classification,expected',[
    ('griffith_guiprs','Class IIA',True),('griffith_guiprs','Class I',True),
    ('griffith_guprs','Class I',True),('griffith_guprs','Class IIA',None),
    ('griffith_guprs','First Class Honours',True)])
def test_direct_honours_real_prolog(sid,classification,expected):
    assert get_actual_value({'academic_history':[record(honours_classification=classification)]},leaf(sid)) is expected

@REAL
@pytest.mark.parametrize('sid',sorted(AWARDS))
def test_structured_honours_what_if_real(sid):
    base=next(p for a,label,p,_ in catalog_acceptance_cases() if a==sid and label=='structured_honours')
    snapshot=deepcopy(base); scenario=deepcopy(base)
    scenario['academic_history'][0]['honours_classification']='Class IIB'
    out=compare_verified_what_if(base,scenario,sid)
    assert out['reasoning_engine']=='swi_prolog' and out['baseline_prolog_status']=='satisfied'
    assert out['scenario_prolog_status']=='unknown' and out['eligibility_changed']
    assert out['changed_profile_fields']==['academic_history'] and base==snapshot
    assert 'no document upload' in out['note']

@REAL
@pytest.mark.parametrize('sid', sorted({s for s,_,_,_ in catalog_acceptance_cases()}))
def test_each_award_what_if_reexecutes_initial_tree(sid):
    rows={label:p for a,label,p,_ in catalog_acceptance_cases() if a==sid}
    before=deepcopy(rows['positive']); after=deepcopy(rows['mandatory_counterexample'])
    snapshot=deepcopy(before)
    result=compare_verified_what_if(before,after,sid)
    assert result['baseline_prolog_status']=='satisfied' and result['scenario_prolog_status']=='violated'
    assert result['reasoning_engine']=='swi_prolog' and result['eligibility_changed']
    assert before==snapshot and result['baseline_conditions'] and result['scenario_conditions']
