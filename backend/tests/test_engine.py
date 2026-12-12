from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.engine import evaluate, evaluate_set, cost_of

CLIENT = TestClient(app)
BASE = {'nationality':'Vietnam','degree_level':'bachelor','degree_field':'computer_science','gpa':3.5,'ielts':7.0,'toefl':None,'research_years':0,'budget_usd':30000,'target_level':'master'}

def test_missing_language_is_unknown():
    assert evaluate({'kind':'min','field':'ielts','value':6.5}, {**BASE,'ielts':None})['status']=='unknown'

def test_or_accepts_toefl():
    expr={'kind':'any','items':[{'kind':'min','field':'ielts','value':7.5},{'kind':'min','field':'toefl','value':90}]}
    assert evaluate(expr,{**BASE,'toefl':100})['status']=='satisfied'

def test_or_unknown_vs_violated():
    expr={'kind':'any','items':[{'kind':'min','field':'ielts','value':7.5},{'kind':'min','field':'toefl','value':90}]}
    assert evaluate(expr,BASE)['status']=='unknown'
    assert evaluate(expr,{**BASE,'toefl':75})['status']=='violated'

def test_paper_cannot_compensate_degree():
    reqs=[{'id':'degree','expr':{'kind':'degree_at_least','level':'bachelor'}}, {'id':'gpa','expr':{'kind':'min','field':'gpa','value':3.0}}]
    result=evaluate_set(reqs,{**BASE,'degree_level':'high_school','gpa':4.0,'papers':10})
    assert result['status']=='ineligible'

def test_no_nationality_restriction_means_not_auto_rejected():
    reqs=[{'id':'gpa','expr':{'kind':'min','field':'gpa','value':3.0}}]
    assert evaluate_set(reqs,{**BASE,'nationality':'Japan'})['status']=='eligible'

def test_what_if_does_not_mutate_profile():
    payload={'profile':BASE,'changes':{'ielts':7.5}}
    result=CLIENT.post('/api/analyze',json=payload)
    assert result.status_code==200, result.text
    data=result.json()
    assert data['profile']['ielts']==7.0
    assert data['what_if']['profile_persisted'] is False
    # No Python inference is allowed when SWI-Prolog is absent.
    from shutil import which
    if which('swipl'):
        assert any(x['program_id']=='demo_cs_msc' for x in data['what_if']['differences'])
    else:
        assert data['what_if']['differences'] == []

def test_catalog_is_marked_synthetic():
    response=CLIENT.get('/api/catalog')
    assert response.status_code==200
    assert 'synthetic' in response.json()['notice']

def test_analyze_exposes_reasoning():
    response=CLIENT.post('/api/analyze',json={'profile':BASE})
    assert response.status_code==200, response.text
    opts=response.json()['options']
    assert opts and opts[0]['admission']['checks']
    assert all(opt['data_status']=='synthetic_demo_not_real' for opt in opts)

def test_invalid_input_rejected():
    response=CLIENT.post('/api/analyze',json={'profile':{**BASE,'ielts':20}})
    assert response.status_code==422

def test_invalid_what_if_rejected():
    response=CLIENT.post('/api/analyze',json={'profile':BASE,'changes':{'ielts':20}})
    assert response.status_code==422
