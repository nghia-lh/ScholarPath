"""Source-scoped NUS ASEAN 2026 preview: Prolog decides, never auto-releases."""
import json
import shutil
from pathlib import Path
import pytest

from backend.app.verified_partial_preview import preview_staged_requirements
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value, validate_rule

ROOT = Path(__file__).resolve().parents[2]

def loaded():
    def read(rel):
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    return (read('data/verified/scholarships.json'),read('data/verified/sources.json'), read('reports/requirement_reviews.json'))


def test_existing_mvp_scope_15_reuses_nus_asean_not_unreleased_sydney():
    scope=json.loads((ROOT/'data/verified/mvp_scope_1c4d99.json').read_text())['completion_target_15']
    assert len(scope['ids']) == 15
    assert [len(scope['groups'][k]) for k in ('bachelor','coursework','research')] == [4,4,7]
    assert 'nus_asean_research_scholarship' in scope['groups']['research']
    assert 'sydney_international_scholarship' not in scope['ids']


def test_nus_asean_membership_academic_route_source_gate_and_release_closed():
    catalog,sources,reviews=loaded()
    award=next(x for x in catalog if x['id']=='nus_asean_research_scholarship')
    review=reviews[award['id']]
    normalized=normalize_review(award,review,sources)
    assert normalized['status']=='incomplete_review'
    assert normalized['evidence_gate_status']=='ready'
    assert not award['verification']['eligibility_automation_ready']
    assert not review['automated_eligibility_allowed']
    trace={x['id']:x for x in normalized['source_trace']}
    assert {'nus_asean_research_phd_scope','nus_asean_research_not_singapore',
            'nus_asean_research_verified_asean_country_membership',
            'nus_asean_research_upper_honours_equivalence',
            'nus_asean_research_at_nus'} <= set(trace)
    member=next(x for x in review['requirements'] if x.get('id')=='nus_asean_research_verified_asean_country_membership')
    assert member['operator']=='one_of'
    assert 'Singapore' not in member['expected']
    assert set(member['expected']) == {'Brunei','Cambodia','Indonesia','Laos','Malaysia','Myanmar','Philippines','Thailand','Timor-Leste','Vietnam'}
    assert 'src_asean_2026_charter_member_states' in award['source_ids']
    assert 'src_nus_asean' in award['source_ids']
    assert not award.get('eligibility_rules')


def test_no_automatic_equivalence_from_arbitrary_gpa_and_source_restriction():
    field='has_nus_asean_official_upper_honours_or_equivalent'
    assert get_actual_value({'gpa':3.9,'gpa_scale':4}, {'field':field}) is None
    assert get_actual_value({field:'true'}, {'field':field}) is None
    assert get_actual_value({field:True}, {'field':field}) is True
    spec={'field':field,'operator':'equals','expected':True,'source_ids':['src_nus_asean'],'verified':True}
    validate_rule(spec)
    with pytest.raises(ValueError):
        validate_rule({**spec,'source_ids':['src_nus_research']})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('country,degree,honours,at_nus,expected',[
    ('Vietnam','phd',True,True,'satisfied'),
    ('Viet Nam','phd',True,True,'satisfied'),
    ('Timor-Leste','phd',True,True,'satisfied'),
    ('France','phd',True,True,'violated'),
    ('Singapore','phd',True,True,'violated'),
    ('Malaysia','master_coursework',True,True,'violated'),
    ('Indonesia','phd',False,True,'violated'),
    ('Thailand','phd',True,False,'violated'),
    ('Thailand','phd',None,True,'unknown'),
    (None,'phd',True,True,'unknown'),
])
def test_nus_asean_real_prolog_country_degree_grade_route(country,degree,honours,at_nus,expected):
    catalog,sources,reviews=loaded()
    profile={'degree_level':degree,'is_nus_asean_research_degree_at_nus':at_nus}
    if country is not None: profile['nationality']=country
    if honours is not None: profile['has_nus_asean_official_upper_honours_or_equivalent']=honours
    out=preview_staged_requirements(catalog,sources,reviews,'nus_asean_research_scholarship',profile)
    assert out['staged_requirements_result']['status']==expected
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['overall_scholarship_eligibility']=='unknown'
    assert out['eligibility_automation_activated'] is False
