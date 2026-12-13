"""Batch 324: evidence-independent credit operands; Prolog owns comparisons."""
from copy import deepcopy
import shutil
import pytest
from backend.app.academic_background import CreditLowerBound, resolve_subject_credits
from backend.app.profile_evaluator import get_actual_value
from backend.app import verified_tree_bridge as bridge
from backend.app import scholarship_followup_service as followup
from backend.app.verified_partial_preview import _unresolved_staged_inputs
from backend.app.qualification_dates import test_date_comparable as comparable_date
from backend.app.research_profile import publication_counts, research_inventory
from backend.app.prolog_bridge import evaluate_requirements

SRC = 'synthetic_test_source'

def credit_rule(operator='minimum', expected=15, **extras):
    return dict(field='completed_subject_credits', subject_code='math', credit_system='ECTS',
                operator=operator, expected=expected, verified=True, source_ids=[SRC], **extras)

def profile(credits=6, complete=False):
    return {'coursework':[dict(course_id='M1', subject_code='math', credit_system='ECTS', credits=credits, status='completed')],
            'coursework_complete':complete}

@pytest.mark.parametrize('op,threshold',[('minimum',0),('minimum',100),('maximum',0),('maximum',100)])
def test_partial_credit_fact_independent_of_policy(op, threshold):
    p = profile(); original = deepcopy(p)
    assert resolve_subject_credits(p, credit_rule(op, threshold)) == CreditLowerBound(6)
    values = {}
    expr = bridge._compile_rule(credit_rule(op,threshold), p, get_actual_value, {SRC}, values, 'x')
    assert values == {'x':6}
    assert expr['actual_is_lower_bound'] is True
    assert p == original

@pytest.mark.parametrize('complete',[True,False])
def test_exact_versus_partial_transport(complete):
    values={}
    expr=bridge._compile_rule(credit_rule(),profile(6,complete),get_actual_value,{SRC},values,'x')
    assert expr.get('actual_is_lower_bound',False) is (not complete)
    assert values['x']==6

@pytest.mark.parametrize('op,credits,complete,expected,status',[
    ('minimum',6,False,15,'unknown'),('minimum',15,False,15,'satisfied'),
    ('minimum',6,True,15,'violated'),('maximum',6,False,15,'unknown'),
    ('maximum',15,False,15,'unknown'),('maximum',16,False,15,'violated'),
    ('maximum',15,True,15,'satisfied'),('maximum',16,True,15,'violated'),
])
@pytest.mark.skipif(shutil.which('swipl') is None, reason='Real SWI-Prolog required')
def test_real_prolog_credit_bounds(op,credits,complete,expected,status):
    result=bridge.evaluate_verified_tree([credit_rule(op,expected)],profile(credits,complete),get_actual_value,{SRC})
    row=result['conditions'][0]
    assert result['reasoning_engine']=='swi_prolog' and row['status']==status
    if not complete:
        assert row['observed_lower_bound']==credits and row['actual_is_lower_bound'] is True
        assert row['actual']==(None if status=='unknown' else credits)
    else:
        assert row['actual']==credits and 'observed_lower_bound' not in row

@pytest.mark.skipif(shutil.which('swipl') is None, reason='Real SWI-Prolog required')
@pytest.mark.parametrize('kind,value,actual,status',[
    ('equals',6,6.0,'satisfied'),('equals',6.0,6,'satisfied'),('equals',6,'6','violated'),
    ('equals',1,True,'unknown'),('in',[6],6.0,'satisfied'),('in',[False],0,'unknown'),
    ('in',[6.0],6,'satisfied'),('in',[7],6.0,'violated'),
])
def test_real_prolog_numeric_identity(kind,value,actual,status):
    expression={'kind':kind,'field':'f',('values' if kind=='in' else 'value'):value}
    result=evaluate_requirements([{'id':'q','expr':expression}],{'f':actual})
    assert result['checks'][0]['status']==status


def test_partial_credit_still_requests_missing_coursework():
    r=credit_rule(); e={'field':r['field'],'operator':'minimum','status':'unknown'}
    assert not followup._has_comparable_input(profile(),r)
    item=_unresolved_staged_inputs([r],[e],profile())[0]
    assert item['input_state']=='missing_or_not_comparable'
    assert item['credit_system']=='ECTS'


def test_distinct_credit_systems_not_deduplicated():
    a=credit_rule(); b={**a,'credit_system':'US'}
    e={'field':a['field'],'operator':'minimum','status':'unknown'}
    assert [r['credit_system'] for r in _unresolved_staged_inputs([a,b],[e,e],{})]==['ECTS','US']


def test_later_scope_occurrence_keeps_priority():
    a={'field':'nationality','operator':'equals','expected':'Vietnam','source_ids':[SRC]}
    b={'field':'degree_level','operator':'equals','expected':'bachelor','source_ids':[SRC]}
    e={'field':'nationality','operator':'equals','status':'unknown'}
    c={'operator':'conditional','condition':a,'rule':b}
    ce={'operator':'conditional','status':'unknown','applicability':'unknown','children':[e,{'field':'degree_level','operator':'equals','status':'unknown'}]}
    items=_unresolved_staged_inputs([a,c],[e,ce],{})
    assert len(items)==1 and items[0]['is_applicability_prerequisite'] is True

@pytest.mark.parametrize('record,rule',[
    ({'test_date':'2025-06-01','test_year':2024},{'test_date_not_before':'2025-01-01'}),
    ({'test_date':'2025-06-01','test_year':True},{'test_date_not_before':'2025-01-01'}),
    ({'test_date':'2025-06-01'},{'test_date_not_before':'invalid'}),
    ({'test_date':'2025-06-01'},{'test_date_not_before':'2026-01-01','test_date_not_after':'2025-01-01'}),
])
def test_invalid_date_context_does_not_authorize_score(record,rule):
    assert not comparable_date(record,rule)


def test_partial_report_is_supplied_not_duplicate_question():
    r={'field':'language_certificates','certificate':'IELTS Academic'}
    assert followup._supplied_input_for_rule({'language_certificates':[{'certificate':'IELTS Academic','listening':7}]},r)
    assert not followup._supplied_input_for_rule({'language_certificates':[{'certificate':'TOEFL iBT','listening':25}]},r)


def test_duplicate_doi_url_and_title_variants():
    a={'title':'First paper','status':'published','doi':'10.1000/ABC'}
    b={'title':'Different spelling','status':'accepted','paper_url':'https://doi.org/10.1000/abc'}
    assert publication_counts({'research_papers':[a,b]}) is None
    assert publication_counts({'research_papers':[a,{'title':' First   PAPER ','status':'published'}]}) is None
    assert publication_counts({'research_papers':[{**a,'paper_url':'https://doi.org/10.1000/OTHER'}]}) is None
    assert followup._supplied_input_for_rule({'research_papers':[a,b]}, {'field':'research_papers_published_count'})


def test_rank_context_not_an_eligibility_fact_or_required_input():
    p={'research_papers':[{'title':'A','status':'published','venue_type':'journal','ranking_system':'core','ranking':'A*','indexing':'Scopus'}]}
    counts=publication_counts(p)
    assert counts['research_papers_published_count']==1 and len(counts)==3
    row=research_inventory(p)['papers'][0]
    assert row['ranking']=='A*' and row['indexing']=='Scopus'
    assert row['ranking_metadata_status']=='self-reported; incomplete or incompatible'
    assert research_inventory({'research_papers':[None]})['papers'] is None
