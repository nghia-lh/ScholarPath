"""Regression for actual UI-shaped data, not new scholarship policy."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.profile_evaluator import maastricht_programme_fact, get_actual_value
from backend.app.verified_catalog import get_verified_scholarships

NAME = 'MSc Health and Digital Transformation'
FIELD = 'maastricht_2027_programme'

def profile():
    return {'degree_level':'master_coursework', 'institutional_claims':{'maastricht_2027':{FIELD:NAME}},
            'academic_history':[{'degree_level':'bachelor','status':'completed','award_country':'Vietnam','completion_date':'2026-06-01','maastricht_education_route':'non_eea_university'}],
            'academic_tests':[{'exam':'GRE General','verbal':143,'quantitative':144,'analytical_writing':3}]}

@pytest.fixture
def capture(monkeypatch):
    calls=[]
    def fake(rules,facts,resolver,sources):
        calls.append((rules,facts,sources)); return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',fake)
    return calls

def test_scoped_ui_programme_reaches_existing_rules(capture):
    p=profile(); before=deepcopy(p)
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    assert out['programme_code']=='maastricht_hdt'
    assert any(r['code']=='maastricht_hdt' for r in out['available_courses'])
    assert 'maastricht_gre_score_component' in out and 'academic_entry_component' in out
    assert capture[-1][1]['gre_report_1_verbal']==143
    assert out['applicant_document_verification_required'] is False
    assert out['overall_admission_eligibility']=='unknown' and p==before

def test_scoped_conflict_does_not_activate_wrong_programme(capture):
    p=profile(); p[FIELD]='MSc Artificial Intelligence'
    out=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    assert not out['available_courses'] and 'academic_entry_component' not in out and not capture
    award=next(a for a in get_verified_scholarships() if a['id']==s.MAASTRICHT)
    rule=next(r for r in award['eligibility_rules'] if r.get('field')==FIELD)
    assert get_actual_value(p,rule) is None
    p.pop(FIELD); assert get_actual_value(p,rule)==NAME

def test_legacy_preview_is_not_an_award_declaration():
    p={FIELD:NAME}
    assert maastricht_programme_fact(p) is None
    assert maastricht_programme_fact(p,allow_legacy_readiness=True)==NAME
    for scoped in [{}, {FIELD:None}, {FIELD:123}, 'invalid']:
        p['institutional_claims']={'maastricht_2027':scoped}
        assert maastricht_programme_fact(p,allow_legacy_readiness=True) is None

def test_scoped_gre_whatif_reuses_same_programme(capture):
    p=profile(); q=deepcopy(p); q['academic_tests'][0]['verbal']=144
    rows=s.compare_programme_language(p,q)
    hdt=next(r for r in rows if r['course_code']=='maastricht_hdt')
    assert 'maastricht_gre_score_component' in hdt['reviewed_component_comparisons']
    assert hdt['scholarship_verdict_changed'] is False
    assert p['academic_tests'][0]['verbal']==143

@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
def test_real_ui_payload_gre_whatif():
    p=profile(); q=deepcopy(p); q['academic_tests'][0]['verbal']=144
    a=s.evaluate_academic_readiness(s.MAASTRICHT,p,'maastricht_hdt')
    b=s.evaluate_academic_readiness(s.MAASTRICHT,q,'maastricht_hdt')
    for out,expected in [(a,'violated'),(b,'satisfied')]:
        assert out['academic_entry_component']['reasoning_engine']=='swi_prolog'
        assert out['academic_entry_component']['status']==expected
        assert out['overall_admission_eligibility']=='unknown'
    hdt=next(r for r in s.compare_programme_language(p,q) if r['course_code']=='maastricht_hdt')
    pair=hdt['reviewed_component_comparisons']['academic_entry_component']
    assert pair['baseline']['status']=='violated' and pair['scenario']['status']=='satisfied'


from backend.app.scholarship_gpa_reference import GpaReferenceRequest, lookup_reference
from backend.app.verified_tree_bridge import _apply_official_griffith_gpa_reference

@pytest.mark.parametrize("scale,mark,threshold", [(4,2,2.4),(10,5,5.9),(100,50,58.4),(100,39.5,49.5)])
def test_original_scale_uses_official_threshold_not_fabricated_conversion(scale,mark,threshold):
    sid="griffith_international_academic_merit"
    p={"gpa":threshold,"gpa_scale":str(scale),"gpa_minimum_passing_grade":mark,"gpa_qualification_type":"tertiary","griffith_commencement_intake":"2027-T1"}
    r=lookup_reference(GpaReferenceRequest(scholarship_id=sid,original_gpa=threshold,original_scale=scale,minimum_passing_grade=mark,academic_cycle="2026-2027",qualification_type="tertiary"))
    assert r["original_scale_threshold"]==threshold and r["converted_gpa"] is None and r["eligibility_status"] is None
    rules=[{"field":"gpa","operator":"minimum","expected":4.5,"scale":"7.0","source_ids":["src_griffith_international_academic_merit"]}]
    result=_apply_official_griffith_gpa_reference(rules,p)
    assert result[0]["expected"]==threshold and result[0]["scale"]==str(scale)
    assert rules[0]["expected"]==4.5 and p["gpa"]==threshold
    assert "4.5/7" in result[0]["official_gpa_reference_note"]
    p["gpa_minimum_passing_grade"]=None
    assert _apply_official_griffith_gpa_reference(rules,p)==rules
    r=lookup_reference(GpaReferenceRequest(scholarship_id="griffith_vice_chancellor_international",original_gpa=threshold,original_scale=scale,minimum_passing_grade=mark))
    assert r["status"]=="no_verified_reference" and r["converted_gpa"] is None

@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('score,status',[(58.4,'satisfied'),(58.3,'violated')])
def test_real_prolog_original_100_scale(score,status):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    source="src_griffith_international_academic_merit"
    rule={"field":"gpa","operator":"minimum","expected":4.5,"scale":"7.0","verified":True,"source_ids":[source]}
    profile={"gpa":score,"gpa_scale":"100","gpa_minimum_passing_grade":50,"gpa_qualification_type":"tertiary","griffith_commencement_intake":"2027-T1"}
    result=evaluate_verified_tree([rule],profile,get_actual_value,{source},scholarship_id="griffith_international_academic_merit")
    assert result["status"]==status and result["conditions"][0]["actual"]==score and result["conditions"][0]["expected"]==58.4
