"""Griffith Merit 2025-T3/2026/2027 uses its own official excluded-code list.

This is a positive-input fact, not a Python eligibility decision. Prolog
performs the NOT of that fact and retains UNKNOWN for unlisted courses.
"""
import json, shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule

ROOT=Path(__file__).resolve().parents[2]
SRC_MERIT='src_griffith_international_academic_merit'
SRC_VC='src_griffith_vice_chancellor_international'
SID='griffith_international_academic_merit'

def rules():
    data=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    def one(sid):
        return next(g['rule'] for g in data[sid]['requirements'] if g.get('operator')=='not' and g.get('rule',{}).get('field')=='is_griffith_excluded_programme')
    return one(SID),one('griffith_vice_chancellor_international')

def prof(**kwargs):
    return {'institutional_claims':{'griffith':kwargs}}

@pytest.mark.parametrize('code', ['5158','1306','1280','2099','1577','2126','5703','5099','5706','5567'])
def test_griffith_merit_verified_codes_are_excluded_positive_facts(code):
    merit,vc=rules()
    assert get_actual_value(prof(griffith_vc_programme_code=code),merit) is True
    assert get_actual_value(prof(griffith_vc_programme_code=code),vc) is (True if code=='5158' else None)

@pytest.mark.parametrize('attr', [
    {'griffith_vc_programme_route':'higher_degree_research'},
    {'griffith_vc_programme_route':'masters_qualifying'},
    {'griffith_vc_programme_route':'geli_english'},
    {'griffith_vc_delivery_mode':'part_time_only'},
    {'griffith_vc_delivery_mode':'partner_delivered'},
])
def test_shared_excluded_route_with_independent_award_sources(attr):
    merit,vc=rules()
    assert get_actual_value(prof(**attr),merit) is True
    assert get_actual_value(prof(**attr),vc) is True

def test_online_delivery_only_proves_vc_exclusion_not_merit():
    merit,vc=rules()
    p=prof(griffith_vc_delivery_mode='online')
    assert get_actual_value(p,merit) is None
    assert get_actual_value(p,vc) is True

def test_unlisted_code_invalid_data_and_conflicts_are_not_approved():
    merit,vc=rules()
    for code in ('0000','13060','50990','',None):
        assert get_actual_value(prof(griffith_vc_programme_code=code),merit) is None
    assert get_actual_value(prof(griffith_vc_programme_code='5099',griffith_international_academic_merit=False),merit) is None
    assert get_actual_value(prof(griffith_vc_programme_code='5099',griffith_international_academic_merit=True),merit) is True
    assert get_actual_value({'institutional_claims':{'unsw':{'griffith_vc_programme_code':'5099'}}},merit) is None
    validate_rule({**merit,'verified':True})
    with pytest.raises(ValueError):
        validate_rule({**merit,'verified':True,'source_ids':['src_unsw_international_student_award']})

def test_scope_and_release_unchanged():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    d=reviews[SID]
    assert d['automated_eligibility_allowed'] is True
    assert d['mandatory_requirements_exhaustive'] is True
    assert d['policy_family_reviews']['listed_programme_exclusion_positive_facts']['reviewed'] is True
    assert d['policy_family_reviews']['listed_programme_exclusion_positive_facts']['release_gate_change'] is False

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('code,expected', [('5099','violated'),('5158','violated'),('9999','unknown')])
def test_real_prolog_exclusion_not_and_unknown(code,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    merit,_=rules()
    result=evaluate_verified_tree([{'operator':'not','rule':{**merit,'verified':True}}],
       prof(griffith_vc_programme_code=code),get_actual_value,{SRC_MERIT})
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected


def test_merit_prolog_input_is_normalized_without_approving_release():
    from backend.app.requirement_normalizer import normalize_review
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    award=next(a for a in catalog if a['id']==SID)
    raw=next(g for g in reviews[SID]['requirements'] if g.get('operator')=='not'
             and g.get('rule',{}).get('field')=='is_griffith_excluded_programme')
    vetted=normalize_review(award,reviews[SID],sources)
    group=next(g for g in vetted['proposed_eligibility_rules'] if g.get('operator')=='not'
               and g.get('rule',{}).get('field')=='is_griffith_excluded_programme')
    assert raw['rule'].get('verified') is not True
    assert group['rule']['verified'] is True
    assert group['rule']['source_ids']==raw['rule']['source_ids']
    assert vetted['eligibility_automation_activated'] is False
