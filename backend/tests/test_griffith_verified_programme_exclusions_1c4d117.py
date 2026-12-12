"""Official Griffith VC 2026/27 programme exclusion evidence and safety."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.scholarship_followup_service import _supplied_input_for_rule
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT=Path(__file__).resolve().parents[2]
SID='griffith_vice_chancellor_international'
SOURCE='src_griffith_vice_chancellor_international'

def dataset():
 def j(path):return json.loads((ROOT/path).read_text())
 return j('data/verified/scholarships.json'),j('data/verified/sources.json'),j('reports/requirement_reviews.json')

def exclusion_rule():
 rules=dataset()[2][SID]['requirements']
 return next(r['rule'] for r in rules if r.get('operator')=='not' and r.get('rule',{}).get('field')=='is_griffith_excluded_programme')

def profile(**attr):
 return {'nationality':'Vietnam','degree_level':'bachelor',
  'gpa':6.5,'gpa_scale':'7.0','is_full_time_study':True,
  'is_international_fee_paying':True,'meets_programme_entry_requirements':True,
  'has_programme_offer_by_deadline':True,'griffith_commencement_intake':'2027-T1',
  'is_new_commencing_student':True,
  'institutional_claims':{'griffith':{
    'griffith_vice_chancellor_international':None,
    'has_griffith_vc_au_nz_citizenship':False,**attr}}}

def test_review_policy_cover_and_release_closed():
 awards,sources,reviews=dataset()
 assert len(awards)==len(reviews)==54
 r=reviews[SID]
 assert r['programme_routes_reviewed'] is True
 assert r['policy_family_reviews']['programme_routes']['reviewed'] is True
 assert r['mandatory_requirements_exhaustive'] is True
 assert r['exceptions_reviewed'] is True
 assert r['policy_family_reviews']['published_eligibility_exceptions']['reviewed'] is True
 assert r['cycle_evidence_reviewed'] is True
 assert r['automated_eligibility_allowed'] is True
 award=next(a for a in awards if a['id']==SID)
 assert len(award['eligibility_rules']) == 11
 assert award['verification']['eligibility_automation_ready'] is True
 assert exclusion_rule()['source_ids']==[SOURCE]
 validate_rule({**exclusion_rule(),"verified":True})

def test_positive_exclusion_only_and_scoping():
 r=exclusion_rule()
 for data in [
  {'griffith_vc_programme_code':'5158'},
  {'griffith_vc_programme_code':' 5158 '},
  *[{'griffith_vc_programme_route':c} for c in ('higher_degree_research','non_award','study_abroad','diploma','masters_qualifying','geli_english')],
  *[{'griffith_vc_delivery_mode':c} for c in ('online','part_time_only','partner_delivered')]
 ]:
  assert get_actual_value(profile(**data),r) is True,data
  assert _supplied_input_for_rule(profile(**data),r) is True
 for data in [
  {'griffith_vc_programme_code':'1234'},
  {'griffith_vc_programme_code':'51580'},
  {'griffith_vc_programme_route':'undergraduate_coursework'},
  {'griffith_vc_delivery_mode':'on_campus_full_time'},
  {'griffith_vc_programme_route':'unknowable'},
 ]:
  assert get_actual_value(profile(**data),r) is None,data
  assert _supplied_input_for_rule(profile(**data),r) is True
 assert get_actual_value(profile(griffith_vc_programme_code='5158',griffith_vice_chancellor_international=False),r) is None
 assert get_actual_value(profile(griffith_vc_programme_code='5158',griffith_vice_chancellor_international=True),r) is True
 # The MBA (5158) is published as excluded from BOTH awards.
 assert get_actual_value({'institutional_claims':{'griffith':{'griffith_vc_programme_code':'5158'}}},{**r,'source_ids':['src_griffith_international_academic_merit']}) is True
 assert get_actual_value({'institutional_claims':{'unsw':{'griffith_vc_programme_code':'5158'}}},r) is None

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('attrs,expected',[
 ({'griffith_vc_programme_code':'5158'},'violated'),
 ({'griffith_vc_programme_route':'higher_degree_research'},'violated'),
 ({'griffith_vc_delivery_mode':'online'},'violated'),
 ({'griffith_vc_delivery_mode':'partner_delivered'},'violated'),
 ({'griffith_vc_programme_code':'9999'},'unknown'),
 ({'griffith_vc_programme_route':'undergraduate_coursework'},'unknown'),
 ({'griffith_vc_programme_code':'5158','griffith_vice_chancellor_international':False},'unknown'),
])
def test_real_prolog_proves_exclusion_without_fabricating_approval(attrs,expected):
 awards,sources,reviews=dataset()
 from backend.app.verified_evaluation_service import evaluate_documented_target
 award=next(a for a in awards if a['id']==SID)
 result=evaluate_documented_target(award, profile(**attrs), 'scholarship', sources=sources)
 assert result['reasoning_engine']=='swi_prolog'
 assert result['status']==expected
 assert result['evaluation_performed'] is True
