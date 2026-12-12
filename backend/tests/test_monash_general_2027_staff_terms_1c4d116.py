"""2027 Monash general terms: source-scoped, Prolog-only staff exclusion."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.scholarship_followup_service import _supplied_input_for_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT=Path(__file__).resolve().parents[2]
SID='monash_international_merit_undergraduate'
FIELD='is_monash_merit_full_time_long_term_staff'
SOURCE='src_monash_coursework_terms_2027'

def dataset():
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    award=next(a for a in awards if a['id']==SID)
    rules=normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    return award, sources, reviews[SID],rules

def profile(value):
    fields={'is_monash_merit_international_student':True,
      'has_monash_merit_unconditional_offer':True,
      'is_monash_merit_australian_campus':True,
      'is_monash_merit_current_student':False,
      'is_monash_merit_australian_year12_student':False,
      'is_monash_merit_md_commencing':False,
      'is_monash_merit_pathway_programme':False,
      'is_monash_merit_transfer_applicant':False,
      FIELD:value}
    return {'degree_level':'bachelor','is_full_time_study':True,
            'institutional_claims':{'monash_merit':fields}}

def test_2027_source_and_unreleased_gate():
    award,sources,review,rules=dataset()
    rule=next(x for x in rules if x.get('field')==FIELD)
    assert rule['source_ids']==[SOURCE]
    assert rule['expected'] is False
    assert rule['evidence_reviewed'] is True
    assert next(s for s in sources if s['id']==SOURCE)['url'].endswith('scholarships-terms-and-conditions-for-2027')
    assert len(rules)==11
    assert len(award['source_ids'])==2
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['exceptions_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    assert len(award['eligibility_rules'])==11
    assert award['verification']['eligibility_automation_ready'] is True

def test_2027_scoped_input_and_unknown():
    _,_,_,rules=dataset()
    rule=next(x for x in rules if x.get('field')==FIELD)
    for value in [True,False,None,'no',0]:
        p=profile(value)
        assert get_actual_value(p,rule) is (value if isinstance(value,bool) else None)
        assert _supplied_input_for_rule(p,rule) == (value is not None)
    assert get_actual_value({'institutional_claims':{'deakin_excellence':{FIELD:False}}},rule) is None
    with pytest.raises(ValueError):
        validate_rule({**rule,'source_ids':['src_monash_international_merit_undergraduate']})

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('value,expected',[(False,'satisfied'),(True,'violated'),(None,'unknown')])
def test_2027_real_prolog_staff_exclusion(value,expected):
    award,_,_,rules=dataset()
    result=evaluate_verified_tree(rules,profile(value),get_actual_value,set(award['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
