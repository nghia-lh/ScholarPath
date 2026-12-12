"""Oxford Clarendon exception evidence reconciliation and Prolog truth-table guards.

Historical cycle expiration is not a student eligibility fact.  Selection-stage
conditions, grades and publication ranks must not be fabricated as hard rules.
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
SOURCE = 'src_oxford_clarendon_scholarship'


def fixture():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    scholarships = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    item = next(s for s in scholarships if s['id'] == SID)
    return scholarships, sources, reviews, item, reviews[SID]


def leaves(nodes):
    for node in nodes:
        if node.get('operator') == 'not':
            yield from leaves([node['rule']])
        elif node.get('operator') in ('all','any','at_least'):
            yield from leaves(node['rules'])
        elif node.get('operator') == 'conditional':
            yield from leaves([node['condition'],node['rule']])
        else:
            yield node


def test_both_exception_findings_link_to_existing_source_bound_prolog_leaves():
    _, sources, _, award, review = fixture()
    claims = list(leaves(review['requirements']))
    assert len(claims) == 4
    links = reconcile_research_findings(review, claims)
    ids = {'clarendon_no_deferred_graduate_offer', 'clarendon_not_continuing_same_degree'}
    by_id = {x['id']: x for x in claims}
    for rid in ids:
        assert by_id[rid]['evidence_reviewed'] and by_id[rid]['evidence_excerpt']
        assert by_id[rid]['source_ids'] == [SOURCE]
        matched = [l for l in links if l['linked_requirement_id'] == rid]
        assert len(matched) == 1 and matched[0]['link_verified']
        assert not matched[0]['eligibility_blocking']
    proposal = normalize_review(award, review, sources)
    assert proposal['eligibility_blocking_finding_count'] == 0
    assert proposal['status'] == 'incomplete_review'
    assert not proposal['eligibility_automation_activated']


def test_reconciliation_does_not_release_or_mutate_unrelated_catalog():
    catalog, _, _, award, review = fixture()
    assert len(catalog) == 54
    assert award['eligibility_rules'] == []
    assert not award['verification']['eligibility_automation_ready']
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    row = next(x for x in summarize()['groups']['primary']['per_scholarship'] if x['id']==SID)
    assert row['findings']==0
    assert len(row['remaining_release_gates'])==1
    assert summarize()['groups']['primary']['fully_verified']==10
    fields={x['field'] for x in leaves(review['requirements'])}
    assert 'gpa' not in fields
    assert 'application_status' not in fields
    assert not any('paper' in x or 'publication' in x for x in fields)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required on Mac')
@pytest.mark.parametrize('degree,deferred,continuing,deadline,expected', [
    ('phd', False, False, True, 'satisfied'),
    ('research_master', False, False, True, 'satisfied'),
    ('master_coursework', False, False, True, 'satisfied'),
    ('phd', True, False, True, 'violated'),
    ('phd', False, True, True, 'violated'),
    ('phd', False, False, False, 'violated'),
    ('bachelor', False, False, True, 'violated'),
    ('phd', None, False, True, 'unknown'),
    ('phd', False, None, True, 'unknown'),
    ('phd', False, False, None, 'unknown'),
])
def test_swi_prolog_exception_truth_table(degree,deferred,continuing,deadline,expected):
    catalog,sources,reviews,_,_=fixture()
    profile={'degree_level': degree}
    if deferred is not None: profile['has_deferred_graduate_offer']=deferred
    if continuing is not None: profile['is_continuing_same_degree']=continuing
    if deadline is not None:
        profile['institutional_claims']={'oxford': {
            'has_applied_to_oxford_new_degree_by_course_funding_deadline':deadline}}
    result=preview_staged_requirements(catalog,sources,reviews,SID,profile)
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['staged_requirements_result']['status']==expected
    assert result['overall_scholarship_eligibility']=='unknown'
    assert not result['eligibility_automation_activated']
