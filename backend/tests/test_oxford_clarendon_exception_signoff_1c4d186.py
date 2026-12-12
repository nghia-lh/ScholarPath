"""Oxford Clarendon narrow exception signoff; does not release scholarship.

All applicant-status verdicts here are delegated to SWI-Prolog, never Python.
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


def snapshot():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    catalog = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    return catalog, sources, reviews, next(s for s in catalog if s['id'] == SID), reviews[SID]


def atomic(nodes):
    for rule in nodes:
        if rule.get('operator') == 'not':
            yield from atomic([rule['rule']])
        elif rule.get('operator') in ('all', 'any', 'at_least'):
            yield from atomic(rule['rules'])
        else:
            yield rule


def test_only_exception_gate_signed_off_with_direct_official_source_and_linked_ids():
    catalog, sources, _, award, review = snapshot()
    assert len(catalog) == 54
    assert review['exceptions_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    record = review['policy_family_reviews']['oxford_clarendon_applicant_exceptions_1c4d186']
    assert record['reviewed'] is True
    assert record['source_id'] in award['source_ids']
    assert record['official_url'] == award['official_scholarship_url']
    claims = list(atomic(review['requirements']))
    assert len(claims) == 4
    assert set(record['reviewed_requirement_ids']) == {
        'clarendon_no_deferred_graduate_offer', 'clarendon_not_continuing_same_degree'}
    links = reconcile_research_findings(review, claims)
    for rid in record['reviewed_requirement_ids']:
        claim = next(c for c in claims if c['id'] == rid)
        assert claim['evidence_reviewed'] is True and claim['evidence_excerpt']
        assert claim['source_ids'] == [record['source_id']]
        assert sum(1 for link in links if link['linked_requirement_id'] == rid
                   and link['link_verified'] and not link['eligibility_blocking']) == 1
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'incomplete_review'
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert normalized['missing_attestations'] == []
    assert not normalized['eligibility_automation_activated']
    assert award['eligibility_rules'] == []
    assert award['verification']['eligibility_automation_ready'] is False
    assert len(review['unresolved_mandatory_requirements']) == 3
    row = next(x for x in summarize()['groups']['primary']['per_scholarship'] if x['id']==SID)
    assert len(row['remaining_release_gates']) == 1
    assert row['findings'] == 0
    assert summarize()['groups']['primary']['fully_verified'] == 10


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required on Mac')
@pytest.mark.parametrize('degree,deferred,continuing,expected', [
    ('master_coursework', False, False, 'satisfied'),
    ('phd', False, False, 'satisfied'),
    ('phd', True, False, 'violated'),
    ('master_coursework', False, True, 'violated'),
    ('master_coursework', None, False, 'unknown'),
    ('phd', False, None, 'unknown'),
])
def test_real_prolog_staged_new_degree_and_exceptions(degree,deferred,continuing,expected):
    catalog, sources, reviews, _, _ = snapshot()
    profile = {'degree_level':degree, 'institutional_claims': {'oxford': {
        'has_applied_to_oxford_new_degree_by_course_funding_deadline': True}}}
    if deferred is not None:
        profile['has_deferred_graduate_offer'] = deferred
    if continuing is not None:
        profile['is_continuing_same_degree'] = continuing
    outcome = preview_staged_requirements(catalog, sources, reviews, SID, profile)
    assert outcome['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert outcome['staged_requirements_result']['status'] == expected
    assert outcome['overall_scholarship_eligibility'] == 'unknown'
    assert not outcome['eligibility_automation_activated']
