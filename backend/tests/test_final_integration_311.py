"""Batch 311: scoped reviewed components, self-declared facts, funding safety."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s, verified_catalog
from backend.app.academic_background import reuse_degree_context
from backend.app.financial_feasibility import evaluate_financial_plan, FinancialPlanError, GRIFFITH_PAIR_SOURCE
from backend.app.decision_comparison import compare_decision_options
from backend.app.verified_tree_bridge import _compile_rule

REAL = pytest.mark.skipif(shutil.which('swipl') is None, reason='Actual SWI-Prolog required')

@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        for i,rule in enumerate(rules): _compile_rule(rule,facts,resolver,sources,{},f'r_{i}')
        calls.append((rules,deepcopy(facts),set(sources)))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls


def bristol(country='United Kingdom',classification='2:1'):
    return {'degree_level':'master_coursework','academic_history':[{'degree_level':'bachelor','status':'completed','field_of_study':'Economics','award_country':country,'honours_classification':classification}]}


def hdt(country='Netherlands',field='Data Science',day='2027-08-31'):
    return {'degree_level':'master_coursework','maastricht_2027_programme':'MSc Health and Digital Transformation','academic_history':[{'degree_level':'bachelor','status':'completed','field_of_study':field,'award_country':country,'maastricht_education_route':'dutch_university','completion_date':day}]}


@pytest.mark.parametrize('country,classification,expected',[('United Kingdom','2:1','2:1'),('UK','First Class Honours','first'),('United Kingdom','2:2','2:2'),('Vietnam','2:1',None),('UK','3.8/4',None)])
def test_bristol_grade_operands(country,classification,expected,capture):
    p=bristol(country,classification); original=deepcopy(p)
    out=s.evaluate_academic_readiness(s.BRISTOL,p,'bristol_cs_conversion',{'prior_degree_cs_related':False})
    rules,facts,refs=next(c for c in capture if 'bristol_standard_uk_class' in c[1])
    assert facts['bristol_standard_uk_class']==expected and rules[0]['expected']==['first','2:1']
    assert refs=={s.BRISTOL_COURSE_SOURCE}
    assert p==original and out['overall_admission_eligibility']=='unknown'
    assert ('country_entry_guidance' in out)==(country=='Vietnam')


@REAL
@pytest.mark.parametrize('country,classification,status',[('United Kingdom','2:1','satisfied'),('United Kingdom','2:2','violated'),('Vietnam','2:1','unknown')])
def test_real_bristol_standard_only(country,classification,status):
    out=s.evaluate_academic_readiness(s.BRISTOL,bristol(country,classification),'bristol_cs_conversion',{'prior_degree_cs_related':False})
    assert out['academic_entry_grade_component']['status']==status
    assert out['overall_admission_eligibility']=='unknown' and not out['scholarship_verdict_changed']


def test_multiple_bachelor_conflict():
    p=bristol(); p['academic_history'].append({**p['academic_history'][0],'field_of_study':'Software Engineering'})
    c,conflicts=reuse_degree_context(p,'bristol_cs_conversion',{'prior_degree_cs_related':False})
    assert c['prior_degree_cs_related'] is None and conflicts==['prior_degree_cs_related']


def test_maastricht_dutch_route_no_gre(capture):
    p=hdt(); original=deepcopy(p)
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    rules,facts,_=capture[-1]
    assert [r['field'] for r in rules]==['hdt_bachelor_award_date','hdt_dutch_listed_field']
    assert facts['hdt_dutch_listed_field']=='data science'
    assert rules[0]['expected']==20270831 and p==original
    assert out['programme_code']=='maastricht_hdt' and out['applicant_document_verification_required'] is False
    p=hdt(country='Vietnam'); s._maastricht_academic_skills(p); assert capture[-1][1]=={}
    p=hdt(field='Unlisted discipline'); s._maastricht_academic_skills(p); assert capture[-1][1]['hdt_dutch_listed_field'] is None


@REAL
@pytest.mark.parametrize('country,field,day,status',[('Netherlands','Data Science','2027-08-31','satisfied'),('Netherlands','Data Science','2027-09-01','violated'),('Netherlands','Unlisted discipline','2027-08-31','unknown'),('Vietnam','Data Science','2027-08-31','unknown')])
def test_real_dutch_route(country,field,day,status):
    assert s._maastricht_academic_skills(hdt(country,field,day))['status']==status


def pair():
    return {'currency':'AUD','costs':{'tuition':'45000','living':'40000'},'personal_budget':'0','stacking_assumption':'assume_permitted','griffith_standard_cycle':'2027','funding':[
        {'id':'griffith_guiprs','amount':'45000','component':'tuition','status':'awarded'},
        {'id':'griffith_guprs','amount':'38500','component':'living','status':'prospective'}]}


def test_griffith_standard_concurrent_scenario_not_packaged():
    p=pair(); old=deepcopy(p); result=evaluate_financial_plan(p)
    assert result['current_awards_user_reported']['remaining_gap']=='40000.00'
    assert result['hypothetical_including_prospective_awards']['remaining_gap']=='1500.00'
    assert result['reviewed_combination_rule']['source_id']==GRIFFITH_PAIR_SOURCE
    assert 'NOT the independent sponsorship' in result['reviewed_combination_rule']['scope']
    assert result['eligible_or_awarded_by_scholarpath'] is False and p==old
    # The explicit reviewed scenario never changes the old default behavior.
    p.pop('griffith_standard_cycle'); p['stacking_assumption']='unverified'
    assert result['reviewed_combination_rule'] and evaluate_financial_plan(p)['reviewed_combination_rule'] is None
    assert evaluate_financial_plan(p)['hypothetical_including_prospective_awards']['remaining_gap']=='40000.00'


@pytest.mark.parametrize('change',['currency','cycle','wrong_stipend','wrong_fee','extra','not_explicit'])
def test_griffith_standard_pair_limits(change):
    p=pair()
    if change=='currency':p['currency']='USD'
    if change=='cycle':p['griffith_standard_cycle']='2028'
    if change=='wrong_stipend':p['funding'][1]['amount']='39000'
    if change=='wrong_fee':p['funding'][0]['amount']='44000'
    if change=='extra':p['funding'].append({'id':'extra','amount':'100','component':'living','status':'prospective'})
    if change=='not_explicit':p['stacking_assumption']='unverified'
    with pytest.raises(FinancialPlanError):evaluate_financial_plan(p)


def test_griffith_pair_source_and_comparison(monkeypatch):
    p=pair(); out=compare_decision_options({'currency':'AUD','personal_budget':'0','ranking_mode':'financial_only','options':[{'id':'pair',**p},{'id':'self','costs':p['costs'],'funding':[]}]})
    assert out['alternatives'][0]['hypothetical']['remaining_gap']=='1500.00'
    assert out['alternatives'][0]['reviewed_combination_rule']['source_id']==GRIFFITH_PAIR_SOURCE
    sources=verified_catalog.get_verified_sources();monkeypatch.setattr(verified_catalog,'get_verified_sources',lambda:[r for r in sources if r['id']!=GRIFFITH_PAIR_SOURCE])
    with pytest.raises(FinancialPlanError,match='official source'):evaluate_financial_plan(p)
