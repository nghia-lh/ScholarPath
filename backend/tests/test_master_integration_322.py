"""Batch 322: typed facts, real Prolog logic, transport, route and What-if scope."""
from copy import deepcopy
from itertools import product
import shutil

import pytest
from fastapi.testclient import TestClient
from backend.app import academic_background as ab, profile_evaluator as pe
from backend.app import scholarship_academic_readiness as ar, staged_what_if as wi
from backend.app import verified_tree_bridge as bridge
from backend.app.fact_identity import changed_profile_fields, same_json_fact
from backend.app.main import app
from backend.app.prolog_bridge import evaluate_requirements

SRC = 'test_source'


@pytest.mark.parametrize('a,b,equal', [
    (True, 1, False), (False, 0, False), (True, 'true', False),
    ({'a':[{'b':True}]},{'a':[{'b':1}]},False),
    ({'a':None},{},False), ([1,2],[2,1],False),
    ({'a':2,'b':False},{'b':False,'a':2.0},True),
    (0,0.0,True), (None,None,True),
])
def test_json_fact_identity(a,b,equal):
    assert same_json_fact(a,b) is equal


def test_change_detection_nested_booleans_and_presence():
    a={'institutional_claims':{'a':{'offer':True}},'gpa':3.5,'missing':None}
    b={'institutional_claims':{'a':{'offer':1}},'gpa':3.5,'other':None}
    assert changed_profile_fields(a,b)==['institutional_claims','missing','other']
    assert changed_profile_fields(a,deepcopy(a))==[]


def leaf(expected=True, operator='equals'):
    return {'field':'fact','expected':expected,'operator':operator,'source_ids':[SRC],'verified':True}


@pytest.mark.parametrize('expected,operator,actual,normalized', [
    (True,'equals',1,None),(False,'equals',0,None),(True,'equals','true',None),
    (False,'equals',False,False),(True,'equals',True,True),
    (3,'minimum',True,None),(['a','b'],'one_of',True,None),
    ([True,False],'one_of','false',None),([True,False],'one_of',False,False),
    ('a','equals','unknown',None),('a','equals','not_provided',None),
])
def test_typed_operand_compilation(expected,operator,actual,normalized):
    values={}
    expr=bridge._compile_rule(leaf(expected,operator),{'fact':actual},lambda p,r:p['fact'],{SRC},values,'x')
    assert same_json_fact(values['x'],normalized)
    assert expr['source_ids']==[SRC]


def test_wrong_actual_or_wrong_boolean_policy_echo_is_runtime_error(monkeypatch):
    monkeypatch.setattr(bridge.shutil,'which',lambda _: '/fake/swipl')
    for mutation in ('actual','expected','missing'):
        def broken(compiled,values):
            expr=deepcopy(compiled[0]['expr'])
            check={'id':compiled[0]['id'],'status':'unknown','actual':values['value_0'],'expression':expr}
            if mutation=='actual': check['actual']=1
            elif mutation=='expected': expr['value']=1
            else: check.pop('actual')
            return {'status':'unknown','reasoning_engine':'swi_prolog','checks':[check]}
        monkeypatch.setattr(bridge,'evaluate_requirements',broken)
        with pytest.raises(bridge.PrologResponseError):
            bridge.evaluate_verified_tree([leaf()],{'fact':True},lambda p,r:p['fact'],{SRC})


def test_transport_failure_returns_503_not_applicant_invalid(monkeypatch):
    def broken(*args,**kwargs):
        raise bridge.PrologResponseError('Synthetic response integrity failure')
    monkeypatch.setattr(ar,'evaluate_academic_readiness',broken)
    client=TestClient(app)
    response=client.post('/api/verified/scholarship-academic-readiness',json={'scholarship_id':ar.MONASH,'profile':{'degree_level':'bachelor'},'course_code':'monash_c2001'})
    assert response.status_code==503


@pytest.mark.parametrize('manual',[0,1,'false','true',False])
def test_invalid_or_conflicting_griffith_claim_not_overridden(manual):
    rule={'field':'is_griffith_excluded_programme','operator':'equals','expected':True,'source_ids':[pe.GRIFFITH_VC_SOURCE]}
    p={'institutional_claims':{'griffith':{'griffith_vc_programme_code':'5158','griffith_vice_chancellor_international':manual}}}
    assert pe.get_actual_value(p,rule) is None


def test_conflicting_boolean_context_not_coerced():
    p={'academic_history':[{'degree_level':'bachelor','status':'completed','field_of_study':'Computer Science'}]}
    context,conflicts=ab.reuse_degree_context(p,'bristol_cs_conversion',{'prior_degree_cs_related':1})
    assert context['prior_degree_cs_related'] is None
    assert conflicts==['prior_degree_cs_related']


@pytest.mark.parametrize('profile,status',[({},'degree_missing_or_outside_route'),({'degree_level':'master_coursework'},'degree_missing_or_outside_route'),({'degree_level':'bachelor','target_degree_level':'phd'},'degree_missing_or_outside_route')])
def test_selected_programme_scope_mismatch_does_not_call_prolog(monkeypatch,profile,status):
    def forbidden(*a,**kw): pytest.fail('out-of-scope route invoked Prolog')
    monkeypatch.setattr(ar,'evaluate_verified_tree',forbidden)
    out=ar.evaluate_academic_readiness(ar.MONASH,profile,'monash_c2001')
    assert out['programme_route_status']==status
    assert out['language_score_component']['reasoning_engine']=='not_evaluated'
    assert out['programme_entry_review']['full_admission_status']=='unknown'
    assert out['scholarship_verdict_changed'] is False


def test_missing_source_route_is_not_a_prolog_unknown(monkeypatch):
    sources=[s for s in ar.get_verified_sources() if s['id']!=ar.UNSW_COURSE_SOURCES['unsw_cs'][0]]
    monkeypatch.setattr(ar,'get_verified_sources',lambda:sources)
    out=ar.evaluate_academic_readiness('unsw_international_student_award',{'degree_level':'bachelor'},'unsw_cs')
    assert out['programme_route_status']=='route_evidence_unavailable'
    assert out['programme_entry_review']['component_statuses']=={}


def test_programme_whatif_does_not_drop_nested_type_change(monkeypatch):
    calls=[]
    def fake(sid,p,code,context=None):
        calls.append((sid,code,deepcopy(p)))
        return {'language_score_component':{'status':'unknown','reasoning_engine':'not_evaluated','conditions':[]}}
    monkeypatch.setattr(ar,'evaluate_academic_readiness',fake)
    a={'degree_level':'bachelor','programme_contexts':{'monash_c2001':{'moi_taught_examined_english':True}}}
    b=deepcopy(a);b['programme_contexts']['monash_c2001']['moi_taught_examined_english']=1
    original=deepcopy((a,b))
    rows=ar.compare_programme_language(a,b)
    assert rows and len(calls)==2*len(rows)
    assert (a,b)==original
    assert all(r['scholarship_verdict_changed'] is False for r in rows)


@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
def test_real_prolog_full_three_valued_truth_tables_and_typed_operands():
    # Expected values are independent truth tables, never used by the service.
    vals={'T':True,'F':False,'U':None}
    labels={'T':'satisfied','F':'violated','U':'unknown'}
    tables={'all':['T','F','U','F','F','F','U','F','U'],
            'any':['T','T','T','T','F','U','T','U','U'],
            'conditional':['T','F','U','T','T','T','U','U','U']}
    rules=[]; facts={}; expected=[]
    def item(v):
        field=f'v{len(facts)}';facts[field]=v
        return {'kind':'equals','field':field,'value':True}
    def add(expr,status):
        rules.append({'id':str(len(rules)), 'expr':expr}); expected.append(labels[status])
    for kind,table in tables.items():
        for (a,b),status in zip(product(vals,repeat=2),table):
            x,y=item(vals[a]),item(vals[b])
            expr={'kind':kind,'condition':x,'requirement':y} if kind=='conditional' else {'kind':kind,'items':[x,y]}
            add(expr,status)
    for v,status in zip(vals,('F','T','U')): add({'kind':'not','item':item(vals[v])},status)
    for a,b,c in product(vals,repeat=3):
        seq=(a,b,c)
        status='T' if seq.count('T')>=2 else 'F' if seq.count('F')>=2 else 'U'
        add({'kind':'at_least','count':2,'items':[item(vals[v]) for v in seq]},status)
    for v in (0,1,'true','false'):
        add(item(v),'U')
        add({'kind':'not','item':item(v)},'U')
    add({'kind':'any','items':[]},'U')
    add({'kind':'all','items':[]},'U')
    add({'kind':'at_least','count':3,'items':[item(True),item(True)]},'U')
    out=evaluate_requirements(rules,facts)
    assert out['reasoning_engine']=='swi_prolog'
    assert [r['status'] for r in out['checks']]==expected


@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
def test_live_transport_preserves_missing_actual_false_and_numeric():
    rules=[{'operator':'any','rules':[leaf(False),leaf(3,'minimum')]}]
    for v,status,actual in ((False,'satisfied',False),(4,'satisfied',4),(1,'violated',1),('unknown','unknown',None)):
        out=bridge.evaluate_verified_tree(rules,{'fact':v},lambda p,r:p['fact'],{SRC})
        # For integer 1 the boolean branch is unknown, so OR is unknown, not violated.
        if v==1 and type(v) is int: status='unknown'
        assert out['status']==status
        assert out['reasoning_engine']=='swi_prolog'
        assert same_json_fact(out['conditions'][0]['children'][0]['actual'], v if type(v) is bool else None)
        assert same_json_fact(out['conditions'][0]['children'][1]['actual'],actual if type(v) is int else None)
