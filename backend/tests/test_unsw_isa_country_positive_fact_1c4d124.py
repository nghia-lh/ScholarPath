"""Official UNSW ISA country facts are inputs only; Prolog decides eligibility."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review

ROOT=Path(__file__).resolve().parents[2]
SID='unsw_international_student_award'
SRC='src_unsw_international_student_award'
FIELD='has_unsw_isa_eligible_country_citizenship'

def data():
    return json.loads((ROOT/'data/verified/unsw_isa_country_overlap_2026_2027.json').read_text())

def rule():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    return next(g for g in reviews[SID]['requirements'] if g.get('field')==FIELD)

def test_conservative_positive_intersection_and_official_provenance():
    d=data()
    assert len(d['primary_sources'])==2
    assert all('scholarships.unsw.edu.au' in s['url'] for s in d['primary_sources'])
    assert len(d['confirmed_positive_countries'])>=118
    assert 'Viet Nam' in d['confirmed_positive_countries']
    assert 'Thailand' not in d['confirmed_positive_countries']
    assert d['not_auto_confirmed_because_lists_differ']==['Thailand']
    assert d['eligibility_release_allowed'] is False
    assert d['reasoning_engine']=='swi_prolog'

@pytest.mark.parametrize('country', ['Vietnam','Viet Nam','VN','India','Indonesia','Laos','Timor-Leste'])
def test_documented_positive_citizenships_become_prolog_input_facts(country):
    assert get_actual_value({'nationality':country},rule()) is True

@pytest.mark.parametrize('country', ['Thailand','Australia','New Zealand','Atlantis'])
def test_unconfirmed_country_is_unknown_not_automatically_ineligible(country):
    assert get_actual_value({'nationality':country},rule()) is None


def test_other_citizenships_and_conflicts_fail_closed():
    r=rule()
    assert get_actual_value({'nationality':'Australia','institutional_claims':{'unsw':{FIELD:True}}},r) is True
    assert get_actual_value({'nationality':'Vietnam','institutional_claims':{'unsw':{FIELD:False}}},r) is None
    for value in ('true',1,[],{}):
        assert get_actual_value({'nationality':'Australia','institutional_claims':{'unsw':{FIELD:value}}},r) is None
        assert get_actual_value({'nationality':'Vietnam','institutional_claims':{'unsw':{FIELD:value}}},r) is None
    assert get_actual_value({'nationality':'Vietnam'}, {**r,'source_ids':['src_unsw_international_scientia_coursework']}) is None
    assert get_actual_value({'nationality':'Vietnam'},{**r,'field':'is_unsw_international_student'}) is None


def test_full_review_release_and_catalog_unchanged():
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    assert len(catalog)==len(reviews)==54
    review=reviews[SID]
    assert review['automated_eligibility_allowed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['policy_family_reviews']['country_attachment_positive_fact_2026_2027']['release_gate_change'] is False
    award=next(a for a in catalog if a['id']==SID)
    assert normalize_review(award,review,sources)['status']=='ready_for_human_release_review'

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('country,expected', [('Vietnam','satisfied'),('India','satisfied'),('Australia','unknown'),('Thailand','unknown')])
def test_swi_prolog_alone_uses_country_fact(country,expected):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    award=next(a for a in awards if a['id']==SID)
    # Normalize the reviewed claim through the existing evidence/schema gate.
    # Raw review JSON intentionally does not contain `verified=True`.
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    review=json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    normalized=normalize_review(award,review,sources)
    vetted=next(r for r in normalized['proposed_eligibility_rules'] if r.get('field')==FIELD)
    result=evaluate_verified_tree([vetted],{'nationality':country},get_actual_value,set(award['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected


def test_prolog_bridge_uses_normalized_official_review_rule():
    """The raw review is evidence metadata, not a Prolog-ready rule."""
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    catalog=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    award=next(a for a in catalog if a['id']==SID)
    raw=next(r for r in reviews[SID]['requirements'] if r.get('field')==FIELD)
    assert raw.get('verified') is not True
    normalized=normalize_review(award,reviews[SID],sources)
    prepared=next(r for r in normalized['proposed_eligibility_rules'] if r.get('field')==FIELD)
    assert prepared['verified'] is True
    assert prepared['source_ids']==raw['source_ids']
    assert prepared['expected'] is raw['expected']
    assert normalized['eligibility_automation_activated'] is False
