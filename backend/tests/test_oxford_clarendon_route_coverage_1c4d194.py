"""Oxford Batch 194: 2027/28 route-specific evidence, not full scholarship release."""
import json
import shutil
from pathlib import Path
from unittest.mock import patch
import pytest
from backend.app.oxford_clarendon_route_preview import preview_oxford_course_funding_deadline
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.report_mvp_readiness import summarize
ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'

def data():
    load=lambda p:json.loads((ROOT/p).read_text(encoding='utf8'))
    awards=load('data/verified/scholarships.json')
    sources=load('data/verified/sources.json')
    reviews=load('reports/requirement_reviews.json')
    return awards,sources,reviews,next(x for x in awards if x['id']==SID),reviews[SID]

def profile(code, level, submitted):
    return {'preferred_course_code':code,'degree_level':level,
            'oxford_application_submitted_at':submitted,'has_deferred_graduate_offer':False,
            'is_continuing_same_degree':False,
            'institutional_claims':{'oxford':{'has_applied_to_oxford_new_degree_by_course_funding_deadline':True}}}

def test_four_routes_are_source_bound_and_never_full_release():
    _,sources,_,award,review=data()
    audit=review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']
    assert audit['route_count']==4 == len(audit['routes'])
    assert {r['course_code'] for r in audit['routes']}=={'RD_CN1','TM_MF1','TM_FB1','RD_SJ1'}
    indexed={s['id']:s for s in sources}
    assert all(indexed[r['source_id']]['url']==r['official_url']
               and r['source_id'] in award['source_ids'] for r in audit['routes'])
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    assert award['verification']['eligibility_automation_ready'] is False
    row=next(x for x in summarize()['groups']['primary']['per_scholarship'] if x['id']==SID)
    assert row['remaining_release_gates']==['automated_eligibility_allowed']

def test_new_routes_generate_prolog_deadline_operand_and_keep_unknown_overall():
    _,sources,_,award,review=data()
    for code,level in [('TM_FB1','master_coursework'),('RD_SJ1','phd')]:
        with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
            engine.return_value={'status':'unknown','reasoning_engine':'swi_prolog','conditions':[]}
            out=preview_oxford_course_funding_deadline(
                award,sources,review,profile(code,level,'2027-01-07T11:59:00Z'))
            assert engine.call_count == 1
            rule=engine.call_args.args[0][0]
            assert rule['operator']=='maximum'
            assert rule['expected']==1799323200  # 7 Jan 2027, 12:00 UTC
            assert out['status']=='unknown'  # Must use Prolog output, not Python result
            assert out['reasoning_engine']=='swi_prolog'
            assert out['overall_scholarship_eligibility']=='unknown'

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('course,level,time,expected',[
    ('TM_FB1','master_coursework','2027-01-07T12:00:00+00:00','satisfied'),
    ('TM_FB1','master_coursework','2027-01-07T12:00:01+00:00','violated'),
    ('RD_SJ1','phd','2027-01-07T12:00:00+00:00','satisfied'),
    ('RD_SJ1','phd','2027-01-07T12:00:01+00:00','violated'),
    ('RD_SJ1','master_coursework','2027-01-07T11:00:00+00:00','violated'),
    ('TM_FB1','master_coursework',None,'unknown'),
])
def test_real_prolog_for_new_verified_courses(course,level,time,expected):
    awards,sources,reviews,_,_=data()
    result=preview_staged_requirements(awards,sources,reviews,SID,profile(course,level,time))
    partial=result['verified_course_initial_scope_preview']
    assert partial['status']==expected
    assert partial['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
def test_unknown_course_does_not_borrow_verified_deadline():
    awards,sources,reviews,_,_=data()
    result=preview_staged_requirements(awards,sources,reviews,SID,
        profile('not_verified','phd','2027-01-07T11:00:00Z'))
    assert result['verified_course_initial_scope_preview']['status']=='unknown'
    assert result['overall_scholarship_eligibility']=='unknown'
