"""Two verified 2027/28 Oxford CS routes; staged applicant inference remains SWI-Prolog only.

The two route facts are NEVER interpreted as proof of application, admission, or
full Clarendon release. No Python comparison can decide student eligibility.
"""
import json
from pathlib import Path
import shutil
import pytest

from backend.app.requirement_normalizer import normalize_review
from scripts.report_mvp_readiness import summarize
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'


def records():
    load = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    catalog = load('data/verified/scholarships.json')
    source = load('data/verified/sources.json')
    reviews = load('reports/requirement_reviews.json')
    return catalog, source, reviews, next(s for s in catalog if s['id'] == SID), reviews[SID]


def test_distinct_official_deadlines_do_not_become_universal_cutoff():
    _, sources, _, _, review = records()
    audit = review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']
    source_by_id = {s['id']: s for s in sources}
    assert audit['reviewed'] and audit['route_count'] == 4
    assert not audit['release_claim']
    routes = {x['course_code']: x for x in audit['routes']}
    assert set(routes) == {'RD_CN1', 'TM_MF1', 'TM_FB1', 'RD_SJ1'}
    assert routes['RD_CN1']['degree_level'] == 'phd'
    assert routes['RD_CN1']['funding_deadline_local_date'] == '2026-12-02'
    assert routes['TM_MF1']['degree_level'] == 'master_coursework'
    assert routes['TM_MF1']['funding_deadline_local_date'] == '2027-01-06'
    assert all(route['time_zone'] == 'Europe/London' and route['funding_deadline_local_time'] == '12:00'
               for route in routes.values())
    assert all(route['source_id'] in source_by_id and
               source_by_id[route['source_id']]['url'] == route['official_url']
               for route in routes.values())
    assert len(sources) == len(source_by_id) and len(sources) >= 82
    assert 'March' in source_by_id[routes['RD_CN1']['source_id']]['notes']


def test_route_verification_not_a_release_or_prolog_shortcut():
    catalog, sources, _, award, review = records()
    assert len(catalog) == 54
    assert review['programme_routes_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    assert award['eligibility_rules'] == []
    assert not award['verification']['eligibility_automation_ready']
    proposal = normalize_review(award, review, sources)
    assert proposal['status'] == 'incomplete_review'
    assert proposal['missing_attestations'] == []
    assert not proposal['eligibility_automation_activated']
    row = next(x for x in summarize()['groups']['primary']['per_scholarship'] if x['id'] == SID)
    assert row['remaining_release_gates'] == ['automated_eligibility_allowed']
    assert summarize()['groups']['primary']['fully_verified'] == 10
    assert not any(x['field'] in {'submission_date', 'current_date', 'course_code'} for x in review['requirements'] if 'field' in x)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('course,level,claim,expected', [
    ('RD_CN1','phd',True,'satisfied'),
    ('TM_MF1','master_coursework',True,'satisfied'),
    ('RD_CN1','phd',False,'violated'),
    ('TM_MF1','master_coursework',None,'unknown'),
])
def test_course_examples_rely_on_self_reported_claim_and_prolog_not_python(course,level,claim,expected):
    catalog,sources,reviews,_,_ = records()
    profile = {'degree_level': level, 'preferred_course_code': course,
               'has_deferred_graduate_offer':False,'is_continuing_same_degree':False}
    if claim is not None:
        profile['institutional_claims']={'oxford':{'has_applied_to_oxford_new_degree_by_course_funding_deadline':claim}}
    result=preview_staged_requirements(catalog,sources,reviews,SID,profile)
    assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert result['staged_requirements_result']['status'] == expected
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert not result['eligibility_automation_activated']
