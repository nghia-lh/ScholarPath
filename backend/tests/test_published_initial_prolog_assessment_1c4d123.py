"""Published initial-policy label never becomes full scholarship eligibility.

The mocked boundary represents a valid SWI-Prolog response; this test only
checks output gating. The real SWI-Prolog path is exercised on the user's Mac.
"""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'monash_international_merit_undergraduate'


def inputs():
    return (
        json.loads((ROOT/'data/verified/scholarships.json').read_text()),
        json.loads((ROOT/'data/verified/sources.json').read_text()),
        json.loads((ROOT/'reports/requirement_reviews.json').read_text()),
    )


@pytest.mark.parametrize('status', ['satisfied', 'violated', 'unknown'])
def test_released_initial_conditions_use_verified_prolog_not_staged_preview(status):
    from backend.app.profile_evaluator import evaluate_target
    catalog,sources,reviews=inputs()
    award=next(x for x in catalog if x['id']==SID)
    assert award['verification']['eligibility_automation_ready'] is True
    assert award['verification']['review_scope'].startswith('initial_substantive_eligibility')
    # Mock only the SWI-Prolog boundary to test release routing; genuine
    # integration is checked separately on Mac where swipl is installed.
    with patch('backend.app.profile_evaluator.evaluate_verified_tree', return_value={
        'reasoning_engine':'swi_prolog', 'status':status, 'conditions':[],
    }) as prolog:
        result=evaluate_target(award,{},'scholarship')
    assert prolog.call_count == 1
    assert result['status'] == status
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['evaluation_performed'] is True
    assert 'not guaranteed' in result['reason'].lower()
    # The staged endpoint intentionally no longer interprets released rules.
    preview=preview_staged_requirements(catalog,sources,reviews,SID,{})
    assert preview['status'] == 'released_use_verified_eligibility_api'
    assert preview['published_initial_policy_assessment'] is None
    assert preview['eligibility_automation_activated'] is False


def test_missing_source_review_or_mapped_leaf_fails_closed():
    catalog,sources,reviews=inputs()
    audit=reviews[SID]['policy_family_reviews']['initial_public_eligibility_completeness']
    audit['mapped_requirement_ids']=audit['mapped_requirement_ids'][:-1]
    with patch('backend.app.verified_partial_preview.evaluate_verified_tree', return_value={
        'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[],
    }):
        result=preview_staged_requirements(catalog,sources,reviews,SID,{})
    assert result['published_initial_policy_assessment'] is None
    assert result['overall_scholarship_eligibility']=='unknown'


def test_other_scholarships_do_not_inherit_monash_published_audit():
    catalog,sources,reviews=inputs()
    with patch('backend.app.verified_partial_preview.evaluate_verified_tree', return_value={
        'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[],
    }):
        result=preview_staged_requirements(
            catalog,sources,reviews,'griffith_vice_chancellor_international',{}
        )
    assert result['published_initial_policy_assessment'] is None


def test_fifteen_targets_use_established_catalog_scholarships_only():
    scope=json.loads((ROOT/'data/verified/mvp_scope_1c4d99.json').read_text())
    targets=scope['completion_target_15']['ids']
    assert len(targets)==len(set(targets))==15
    assert set(targets) <= set(scope["primary_ids"] + scope["reserve_ids"] + scope["archived_ids"])
    assert "sydney_international_scholarship" not in targets
    assert "nus_asean_research_scholarship" in scope["completion_target_15"]["groups"]["research"]
    assert len(scope['primary_ids'])+len(scope['reserve_ids'])+len(scope['archived_ids'])==54
