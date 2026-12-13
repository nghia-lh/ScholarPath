"""Share positive Griffith research qualification reasoning between programme and award."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as ar, profile_evaluator as pe
from scripts.audit_final_traceability_304 import leaves
from scripts.demo_mvp_prolog_1c4d235 import catalog_acceptance_cases
from backend.app.verified_catalog import get_verified_scholarships
from backend.app.staged_what_if import compare_verified_what_if
REAL = pytest.mark.skipif(not shutil.which('swipl'), reason='SWI-Prolog required')
GUIPRS='griffith_guiprs'; GUPRS='griffith_guprs'
EQ='has_guiprs_2027_honours_2a_or_equivalent'; FIRST='has_guprs_2027_first_class_honours'; MASTER='has_guprs_2027_significant_research_masters'
def degree(**changes):
    return {'degree_level':'master','status':'completed','institution':'Griffith University','award_country':'Australia','gpa':6,'gpa_scale':7,'thesis_grade':6,'thesis_grade_scale':7,'research_component_cp':40,'examined_independent_research':True,**changes}
def rule(sid, field):
    row=next(r for r in get_verified_scholarships() if r['id']==sid)
    return next(r for _,r in leaves(row['eligibility_rules']) if r['field']==field)
@pytest.mark.parametrize('change',[{'award_country':'Vietnam'},{'institution':'Other University'},{'status':'in_progress'},{'degree_level':'bachelor'},{'award_country':True}])
def test_wrong_record_never_proves_equivalence(monkeypatch,change):
    monkeypatch.setattr(ar,'_griffith_standard_research_paths',lambda *a,**k:pytest.fail('Wrong record reached engine'))
    assert ar.griffith_master_qualification_fact({'academic_history':[degree(**change)]}) is None
@pytest.mark.parametrize('change',[{'country':'Vietnam'},{'status':'unreviewed'},{'url':'https://example.edu'},{'source_type':'community_forum'}])
def test_untrusted_equivalence_source_blocks(monkeypatch,change):
    sources=ar.get_verified_sources(); next(r for r in sources if r['id']==ar.GRIFFITH_EQUIVALENCE[0]).update(change)
    monkeypatch.setattr(ar,'get_verified_sources',lambda:sources)
    monkeypatch.setattr(ar,'_griffith_standard_research_paths',lambda *a,**k:pytest.fail('Wrong source reached engine'))
    assert ar.griffith_master_qualification_fact({'academic_history':[degree()]}) is None

def test_reuses_exact_record_and_correct_award_clause(monkeypatch):
    calls=[]
    def engine(p,*,first_class):
        calls.append((deepcopy(p),first_class));return {'reasoning_engine':'swi_prolog','status':'satisfied'}
    monkeypatch.setattr(ar,'_griffith_standard_research_paths',engine)
    p={'academic_history':[degree(),degree(institution='Other University')]}; original=deepcopy(p)
    assert pe.get_actual_value(p,rule(GUIPRS,EQ)) is True
    assert pe.get_actual_value(p,rule(GUPRS,MASTER)) is True
    assert pe.get_actual_value(p,rule(GUPRS,FIRST)) is None
    assert calls==[({'academic_history':[degree()]},False),({'academic_history':[degree()]},True)] and p==original
    assert pe.get_actual_value({**p,'institutional_claims':{GUIPRS:{EQ:False}}},rule(GUIPRS,EQ)) is None
    assert pe.get_actual_value({**p,'institutional_claims':{GUPRS:{MASTER:1}}},rule(GUPRS,MASTER)) is None
    assert pe.get_actual_value(p,{**rule(GUPRS,MASTER),'source_ids':['other']}) is None

def test_conflicting_country_same_across_readiness_and_award(monkeypatch):
    calls=[]
    def engine(rules,facts,*args):
        calls.append(facts);return ar._empty_component()
    monkeypatch.setattr(ar,'evaluate_verified_tree',engine)
    p={'academic_history':[degree(award_country='Vietnam')]}
    ar._research_qualification_component(p);ar._griffith_standard_research_paths(p)
    assert calls==[{},{}]
    assert ar.griffith_master_qualification_fact(p) is None

@REAL
@pytest.mark.parametrize('first,changes,expected',[(False,{'gpa':5.5},True),(True,{'gpa':5.5},None),(True,{},True),(False,{'thesis_grade':5.9},None),(False,{'research_component_cp':20},None),(False,{'research_component_cp':None,'research_component_fte_semesters':1},True),(True,{'examined_independent_research':False},None),(False,{'gpa_scale':4},None)])
def test_live_master_equivalence(first,changes,expected):
    assert ar.griffith_master_qualification_fact({'academic_history':[degree(**changes)]},first_class=first) is expected

@REAL
def test_no_cross_record_research_grade_and_duration():
    assert ar.griffith_master_qualification_fact({'academic_history':[degree(gpa=5),degree(research_component_cp=20)]}) is None

@REAL
@pytest.mark.parametrize('sid,field,threshold',[(GUIPRS,EQ,5.5),(GUPRS,MASTER,6)])
def test_full_award_and_whatif_reuse_live(sid,field,threshold):
    base=deepcopy(next(p for a,label,p,_ in catalog_acceptance_cases() if a==sid and label=='positive'))
    claims=base['institutional_claims'][sid];claims.pop(field,None)
    if sid==GUPRS: claims[FIRST]=False
    base['academic_history']=[degree(gpa=threshold)]
    after=deepcopy(base);after['academic_history'][0]['gpa']=threshold-.1
    result=compare_verified_what_if(base,after,sid)
    assert result['baseline_prolog_status']=='satisfied' and result['scenario_prolog_status']=='unknown'
    assert result['changed_profile_fields']==['academic_history'] and result['reasoning_engine']=='swi_prolog'
