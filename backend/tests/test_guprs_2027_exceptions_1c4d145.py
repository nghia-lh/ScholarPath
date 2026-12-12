"""Regression of official 2027 GUPRS section 1(2) exclusions.

All determinations are SWI-Prolog; these tests assert evidence provenance and
input isolation, and exercise real Prolog if available. No release is implied.
"""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from scripts.audit_research_mvp_1c4d144 import audit

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guprs'
SOURCE = 'src_griffith_guprs'
NEW_FIELDS = (
    'has_guprs_2027_no_same_or_higher_degree_conflict',
    'has_guprs_2027_prior_candidature_within_limit',
    'has_guprs_2027_no_previous_equivalent_award',
    'has_guprs_2027_prior_award_terminated_within_six_months',
    'has_guprs_2027_prior_award_for_lower_degree',
    'has_guprs_2027_prior_award_transfer_application',
    'has_guprs_2027_no_recent_australia_award',
    'has_guprs_2027_dfat_approval',
)

def fixture():
    def data(file):
        return json.loads((ROOT / file).read_text(encoding='utf-8'))
    awards = data('data/verified/scholarships.json')
    return next(x for x in awards if x['id'] == SID), data('data/verified/sources.json'), data('reports/requirement_reviews.json')[SID]

def leaves(node):
    if isinstance(node,list):
        for child in node: yield from leaves(child)
    elif 'rules' in node:
        yield from leaves(node['rules'])
    elif 'rule' in node:
        yield from leaves(node['rule'])
    else:
        yield node

def test_all_six_new_facts_proven_and_source_scoped():
    award, sources, review = fixture()
    rows = [x for x in leaves(review['requirements']) if x['field'] in NEW_FIELDS]
    assert set(x['field'] for x in rows) == set(NEW_FIELDS)
    assert len(rows) == 8
    for rule in rows:
        assert rule['source_ids'] == [SOURCE]
        assert rule['evidence_locator'].startswith('2027 Conditions of Award')
        assert rule['evidence_excerpt'] and rule['evidence_reviewed'] is True
        validate_rule({**rule, 'verified': True})
        with pytest.raises(ValueError):
            validate_rule({**rule, 'verified': True, 'source_ids':['src_griffith_guiprs']})
        for value in (True, False, None, 'true', 1, [], {}):
            profile={'institutional_claims':{SID:{rule['field']:value}}}
            assert get_actual_value(profile,rule) is (value if type(value) is bool else None)
        assert get_actual_value({rule['field']:True},rule) is None
        assert get_actual_value({'institutional_claims':{'griffith_guiprs':{rule['field']:True}}},rule) is None
    normalized=normalize_review(award,review,sources)
    assert normalized['status']=='ready_for_human_release_review'
    assert normalized['evidence_gate_status']=='ready'
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True


def test_prolog_groups_keep_two_exceptions_as_or_not_as_python_decisions():
    award,sources,review=fixture()
    rules=normalize_review(award,review,sources)['proposed_eligibility_rules']
    pairs=[{'has_guprs_2027_no_previous_equivalent_award', 'has_guprs_2027_prior_award_terminated_within_six_months', 'has_guprs_2027_prior_award_for_lower_degree', 'has_guprs_2027_prior_award_transfer_application'},
           {'has_guprs_2027_no_recent_australia_award', 'has_guprs_2027_dfat_approval'}]
    ors=[r for r in rules if r.get('operator')=='any']
    for pair in pairs:
        matches=[r for r in ors if {x['field'] for x in leaves(r)}==pair]
        assert len(matches)==1
    report=audit()
    target=next(x for x in report['scholarships'] if x['id']==SID)
    assert target['overall_eligibility']=='unknown'
    assert not target['release_blockers']
    assert target['source_reviewed_atoms']==16  # replace generic exception with three separately evidenced exceptions


@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog needed to verify real OR evaluation')
@pytest.mark.parametrize('no_award,exception,expected',[
    (True,None,'satisfied'), (False,True,'satisfied'),
    (False,False,'unknown'), (False,None,'unknown'),
    (None,False,'unknown'),
])
def test_actual_prolog_prior_award_exception(no_award,exception,expected):
    award,sources,review=fixture()
    rules=normalize_review(award,review,sources)['proposed_eligibility_rules']
    group=next(r for r in rules if r.get('operator')=='any' and
               {x['field'] for x in leaves(r)}=={'has_guprs_2027_no_previous_equivalent_award','has_guprs_2027_prior_award_terminated_within_six_months','has_guprs_2027_prior_award_for_lower_degree','has_guprs_2027_prior_award_transfer_application'})
    p={'institutional_claims':{SID:{'has_guprs_2027_no_previous_equivalent_award':no_award,
                                   'has_guprs_2027_prior_award_terminated_within_six_months':exception}}}
    result=evaluate_verified_tree([group],p,get_actual_value,{SOURCE})
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected


def test_frontend_does_not_default_new_fields_to_positive():
    ui=(ROOT/'frontend/src/App.tsx').read_text()
    for field in NEW_FIELDS:
        assert f'{field}: "",' in ui
        assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in ui
        assert f'field: "{field}"' in ui
