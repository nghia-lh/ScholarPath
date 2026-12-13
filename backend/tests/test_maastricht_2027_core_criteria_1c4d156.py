"""2027/28 Maastricht staged core: source scope, Prolog truth values and release safety."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import get_actual_value, validate_rule, MAASTRICHT_2027_FIELDS
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
ROOT=Path(__file__).resolve().parents[2]
SID='maastricht_nl_high_potential_scholarship'
SOURCE='src_maastricht_nl_high_potential_scholarship'

def fixture():
    load=lambda x:json.loads((ROOT/x).read_text())
    scholarship=next(x for x in load('data/verified/scholarships.json') if x['id']==SID)
    review=load('reports/requirement_reviews.json')[SID]
    sources=load('data/verified/sources.json')
    return scholarship,review,sources

def test_mandatory_official_atoms_and_staged_only():
    award,review,sources=fixture()
    extracted=[x for x in review['requirements'] if x.get('field') in MAASTRICHT_2027_FIELDS]
    assert len(extracted)==7
    for rule in extracted:
        assert rule['source_ids']==[SOURCE]
        assert rule['operator']=='equals' and rule['expected'] is True
        assert rule['evidence_reviewed'] and rule['evidence_excerpt']
        validate_rule({**rule,'verified':True})
    normalized=normalize_review(award,review,sources)
    assert normalized['status']=='ready_for_human_release_review'
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True

def test_scoped_facts_do_not_leak_or_coerce():
    _,review,_=fixture()
    rule=next(x for x in review['requirements'] if x.get('field') in MAASTRICHT_2027_FIELDS)
    field=rule['field']
    assert get_actual_value({'institutional_claims':{'maastricht_2027':{field:True}}},rule) is True
    assert get_actual_value({'institutional_claims':{'maastricht_2027':{field:False}}},rule) is False
    assert get_actual_value({'institutional_claims':{'griffith_guprs':{field:True}}},rule) is None
    assert get_actual_value({field:True},rule) is None
    assert get_actual_value({'institutional_claims':{'maastricht_2027':{field:'yes'}}},rule) is None
    assert get_actual_value({'institutional_claims':{'maastricht_2027':{field:True}}},{**rule,'source_ids':['src_griffith_guprs']}) is None
    with pytest.raises(ValueError):
        validate_rule({**rule,'source_ids':['src_griffith_guprs'],'verified':True})

@pytest.mark.skipif(shutil.which('swipl') is None,reason='requires SWI-Prolog')
@pytest.mark.parametrize('answer,status',[(True,'satisfied'),(False,'violated'),(None,'unknown')])
def test_actual_prolog_truth_for_each_reviewed_criterion(answer,status):
    award,review,sources=fixture()
    norm=normalize_review(award,review,sources)
    for field in MAASTRICHT_2027_FIELDS:
        rule=next(r for r in norm['proposed_eligibility_rules'] if r.get('field')==field)
        claims={field:answer} if answer is not None else {}
        result=evaluate_verified_tree([rule],{'institutional_claims':{'maastricht_2027':claims}},get_actual_value,{SOURCE})
        assert result['reasoning_engine']=='swi_prolog'
        assert result['status']==status

def test_frontend_all_fields_scoped_to_maastricht():
    app=(ROOT/'frontend/src/App.tsx').read_text()
    for field in MAASTRICHT_2027_FIELDS:
        if field == "is_maastricht_2027_35_or_younger_on_sept_1":
            assert 'date_of_birth: profile.maastricht_date_of_birth || null' in app
            assert 'value={profile.maastricht_date_of_birth}' in app
            assert f'field: "{field}"' not in app
            assert f'profile.{field}' not in app
            continue
        assert f'{field}: "",' in app
        assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in app
        if field == "has_maastricht_2027_ambassador_commitment":
            assert 'maastrichtCommitmentUnlocked ? (' in app
            assert 'value={profile.has_maastricht_2027_ambassador_commitment}' in app
            assert 'maastrichtPrerequisitesMet(maastrichtAssessment.conditions)' in app
        else:
            assert f'field: "{field}"' in app


def test_ambassador_commitment_is_last_after_prolog_prerequisites():
    app = (ROOT / 'frontend/src/App.tsx').read_text()
    panel = (ROOT / 'frontend/src/components/scholarships/ScholarshipDashboard.tsx').read_text()
    assert 'function maastrichtPrerequisitesMet(conditions: EligibilityCondition[])' in app
    assert 'if (condition.field === ambassador) return null' in app
    assert 'statuses.every((status) => status === "satisfied")' in app
    assert 'maastrichtAssessment.reasoningEngine === "swi_prolog"' in app
    assert 'maastrichtPrerequisitesMet(maastrichtAssessment.conditions)' in app
    assert '{maastrichtCommitmentUnlocked ? (' in app
    assert 'const retainCommitmentPrompt = key === "has_maastricht_2027_ambassador_commitment"' in app
    assert 'if (retainCommitmentPrompt) setMaastrichtCommitmentUnlocked(true)' in app
    assert 'setMaastrichtCommitmentUnlocked(false)' in app
    assert 'assessment?.status !== "violated"' in panel
    # A negative or unknown prerequisite must never cause an unconditional
    # commitment question in the initial student profile form.
    assert 'field: "has_maastricht_2027_ambassador_commitment"' not in app
