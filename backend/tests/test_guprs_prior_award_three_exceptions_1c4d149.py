"""GUPRS 2027 §1(2)(3) — three enumerated exceptions, never generic attestation."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value,validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
ROOT=Path(__file__).resolve().parents[2]
SID='griffith_guprs'
EXCEPTIONS=('has_guprs_2027_prior_award_terminated_within_six_months','has_guprs_2027_prior_award_for_lower_degree','has_guprs_2027_prior_award_transfer_application')
NO_AWARD='has_guprs_2027_no_previous_equivalent_award'

def setup():
  d=lambda name:json.loads((ROOT/name).read_text())
  award=next(x for x in d('data/verified/scholarships.json') if x['id']==SID)
  review=d('reports/requirement_reviews.json')[SID]
  group=next(x for x in review['requirements'] if x.get('operator')=='any' and {y.get('field') for y in x['rules']}=={NO_AWARD,*EXCEPTIONS})
  return award,review,d('data/verified/sources.json'),group

def test_2027_three_explicit_paths_have_official_source_and_no_legacy_bypass():
  award,review,sources,group=setup()
  assert len(group['rules'])==4
  for rule in group['rules']:
    assert rule['source_ids']==['src_griffith_guprs']
    assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
    validate_rule({**rule,'verified':True})
  assert not any(x['field']=='has_guprs_2027_previous_award_exception' for x in group['rules'])
  normalized=normalize_review(award,review,sources)
  assert normalized['status']=='ready_for_human_release_review'
  assert review['automated_eligibility_allowed'] is True
  assert award['verification']['eligibility_automation_ready'] is True
  from scripts.audit_research_mvp_1c4d144 import audit
  target=next(x for x in audit()['scholarships'] if x['id']==SID)
  assert target['source_reviewed_atoms']==16
  assert target['overall_eligibility']=='unknown'

@pytest.mark.skipif(shutil.which('swipl') is None,reason='requires real SWI-Prolog')
@pytest.mark.parametrize('claims,expected',[
  ({NO_AWARD:True},'satisfied'),
  ({NO_AWARD:False, EXCEPTIONS[0]:True},'satisfied'),
  ({NO_AWARD:False, EXCEPTIONS[1]:True},'satisfied'),
  ({NO_AWARD:False, EXCEPTIONS[2]:True},'satisfied'),
  ({NO_AWARD:False, **{k:False for k in EXCEPTIONS}},'violated'),
  ({NO_AWARD:False, EXCEPTIONS[0]:False,EXCEPTIONS[1]:False},'unknown'),
  ({NO_AWARD:False, 'has_guprs_2027_previous_award_exception':True},'unknown'),
])
def test_prolog_prior_award_explicit_or(claims,expected):
  award,review,sources,raw_group=setup()
  # Raw review claims are staged evidence, not executable rules.
  # Normalize and validate provenance before invoking the Prolog adapter.
  normalized=normalize_review(award,review,sources)
  group=next(x for x in normalized['proposed_eligibility_rules']
             if x.get('operator')=='any' and
             {y.get('field') for y in x['rules']}=={NO_AWARD,*EXCEPTIONS})
  profile={'institutional_claims':{SID:claims}}
  result=evaluate_verified_tree([group],profile,get_actual_value,{'src_griffith_guprs'})
  assert result['reasoning_engine']=='swi_prolog'
  assert result['status']==expected

def test_frontend_declares_all_three_without_auto_positive():
  ui=(ROOT/'frontend/src/App.tsx').read_text()
  for field in EXCEPTIONS:
    assert f'{field}: "",' in ui
    assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in ui
    assert f'field: "{field}"' in ui
