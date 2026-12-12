"""2027/28 Oxford course route signoff is bounded, never a full Clarendon release."""
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app.oxford_clarendon_route_preview import (
    _bounded_route_signoff_valid,
    preview_oxford_course_funding_deadline,
)
from backend.app.requirement_normalizer import normalize_review
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'


def _data():
    def read(p):
        return json.loads((ROOT / p).read_text(encoding='utf-8'))
    awards = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    review = read('reports/requirement_reviews.json')[SID]
    return next(s for s in awards if s['id'] == SID), sources, review


def _profile(course='TM_MF1'):
    return {'preferred_course_code': course,
            'degree_level': 'master_coursework',
            'oxford_application_submitted_at': '2027-01-06T11:00:00+00:00',
            'has_deferred_graduate_offer': False,
            'is_continuing_same_degree': False}


def test_signoff_is_only_for_four_official_2027_courses_not_all_clarendon():
    award, sources, review = _data()
    routes = review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']['routes']
    signoff = review['policy_family_reviews']['oxford_clarendon_bounded_programme_signoff_1c4d196']
    assert signoff['reviewed'] is True
    assert review['programme_routes_reviewed'] is True
    assert set(signoff['programme_codes']) == {'RD_CN1', 'TM_MF1', 'TM_FB1', 'RD_SJ1'}
    assert len(routes) == signoff['programme_route_count'] == 4
    assert _bounded_route_signoff_valid(review, routes)
    assert signoff['release_claim'] is False
    assert signoff['global_eligibility_release_allowed'] is False
    assert review['automated_eligibility_allowed'] is False
    assert award['eligibility_rules'] == []
    assert award['verification']['eligibility_automation_ready'] is False
    official = {s['id']: s for s in sources}
    assert all(official[r['source_id']]['url'] == r['official_url']
               and r['source_id'] in award['source_ids'] for r in routes)
    assert normalize_review(award, review, sources)['status'] == 'incomplete_review'
    row = next(r for r in summarize()['groups']['primary']['per_scholarship'] if r['id'] == SID)
    assert row['remaining_release_gates'] == ['automated_eligibility_allowed']
    assert row['unresolved_review_items'] == 3
    assert summarize()['groups']['primary']['fully_verified'] == 10


@pytest.mark.parametrize('mutation', [
    lambda r: r['policy_family_reviews']['oxford_clarendon_bounded_programme_signoff_1c4d196'].update(programme_codes=['RD_CN1']),
    lambda r: r['policy_family_reviews']['oxford_clarendon_bounded_programme_signoff_1c4d196'].update(global_eligibility_release_allowed=True),
    lambda r: r['policy_family_reviews']['oxford_clarendon_bounded_programme_signoff_1c4d196'].update(programme_route_count=5),
    lambda r: r['policy_family_reviews']['oxford_clarendon_bounded_programme_signoff_1c4d196'].update(official_route_source_ids=['untrusted']),
    lambda r: r.update(automated_eligibility_allowed=True),
])
def test_inconsistent_signoff_never_sends_eligibility_facts_to_prolog(mutation):
    award, sources, review = _data()
    tampered = deepcopy(review)
    mutation(tampered)
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        out = preview_oxford_course_funding_deadline(award, sources, tampered, _profile())
    assert out['status'] == 'unknown'
    assert out['reason'] == 'bounded_route_signoff_mismatch'
    assert out['overall_scholarship_eligibility'] == 'unknown'
    assert out['eligibility_automation_activated'] is False
    engine.assert_not_called()


def test_unverified_course_stays_unknown_not_ineligible():
    award, sources, review = _data()
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        out = preview_oxford_course_funding_deadline(award, sources, review, _profile('RD_UNKNOWN'))
    assert out['reason'] == 'unverified_course_route'
    assert out['status'] == 'unknown'
    engine.assert_not_called()


def test_verified_course_deadline_is_still_delegated_to_swi_prolog():
    award, sources, review = _data()
    with patch('backend.app.oxford_clarendon_route_preview.evaluate_verified_tree') as engine:
        engine.return_value = {'status': 'unknown', 'reasoning_engine': 'swi_prolog', 'conditions': []}
        out = preview_oxford_course_funding_deadline(award, sources, review, _profile())
    assert engine.call_count == 1
    assert engine.call_args.args[0][0]['operator'] == 'maximum'
    assert out['status'] == 'unknown'
    assert out['reasoning_engine'] == 'swi_prolog'
    assert out['overall_scholarship_eligibility'] == 'unknown'
