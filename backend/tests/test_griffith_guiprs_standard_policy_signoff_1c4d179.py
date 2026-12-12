"""2027 GUIPRS provider-scoped review and source-gated real SWI-Prolog truth table.

The standard umbrella GUIPRS 2027 terms have been reviewed, NOT every strategic
allocation or individual research program route. This never authorizes release.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guiprs'
OTHER = 'griffith_guprs'
FIELDS = (
    'is_guiprs_2027_non_domestic_student',
    'has_guiprs_2027_eligible_hdr_enrolment',
    'has_guiprs_2027_honours_2a_or_equivalent',
    'has_guiprs_2027_within_two_applications_five_years',
)


def dataset():
    read = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    awards = {a['id']: a for a in read('data/verified/scholarships.json')}
    return awards, read('reports/requirement_reviews.json'), read('data/verified/sources.json')


def verified_rules():
    awards, reviews, sources = dataset()
    target = awards[SID]
    return normalize_review(target, reviews[SID], sources)['proposed_eligibility_rules'], target


def test_guiprs_2027_official_scope_review_is_partial_and_release_is_closed():
    awards, reviews, sources = dataset()
    assert len(awards) == len(reviews) == 54
    r = reviews[SID]
    assert r['exceptions_reviewed'] is True
    assert r['programme_routes_reviewed'] is True
    assert r['cycle_evidence_reviewed'] is True
    assert r['mandatory_requirements_exhaustive'] is True
    assert r['automated_eligibility_allowed'] is True
    assert awards[SID]['verification']['eligibility_automation_ready'] is True
    assert awards[SID]['eligibility_rules']
    audit = r['policy_family_reviews']['griffith_guiprs_2027_standard_policy_scope_1c4d179']
    assert audit['official_url'] == next(s['url'] for s in sources if s['id'] == audit['source_id'])
    assert audit['cycle'] == '2027 Conditions of Award'
    assert audit['prolog_decision_engine'] == 'swi_prolog_only'
    assert audit['outstanding_release_checks'] == ['mandatory_requirements_exhaustive', 'automated_eligibility_allowed']  # historical audit snapshot
    assert len(r['unresolved_mandatory_requirements']) == 0
    matrix = summarize()['groups']['primary']['per_scholarship']
    entry = next(x for x in matrix if x['id'] == SID)
    assert entry['findings'] == 0
    assert entry['remaining_release_gates'] == []
    assert summarize()['groups']['primary']['fully_verified'] == 10


def test_2027_postaward_reclassification_preserves_record_but_never_creates_applicant_rule():
    awards, reviews, sources = dataset()
    findings = reviews[SID]['research_findings']
    post_award = [x for x in findings if 'on-campus enrolment' in x.get('statement', '')]
    assert len(post_award) == 1
    assert post_award[0]['kind'] == 'post_award'
    assert '4.3' in post_award[0]['evidence_locator']
    assert all(row.get('field') != 'is_full_time_study' for row in reviews[SID]['requirements'])
    normalized = normalize_review(awards[SID], reviews[SID], sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert not any(x['eligibility_blocking'] for x in normalized['finding_links'])
    # A source-linked requirement must remain, and status alone must not open the gate.
    attempt = next(x for x in findings if x.get('key') == '2027_application_attempt_limit_1c4d148')
    assert attempt['mapping_status'] == 'mapped_to_reviewed_rule'
    matching = next(x for x in reviews[SID]['requirements'] if x['id'] == attempt['requirement_id'])
    assert matching['field'] == 'has_guiprs_2027_within_two_applications_five_years'
    assert matching['source_ids'] == attempt['source_ids']


def test_source_scope_is_required_for_guiprs_rules():
    rules, award = verified_rules()
    assert len(rules) == 5
    assert all(x['source_ids'] == ['src_griffith_guiprs'] for x in rules)
    assert {x['field'] for x in rules if x.get('field') in FIELDS} == set(FIELDS)
    assert award['source_ids'] == ['src_griffith_guiprs']


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('degree,changes,expected', [
    ('research_master', {}, 'satisfied'),
    ('phd', {}, 'satisfied'),
    ('master_coursework', {}, 'violated'),
    ('research_master', {'is_guiprs_2027_non_domestic_student': False}, 'violated'),
    ('research_master', {'has_guiprs_2027_eligible_hdr_enrolment': False}, 'violated'),
    ('research_master', {'has_guiprs_2027_honours_2a_or_equivalent': False}, 'violated'),
    ('research_master', {'has_guiprs_2027_within_two_applications_five_years': False}, 'violated'),
    ('research_master', {'has_guiprs_2027_eligible_hdr_enrolment': None}, 'unknown'),
    ('research_master', {'has_guiprs_2027_honours_2a_or_equivalent': None}, 'unknown'),
    ('research_master', {'has_guiprs_2027_within_two_applications_five_years': None}, 'unknown'),
])
def test_standard_2027_guiprs_full_tree_prolog(degree, changes, expected):
    rules, award = verified_rules()
    claims = dict.fromkeys(FIELDS, True)
    claims.update(changes)
    profile = {'degree_level': degree, 'institutional_claims': {SID: claims}}
    result = evaluate_verified_tree(rules, profile, get_actual_value, set(award['source_ids']))
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_cross_scholarship_guprs_inputs_never_satisfy_guiprs():
    rules, award = verified_rules()
    profile = {'degree_level': 'research_master', 'institutional_claims': {OTHER: dict.fromkeys(FIELDS, True)}}
    outcome = evaluate_verified_tree(rules, profile, get_actual_value, set(award['source_ids']))
    assert outcome['reasoning_engine'] == 'swi_prolog'
    assert outcome['status'] == 'unknown'
