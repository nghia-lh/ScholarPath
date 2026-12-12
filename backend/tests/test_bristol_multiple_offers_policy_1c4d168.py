"""2027/28 Bristol multiple-study-offer branch: source-locked, no premature release."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SRC = 'src_bristol_think_big_2027_terms'
SID = 'bristol_think_big_scholarship'


def setup():
    scholarships = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    review = json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    award = next(s for s in scholarships if s['id'] == SID)
    branch = next(r for r in review['requirements'] if r.get('operator') == 'conditional' and r['condition'].get('field') == 'has_multiple_bristol_study_offers')
    return award, sources, review, branch


def test_conditional_scope_source_and_release_gate():
    award, sources, review, branch = setup()
    assert branch['rule']['field'] == 'has_selected_one_bristol_offer_for_scholarship'
    assert review['automated_eligibility_allowed'] is True
    for rule in [branch['condition'],branch['rule']]:
        assert rule['source_ids'] == [SRC]
        assert rule['evidence_reviewed'] and rule['evidence_excerpt']
        validate_rule({**rule,'verified': True})
        assert get_actual_value({'institutional_claims':{'bristol':{rule['field']:True}}},rule) is True
        assert get_actual_value({'institutional_claims':{'maastricht_2027':{rule['field']:True}}},rule) is None
        with pytest.raises(ValueError):
            validate_rule({**rule, 'verified':True, 'source_ids':['src_oxford_clarendon_scholarship']})
    assert normalize_review(award,review,sources)['status']=='ready_for_human_release_review'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('multiple,selected,expected',[
    (False,None,'satisfied'),(True,True,'satisfied'),(True,False,'violated'),
    (True,None,'unknown'),(None,None,'unknown'),
])
def test_prolog_multiple_offers(multiple,selected,expected):
    award,sources,review,branch=setup()
    profile={'institutional_claims':{'bristol':{
        'has_multiple_bristol_study_offers':multiple,
        'has_selected_one_bristol_offer_for_scholarship':selected}}}
    norm=normalize_review(award,review,sources)
    rule=next(r for r in norm['proposed_eligibility_rules'] if r.get('operator')=='conditional' and r['condition']['field']=='has_multiple_bristol_study_offers')
    result=evaluate_verified_tree([rule],profile,get_actual_value,{SRC})
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected


def test_followup_only_after_screening_and_if_multiple_offers():
    app=(ROOT/'frontend/src/App.tsx').read_text()
    assert '{bristolFollowUpOpen && (' in app
    assert '{profile.bristol_multiple_offers === "yes" && (' in app
    assert 'has_multiple_bristol_study_offers: profile.bristol_multiple_offers' in app
    assert 'has_selected_one_bristol_offer_for_scholarship: profile.bristol_selected_offer' in app
    assert 'clearEvaluation();' in app.split('  function updateProfile(',1)[1].split('  function updateDegree(',1)[0]
