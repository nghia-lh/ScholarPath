from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s


def hdt(route='professional_bachelor',country='Vietnam',**extra):
    return {'degree_level':'master_coursework','maastricht_2027_programme':'MSc Health and Digital Transformation',
            'academic_history':[{'degree_level':'bachelor','status':'completed','award_country':country,'completion_date':'2026-06-01','maastricht_education_route':route,'thesis_completed':'yes','maastricht_relevant_additional_ects':12,**extra}]}


def report(v=144,q=144,w=3):
    return {'exam':'GRE General','verbal':v,'quantitative':q,'analytical_writing':w}


@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        calls.append((rules,facts,sources))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls


def test_hdt_route_and_same_report_operands(capture):
    p=hdt(); p['academic_tests']=[report(143,145),report(145,143)]
    original=deepcopy(p)
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    rules,facts,sources=capture[-1]
    assert rules[0]['expected']==20270831
    assert rules[1]['operator']=='any'
    pro,non,eea=rules[1]['rules']
    checklist,gre=pro['rules'][1]['rules']
    assert [r['expected'] for r in checklist['rules']]==[True,12]
    assert gre==non['rules'][1] and len(gre['rules'])==2
    assert facts['gre_report_1_verbal']==143 and facts['gre_report_2_quantitative']==143
    assert s.MAASTRICHT_GRE[0] in sources and s.MAASTRICHT_SOURCE in sources
    assert out['programme_code']=='maastricht_hdt' and not out['scholarship_verdict_changed'] and p==original


@pytest.mark.parametrize('route,country',[('non_eea_university','France'),('eea_university','Vietnam'),('non_eea_university','Switzerland'),('','Vietnam')])
def test_hdt_uncertain_route_fails_closed(route,country,capture):
    s._maastricht_academic_skills(hdt(route,country))
    assert capture[-1][0][0]['field']=='hdt_route_resolved' and capture[-1][1]=={}


def test_hdt_completed_master_alternate_and_multiple_bachelors(capture):
    p=hdt('non_eea_university'); p['academic_history'].append({'degree_level':'master','status':'completed'})
    s._maastricht_academic_skills(p); assert capture[-1][1]=={}
    p['academic_history']=[p['academic_history'][0],deepcopy(p['academic_history'][0])]
    s._maastricht_academic_skills(p); assert capture[-1][1]=={}


@pytest.mark.parametrize('country,basis,expected',[('Vietnam','ordinary','ordinary'),('China','china_non_211','china_non_211'),('China','ordinary',None),('Vietnam','china_211',None)])
def test_unsw_wam_operands(country,basis,expected,capture):
    p=hdt(country=country,unsw_wam_basis=basis,unsw_comparable_wam='68',gpa=3.9,gpa_scale=4)
    s._unsw_mit_grade_component(p)
    rules,facts,_=capture[-1]
    assert facts['unsw_wam_group']==expected
    assert facts['unsw_wam']==(68 if expected else None)
    assert [b['rules'][1]['expected'] for b in rules[0]['rules']]==[65,70]
    del p['academic_history'][0]['unsw_comparable_wam']; s._unsw_mit_grade_component(p)
    assert capture[-1][1]['unsw_wam'] is None


def test_griffith_class_i_distinct_from_iia(capture):
    p={'degree_level':'phd','academic_history':[{'degree_level':'master','status':'completed','institution':'Griffith University','gpa':5.8,'gpa_scale':7,'thesis_grade':6,'thesis_grade_scale':7}]}
    for award,threshold in [('griffith_guprs',6),('griffith_guiprs',5.5)]:
        out=s.evaluate_academic_readiness(award,p)
        assert out['research_qualification_component']['status']=='unknown'
        assert capture[-1][0][0]['rules'][0]['rules'][0]['expected']==threshold


@pytest.mark.parametrize('day,expected',[('2025-08-06',(58,50,50,50,50)),('2025-08-07',(55,47,47,47,47)),(None,None)])
def test_griffith_pte_policy_by_date(day,expected):
    policy=s._report_policy({'certificate':'PTE Academic','test_date':day},'griffith')
    assert (policy[1] if policy else None)==expected
    assert s._report_policy({'certificate':'Cambridge C2 Proficiency'},'griffith')[1]==(176,169,169,169,169)


def test_hdt_whatif_includes_academic_tests(capture):
    a=hdt(); a['academic_tests']=[report(143)]
    b=deepcopy(a); b['academic_tests']=[report()]
    rows=s.compare_programme_language(a,b)
    row=next(r for r in rows if r['course_code']=='maastricht_hdt')
    assert 'maastricht_gre_score_component' in row['reviewed_component_comparisons'] and not row['scholarship_verdict_changed']


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('route,ects,gre,expected',[('professional_bachelor',12,report(143),'satisfied'),('professional_bachelor',11,report(),'satisfied'),('professional_bachelor',11,report(143),'violated'),('non_eea_university',12,report(143),'violated'),('non_eea_university',12,report(),'satisfied')])
def test_real_hdt(route,ects,gre,expected):
    p=hdt(route,maastricht_relevant_additional_ects=ects);p['academic_tests']=[gre]
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    assert out['academic_entry_component']['status']==expected
    assert out['overall_admission_eligibility']=='unknown'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('country,basis,wam,expected',[('Vietnam','ordinary',65,'satisfied'),('China','china_non_211',69,'violated'),('China','china_non_211',70,'satisfied'),('China','ordinary',70,'unknown')])
def test_real_unsw(country,basis,wam,expected):
    p=hdt(country=country,unsw_wam_basis=basis,unsw_comparable_wam=wam)
    out=s.evaluate_academic_readiness('unsw_international_scientia_coursework',p,'unsw_mit',{})
    assert out['academic_entry_component']['status']==expected
    assert out['overall_admission_eligibility']=='unknown'
