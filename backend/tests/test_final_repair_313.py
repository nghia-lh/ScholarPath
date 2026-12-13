"""Final scope and self-reported TOEFL consistency regression."""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.verified_tree_bridge import _compile_rule

SID='unsw_international_student_award'
CTX={'commencement_date':'2027-02-15','unsw_term':'1'}
REAL=pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')

def report(**changes):
    return {'certificate':'TOEFL iBT','toefl_variant':'australia_120','test_date':'2026-03-01','score':94,'listening':23,'reading':23,'writing':24,'speaking':24,**changes}

def profile(*reports):
    return {'degree_level':'bachelor','language_certificates':list(reports)}

@pytest.mark.parametrize('changes',[{'toefl_variant':'invalid'},{'test_date':'bad'},{'test_year':2025},{'certificate':[]}])
def test_invalid_report_policy(changes):
    assert s._report_policy(report(**changes),'unsw') is None

def test_variant_not_reinterpreted():
    assert s._report_policy(report(),'unsw')[2][0]==120
    for family in ('monash','griffith','bristol','deakin','deakin_bachelor'):
        assert s._report_policy(report(),family) is None
        assert s._report_policy(report(toefl_variant='global'),family)[2][0]==6

def test_conflicting_scores_are_unknown_operands(monkeypatch):
    calls=[]
    def capture(rules,facts,resolver,sources):
        for i,r in enumerate(rules): _compile_rule(r,facts,resolver,sources,{},f'r_{i}')
        calls.append(deepcopy(facts))
        return s._empty_component()
    monkeypatch.setattr(s,'evaluate_verified_tree',capture)
    p=profile(report(score=100),report()); before=deepcopy(p)
    out=s.evaluate_academic_readiness(SID,p,'unsw_cs',CTX)
    f=next(f for f in calls if 'language_report_1_score' in f)
    assert all(f[f'language_report_1_{k}'] is None for k in s.FIELDS)
    assert f['language_report_2_score']==94
    assert out['language_report_conflicts']==[{'report_index':1,'reason':'TOEFL_120_total_section_mismatch'}]
    assert p==before

@REAL
@pytest.mark.parametrize('reports,expected',[( [report()], 'satisfied'),([report(score=100)],'unknown'),([report(score=100),report()],'satisfied')])
def test_real_readiness(reports,expected):
    out=s.evaluate_academic_readiness(SID,profile(*reports),'unsw_cs',CTX)
    assert out['standard_dated_score_component']['status']==expected
    assert out['applicant_document_verification_required'] is False
    assert out['overall_admission_eligibility']=='unknown'
