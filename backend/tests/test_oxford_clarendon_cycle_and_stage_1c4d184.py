"""Oxford 2027/28 source/cycle and initial-vs-selection stage regression.

No provisional award, no student document uploads, no false initial release.
SWI-Prolog, not Python, evaluates staged applicant facts when available.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review, reconcile_research_findings
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'
STANDARD = 'src_oxford_standard_scholarship_terms_2027_28'
SCHEME = 'src_oxford_clarendon_scholarship'


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def snapshot():
    catalog = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    award = next(x for x in catalog if x['id'] == SID)
    return catalog, sources, reviews, award, reviews[SID]


def leaves(nodes):
    for item in nodes:
        if item.get('operator') == 'not':
            yield from leaves([item['rule']])
        elif item.get('operator') == 'conditional':
            yield from leaves([item['condition'], item['rule']])
        elif item.get('operator') in {'all', 'any', 'at_least'}:
            yield from leaves(item['rules'])
        else:
            yield item


def test_cycle_and_primary_source_ids_are_consistent():
    _, sources, _, award, review = snapshot()
    registry = {s['id']: s for s in sources}
    assert '2027/28' in award['application_cycle']
    assert '2027/28' in review['application_cycle']
    assert {SCHEME, STANDARD}.issubset(award['source_ids'])
    assert registry[SCHEME]['url'].endswith('/clarendon/applicants')
    assert registry[STANDARD]['url'].endswith('/standard-scholarship-selection-terms')
    assert len(registry) == len(sources)
    assert len({s['id'] for s in sources}) == len(sources)


def test_degree_rule_covers_all_study_modes_without_invented_exclusion():
    _, _, _, _, review = snapshot()
    rules = list(leaves(review['requirements']))
    scope = next(x for x in rules if x['id'] == 'oxford_clarendon_new_masters_or_dphil_scope')
    assert scope['field'] == 'degree_level'
    assert scope['expected'] == ['master_coursework', 'research_master', 'phd']
    assert 'full-time and part-time' in scope['evidence_excerpt']
    assert not any(x['field'] == 'is_full_time_study' for x in rules)


def test_general_terms_offer_waitlist_is_not_a_hard_initial_rule():
    _, sources, _, award, review = snapshot()
    f = next(x for x in review['research_findings']
             if x.get('key') == 'clarendon_2027_standard_terms_waitlist_and_offer')
    assert f['kind'] == 'selection'
    assert f['source_ids'] == [STANDARD]
    assert f['mapping_status'] == 'selection_stage_observation_not_automated'
    assert all(STANDARD not in x['source_ids'] for x in leaves(review['requirements']))
    links = reconcile_research_findings(review, list(leaves(review['requirements'])))
    assert not next(x for x in links if x['finding_index'] == review['research_findings'].index(f))['eligibility_blocking']
    proposal = normalize_review(award, review, sources)
    assert proposal['status'] == 'incomplete_review'
    assert proposal['eligibility_automation_activated'] is False
    assert award['eligibility_rules'] == []
    assert not award['verification']['eligibility_automation_ready']


def test_historical_deadline_and_competitive_papers_not_inferred_as_requirements():
    _, _, _, award, review = snapshot()
    fields = {leaf['field'] for leaf in leaves(review['requirements'])}
    assert 'application_status' not in fields
    assert 'today' not in fields
    assert 'gpa' not in fields
    assert not any(any(word in f.lower() for word in ('paper', 'rank', 'publication')) for f in fields)
    assert any(f['kind'] == 'competitive' and 'publications' in f['statement'].lower()
               for f in review['research_findings'])
    assert award['funding_details']['review_status'] == 'verified_components_not_full_cost_of_living_guarantee'
    assert len(read('data/verified/scholarships.json')) == 54
    assert summarize()['groups']['primary']['fully_verified'] == 10


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required (run on Mac)')
@pytest.mark.parametrize('profile,expected', [
    ({'degree_level':'phd', 'institutional_claims': {'oxford': {
        'has_applied_to_oxford_new_degree_by_course_funding_deadline': True}},
      'has_deferred_graduate_offer': False, 'is_continuing_same_degree': False}, 'satisfied'),
    ({'degree_level':'phd', 'institutional_claims': {'oxford': {
        'has_applied_to_oxford_new_degree_by_course_funding_deadline': True}},
      'has_deferred_graduate_offer': True, 'is_continuing_same_degree': False}, 'violated'),
    ({'degree_level':'phd', 'institutional_claims': {'oxford': {
        'has_applied_to_oxford_new_degree_by_course_funding_deadline': True}}}, 'unknown'),
])
def test_swi_prolog_evaluates_staged_subset_not_scholarship_release(profile, expected):
    catalog, sources, reviews, _, _ = snapshot()
    result = preview_staged_requirements(catalog, sources, reviews, SID, profile)
    assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert result['staged_requirements_result']['status'] == expected
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert not result['eligibility_automation_activated']
