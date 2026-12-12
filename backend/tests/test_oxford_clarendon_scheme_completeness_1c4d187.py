"""Clarendon *scheme-wide initial* condition completeness, never award selection.

The three remaining release gates are intentionally closed. Student-provided facts
are evaluated only by SWI-Prolog; Python here asserts metadata/provenance.
"""
import json
from pathlib import Path
import shutil

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'


def records():
    read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
    catalog = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    return catalog, sources, reviews, next(s for s in catalog if s['id'] == SID), reviews[SID]


def leaves(seq):
    for n in seq:
        if n.get('operator') == 'not':
            yield from leaves([n['rule']])
        elif n.get('operator') in ('all', 'any', 'at_least'):
            yield from leaves(n['rules'])
        else:
            yield n


def test_scheme_wide_hard_requirements_signed_off_but_no_eligibility_release():
    catalog, sources, reviews, award, review = records()
    audit = review['policy_family_reviews']['oxford_clarendon_scheme_initial_completeness_1c4d187']
    assert review['mandatory_requirements_exhaustive'] is True
    assert audit['reviewed'] and not audit['release_claim']
    assert audit['source_id'] == award['official_scholarship_source_id']
    assert audit['official_url'] == award['official_scholarship_url']
    assert set(audit['reviewed_requirement_ids']) == {n['id'] for n in leaves(review['requirements'])}
    assert len(audit['reviewed_requirement_ids']) == 4
    assert all(n['source_ids'] == [audit['source_id']] and n['evidence_reviewed']
               and n['evidence_excerpt'] and n['evidence_locator'] for n in leaves(review['requirements']))
    assert review['programme_routes_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    assert award['eligibility_rules'] == []
    assert award['verification']['eligibility_automation_ready'] is False
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'incomplete_review'
    assert normalized['missing_attestations'] == []
    assert not normalized['eligibility_automation_activated']
    assert len(catalog) == 54
    assert len({s['id'] for s in sources}) == len(sources)


def test_course_deadline_source_does_not_invent_a_universal_deadline():
    _, sources, _, _, review = records()
    audit = review['policy_family_reviews']['oxford_clarendon_scheme_initial_completeness_1c4d187']
    deadline_source = next(s for s in sources if s['id'] == audit['course_deadline_source_id'])
    assert deadline_source['url'].endswith('/when-to-apply')
    assert 'not proof of any individual' in deadline_source['notes']
    assert all(n['field'] != 'application_status' for n in leaves(review['requirements']))
    assert all(n['field'] not in ('current_date', 'today', 'deadline_date') for n in leaves(review['requirements']))
    assert 'course-specific' in review['unresolved_mandatory_requirements'][0]
    assert audit['course_specific_deadline_status'] == 'requires_individual_course_evidence'


def test_no_invented_language_gpa_publication_or_nationality_cutoffs():
    _, _, _, _, review = records()
    fields = {n['field'] for n in leaves(review['requirements'])}
    assert not fields.intersection({'gpa', 'paper_count', 'core_rank', 'journal_quartile',
                                    'nationality', 'ielts', 'toefl', 'is_full_time_study'})
    absences = set(review['policy_family_reviews']['oxford_clarendon_scheme_initial_completeness_1c4d187']['published_absences'])
    assert 'no_nationality_restriction' in absences
    assert 'no_subject_area_restriction' in absences
    assert 'no_separate_clarendon_application' in absences
    assert any(f.get('kind') == 'competitive' and 'publications' in f.get('statement','').lower()
               for f in review['research_findings'])


def test_new_gate_state_does_not_change_ten_releases():
    result = summarize()
    row = next(s for s in result['groups']['primary']['per_scholarship'] if s['id'] == SID)
    assert row['findings'] == 0
    assert row['remaining_release_gates'] == ['automated_eligibility_allowed']
    assert result['groups']['primary']['fully_verified'] == 10
    assert result['full_catalog_count'] == 54


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required on Mac')
@pytest.mark.parametrize('degree,submitted,deferred,continuing,expected', [
    ('phd', True, False, False, 'satisfied'),
    ('master_coursework', True, False, False, 'satisfied'),
    ('research_master', True, False, False, 'satisfied'),
    ('bachelor', True, False, False, 'violated'),
    ('phd', False, False, False, 'violated'),
    ('phd', None, False, False, 'unknown'),
    ('phd', True, True, False, 'violated'),
    ('phd', True, False, True, 'violated'),
    ('phd', True, None, False, 'unknown'),
    ('phd', True, False, None, 'unknown'),
])
def test_prolog_scholarship_initial_scope_not_award(degree, submitted, deferred, continuing, expected):
    catalog, sources, reviews, _, _ = records()
    profile = {'degree_level':degree, 'nationality':'Vietnam',
               'papers':[{'title':'example', 'core_rank':'A*'}]}
    if submitted is not None:
        profile['institutional_claims']={'oxford':{
            'has_applied_to_oxford_new_degree_by_course_funding_deadline':submitted}}
    if deferred is not None:
        profile['has_deferred_graduate_offer']=deferred
    if continuing is not None:
        profile['is_continuing_same_degree']=continuing
    outcome=preview_staged_requirements(catalog,sources,reviews,SID,profile)
    assert outcome['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert outcome['staged_requirements_result']['status']==expected
    assert outcome['overall_scholarship_eligibility']=='unknown'
    assert not outcome['eligibility_automation_activated']
