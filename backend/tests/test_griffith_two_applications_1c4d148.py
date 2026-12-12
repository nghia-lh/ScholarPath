"""Verified 2027 Griffith application-frequency policy, source scoped and Prolog-only.

Official GUIPRS/GUPRS 'How to apply': maximum two applications in five years
for consideration in scholarship ranking/selection. User attests the current
submission is within limit; no number is guessed from missing profile history.
"""
import json
import shutil
from pathlib import Path
import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
CASES = (
    ('griffith_guiprs', 'has_guiprs_2027_within_two_applications_five_years'),
    ('griffith_guprs', 'has_guprs_2027_within_two_applications_five_years'),
)


def reviewed_rule(sid, field):
    catalog = next(x for x in json.loads((ROOT / 'data/verified/scholarships.json').read_text()) if x['id'] == sid)
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    rules = normalize_review(catalog, reviews[sid], sources)['proposed_eligibility_rules']
    found = [r for r in rules if r.get('field') == field]
    assert len(found) == 1
    return found[0]


@pytest.mark.parametrize('sid,field', CASES)
def test_official_2027_source_and_release_stays_blocked(sid, field):
    rule = reviewed_rule(sid, field)
    assert rule['source_ids'] == ['src_' + sid]
    assert rule['evidence_reviewed'] is True
    assert rule['operator'] == 'equals' and rule['expected'] is True
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    assert reviews[sid]['automated_eligibility_allowed'] is True
    catalog = next(x for x in json.loads((ROOT / 'data/verified/scholarships.json').read_text()) if x['id'] == sid)
    assert catalog['eligibility_rules']


@pytest.mark.parametrize('sid,field', CASES)
def test_missing_invalid_and_other_award_values_do_not_become_true(sid, field):
    rule = reviewed_rule(sid, field)
    other = 'griffith_guprs' if sid == 'griffith_guiprs' else 'griffith_guiprs'
    assert get_actual_value({}, rule) is None
    assert get_actual_value({'institutional_claims': {sid: {field: 'yes'}}}, rule) is None
    assert get_actual_value({'institutional_claims': {other: {field: True}}}, rule) is None
    assert get_actual_value({'institutional_claims': {sid: {field: True}}}, rule) is True
    assert get_actual_value({'institutional_claims': {sid: {field: False}}}, rule) is False
    bad = dict(rule, source_ids=['src_' + other])
    with pytest.raises(ValueError):
        validate_rule(bad)
    assert get_actual_value({'institutional_claims': {sid: {field: True}}}, bad) is None


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires SWI-Prolog')
@pytest.mark.parametrize('sid,field', CASES)
@pytest.mark.parametrize('answer,status', [(True, 'satisfied'), (False, 'violated'), (None, 'unknown')])
def test_real_prolog_decides_application_frequency(sid, field, answer, status):
    rule = reviewed_rule(sid, field)
    profile = {'institutional_claims': {sid: {field: answer}}}
    result = evaluate_verified_tree([rule], profile, get_actual_value, {'src_' + sid})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status


def test_frontend_has_real_explicit_answer_and_no_automatic_success():
    app = (ROOT / 'frontend/src/App.tsx').read_text()
    for sid, field in CASES:
        assert f'{field}: "",' in app
        assert f'{field}: profile.{field} === "" ? null : profile.{field} === "yes"' in app
        assert f'field: "{field}"' in app
