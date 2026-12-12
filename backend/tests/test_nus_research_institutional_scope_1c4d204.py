"""Batch 204: NUS institutional scope is a reviewed Prolog condition, not inferred.

NUS admission / documents / award selection remain separate stages. This never
publishes full scholarship eligibility or creates a guessed grade equivalence.
"""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest

from backend.app.profile_evaluator import validate_rule, get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.audit_research_release_candidates_1c4d198 import audit

ROOT = Path(__file__).resolve().parents[2]
SID = 'nus_research_scholarship'
SOURCE = 'src_nus_research'
FIELD = 'is_nus_research_degree_at_nus'


def catalog():
    read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
    awards = read('data/verified/scholarships.json')
    return awards, read('data/verified/sources.json'), read('reports/requirement_reviews.json')


def test_real_institutional_scope_mapped_and_unreleased():
    awards, sources, reviews = catalog()
    award = next(x for x in awards if x['id'] == SID)
    review = reviews[SID]
    result = normalize_review(award, review, sources)
    assert result['status'] == 'incomplete_review'
    assert len(result['source_trace']) == 3
    assert result['eligibility_blocking_finding_count'] == 0
    assert review['research_findings'][0]['requirement_id'] == 'nus_research_at_nus_institutional_scope'
    assert review['research_findings'][0]['mapping_status'] == 'mapped_to_reviewed_rule'
    assert not result['finding_links'][0]['pending_human_review']
    assert review['policy_stage_boundaries_1c4d204']['scholarship_eligibility_release_allowed'] is False
    assert review['automated_eligibility_allowed'] is False
    assert award['verification']['eligibility_automation_ready'] is False
    assert not award.get('eligibility_rules')


def test_exact_nus_positive_boolean_evidence_gate():
    rule = {'field':FIELD, 'operator':'equals', 'expected':True,
            'source_ids':[SOURCE], 'verified':True}
    validate_rule(rule)
    assert get_actual_value({FIELD:True}, rule) is True
    assert get_actual_value({FIELD:False}, rule) is False
    for invalid in ('true', 'false', 1, 0, {}, [], None):
        assert get_actual_value({FIELD:invalid}, rule) is None
    for invalid_source in (['src_monash_graduate_scholarship'],
                           ['src_nus_asean_research'], [SOURCE,SOURCE]):
        with pytest.raises(ValueError):
            validate_rule({**rule,'source_ids':invalid_source})
    with pytest.raises(ValueError):
        validate_rule({**rule, 'expected':False})


@pytest.mark.parametrize('facts,status', [
    ({'degree_level':'phd','has_nus_research_upper_honours_or_equivalent':True,
      FIELD:True}, 'satisfied'),
    ({'degree_level':'phd','has_nus_research_upper_honours_or_equivalent':True,
      FIELD:False}, 'violated'),
    ({'degree_level':'phd','has_nus_research_upper_honours_or_equivalent':True}, 'unknown'),
    ({'degree_level':'phd',FIELD:True}, 'unknown'),
    ({'degree_level':'research_master',FIELD:True,
      'has_nus_research_upper_honours_or_equivalent':False}, 'violated'),
    ({'degree_level':'master_coursework', FIELD:True,
      'has_nus_research_upper_honours_or_equivalent':True}, 'violated'),
    ({'degree_level':'phd',FIELD:'true',
      'has_nus_research_upper_honours_or_equivalent':True}, 'unknown'),
])
@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
def test_prolog_nus_real_institutional_scope(facts,status):
    awards,sources,reviews = catalog()
    award = next(x for x in awards if x['id'] == SID)
    rules = normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    result = evaluate_verified_tree(rules,facts,get_actual_value,set(award['source_ids']))
    assert result['status'] == status
    assert result['reasoning_engine'] == 'swi_prolog'
    preview = preview_staged_requirements(awards,sources,reviews,SID,facts)
    assert preview['overall_scholarship_eligibility'] == 'unknown'
    assert preview['eligibility_automation_activated'] is False


def test_nus_application_and_award_selection_are_not_eligibility_shortcuts():
    awards,sources,reviews=catalog()
    boundaries=reviews[SID]['policy_stage_boundaries_1c4d204']
    assert 'statement_of_purpose' in boundaries['graduate_application_readiness']
    assert 'research_potential' in boundaries['competitive_selection_not_hard_cutoffs']
    assert 'international_graduate_assistantship' in boundaries['postaward_obligations']
    assert all('statement_of_purpose' not in str(r) for r in reviews[SID]['requirements'])
    assert audit()['targets'][SID]['blocking_eligibility_findings'] == 0
    assert len(awards) == 54


def test_read_only_audit_exposes_nus_stage_boundaries_without_release():
    result = audit()
    boundaries = result['targets'][SID]['policy_stage_boundaries']
    assert 'research_degree_at_NUS' in boundaries['initial_scholarship_scope']
    assert 'recommendation_letters' in boundaries['graduate_application_readiness']
    assert boundaries['release_allowed'] is False
    assert result['blocker_summary']['blocking_eligibility_findings'] == 0
    assert result['no_release_performed'] is True
