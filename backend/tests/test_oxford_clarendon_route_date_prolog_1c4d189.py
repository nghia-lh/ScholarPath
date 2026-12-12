"""Oxford source-bound 2027/28 route-deadline preview regression."""
import json
from pathlib import Path
import shutil
from unittest.mock import patch

import pytest

from backend.app.oxford_clarendon_route_preview import (
    _utc_second, preview_oxford_course_funding_deadline,
)
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'


def records():
    catalog = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    return catalog, sources, reviews, next(x for x in catalog if x['id'] == SID)


def test_timestamp_normalization_not_date_comparison():
    assert _utc_second('2026-12-02T12:00:00+00:00') == _utc_second('2026-12-02T12:00', timezone='Europe/London')
    assert _utc_second('2026-12-02') is None
    assert _utc_second('2026-12-02T11:00') is None
    assert _utc_second('not a timestamp') is None
    assert _utc_second('2026-02-30T12:00:00+00:00') is None


def test_unknown_course_does_not_become_violated_or_release():
    _, sources, reviews, award = records()
    for code in (None, 'other_oxford_degree', 'TM_999'):
        profile = {'preferred_course_code': code, 'oxford_application_submitted_at': '2026-11-01T10:00:00Z'}
        result = preview_oxford_course_funding_deadline(award, sources, reviews[SID], profile)
        assert result['status'] == 'unknown'
        assert result['overall_scholarship_eligibility'] == 'unknown'
        assert result['eligibility_automation_activated'] is False


def test_tampered_source_is_never_sent_to_prolog():
    _, sources, reviews, award = records()
    sources = [dict(s) for s in sources]
    target = next(s for s in sources if s['id'] == 'src_oxford_dphil_computer_science_2027_28')
    target['url'] = 'https://invalid.example/forged'
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        result = preview_oxford_course_funding_deadline(award, sources, reviews[SID], {
            'preferred_course_code': 'RD_CN1', 'oxford_application_submitted_at': '2026-12-01T12:00:00Z',
        })
        assert result['status'] == 'unknown'
        assert result['reason'] == 'untrusted_or_inconsistent_route_evidence'
        engine.assert_not_called()


def test_engine_is_sole_deadline_decider():
    _, sources, reviews, award = records()
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        engine.return_value = {'status': 'unknown', 'reasoning_engine': 'swi_prolog', 'conditions': []}
        result = preview_oxford_course_funding_deadline(award, sources, reviews[SID], {
            'preferred_course_code': 'RD_CN1', 'oxford_application_submitted_at': '2026-11-30T11:00:00Z',
        })
        assert result['status'] == 'unknown'  # Python must not declare success.
        assert engine.call_count == 1
        args = engine.call_args.args
        assert args[0][0]['operator'] == 'maximum'
        assert args[0][0]['source_ids'] == ['src_oxford_dphil_computer_science_2027_28']
        assert args[1]['oxford_application_submitted_at'] < args[0][0]['expected']


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('course,submitted,expected', [
    ('RD_CN1', '2026-12-02T11:59:00Z', 'satisfied'),
    ('RD_CN1', '2026-12-02T12:00:00Z', 'satisfied'),
    ('RD_CN1', '2026-12-02T12:00:00.500Z', 'violated'),
    ('RD_CN1', '2026-12-02T12:00:01Z', 'violated'),
    ('RD_CN1', '2026-12-02T12:01:00Z', 'violated'),
    ('TM_MF1', '2027-01-06T12:00:00Z', 'satisfied'),
    ('TM_MF1', '2027-01-06T12:01:00Z', 'violated'),
    ('RD_CN1', None, 'unknown'),
    ('RD_CN1', '2026-12-02', 'unknown'),
])
def test_prolog_only_route_deadline(course, submitted, expected):
    _, sources, reviews, award = records()
    result = preview_oxford_course_funding_deadline(award, sources, reviews[SID], {
        'preferred_course_code': course,
        'oxford_application_submitted_at': submitted,
    })
    assert result['status'] == expected
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_integration_always_keeps_oxford_unreleased():
    catalog, sources, reviews, _ = records()
    result = preview_staged_requirements(catalog, sources, reviews, SID, {
        'degree_level': 'phd', 'preferred_course_code': 'RD_CN1',
        'has_deferred_graduate_offer': False, 'is_continuing_same_degree': False,
        'oxford_application_submitted_at': '2026-12-02T12:01:00Z',
        'institutional_claims': {'oxford': {'has_applied_to_oxford_new_degree_by_course_funding_deadline': True}},
    })
    assert result['course_route_deadline_preview']['status'] == 'violated'
    # Do not silently replace the self-reported claim: this is a separate source-
    # verified observation, and application scheme eligibility remains UNKNOWN.
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert not result['eligibility_automation_activated']
