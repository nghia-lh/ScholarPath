"""A course-choice what-if must vary its degree fact along with its course.

The resolver constructs consistent *facts*; only SWI-Prolog returns rule truth.
"""
from copy import deepcopy
from unittest.mock import patch

import pytest

from backend.app.oxford_route_what_if import OxfordRouteWhatIfError

from backend.app.oxford_route_what_if import compare_oxford_course_choices

BASE = {
    'degree_level': 'phd',
    'oxford_entry_cycle': '2027/28',
    'has_deferred_graduate_offer': False,
    'is_continuing_same_degree': False,
    'oxford_application_submitted_at': '2026-12-01T10:00:00Z',
}


def test_course_and_target_degree_vary_as_a_single_hypothetical_without_mutating_baseline():
    profile = deepcopy(BASE)
    captured = []

    def record(award, sources, review, scenario, rules):
        captured.append(deepcopy(scenario))
        return {
            'status': 'unknown', 'reason': 'mock_scenario_capture',
            'overall_scholarship_eligibility': 'unknown',
            'eligibility_automation_activated': False,
        }

    with patch('backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope', side_effect=record):
        out = compare_oxford_course_choices(profile, acknowledge_hypothetical=True)

    assert profile == BASE
    assert [(x['preferred_course_code'], x['degree_level']) for x in captured] == [
        ('RD_CN1', 'phd'),
        ('TM_MF1', 'master_coursework'),
        ('TM_FB1', 'master_coursework'),
        ('RD_SJ1', 'phd'),
    ]
    assert out['scenario_dimensions'] == ['preferred_course_code', 'degree_level']
    assert out['baseline_degree_level'] == 'phd'
    assert [x['degree_changed_with_course'] for x in out['alternatives']] == [False, True, True, False]
    assert all(x['overall_scholarship_eligibility'] == 'unknown' for x in out['alternatives'])
    assert all(x['award_selection'] == 'not_evaluated' for x in out['alternatives'])
    assert all(x['admission_eligibility'] == 'not_evaluated' for x in out['alternatives'])


def test_missing_baseline_degree_still_uses_source_scoped_course_degree_in_each_scenario():
    captured = []

    def record(award, sources, review, scenario, rules):
        captured.append(scenario['degree_level'])
        return {'status': 'unknown', 'overall_scholarship_eligibility': 'unknown',
                'eligibility_automation_activated': False}

    with patch('backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope', side_effect=record):
        out = compare_oxford_course_choices({k:v for k,v in BASE.items() if k != 'degree_level'}, acknowledge_hypothetical=True)
    assert captured == ['phd', 'master_coursework', 'master_coursework', 'phd']
    assert out['baseline_degree_level'] is None
    assert all(r['degree_changed_with_course'] is True for r in out['alternatives'])


@pytest.mark.parametrize("forged_status", ["satisfied", "violated"])
@pytest.mark.parametrize("forged_reason", [None, "not_from_prolog", "verified_course_initial_rule_tree_evaluated_by_prolog"])
def test_what_if_never_accepts_non_prolog_positive_or_negative_status(forged_status, forged_reason):
    """A status without authentic engine provenance must fail closed.

    Prior code checked the reasoning engine only when an optional reason was
    equal to a particular marker. A fake SATISFIED with missing reason passed.
    """
    def forged(*args):
        return {
            "status": forged_status,
            "reason": forged_reason,
            "reasoning_engine": "python",
            "overall_scholarship_eligibility": "unknown",
            "eligibility_automation_activated": False,
        }
    with patch("backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope", side_effect=forged):
        with pytest.raises(OxfordRouteWhatIfError, match="SWI-Prolog"):
            compare_oxford_course_choices(BASE, acknowledge_hypothetical=True)


def test_what_if_never_accepts_status_with_missing_provenance_even_if_reason_missing():
    def forged(*args):
        return {"status": "satisfied", "reason": None,
                "overall_scholarship_eligibility": "unknown",
                "eligibility_automation_activated": False}
    with patch("backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope", side_effect=forged):
        with pytest.raises(OxfordRouteWhatIfError, match="SWI-Prolog"):
            compare_oxford_course_choices(BASE, acknowledge_hypothetical=True)


def test_what_if_unknown_before_prolog_is_still_safe():
    def unknown(*args):
        return {"status": "unknown", "reason": "unreviewed_oxford_entry_cycle",
                "reasoning_engine": None,
                "overall_scholarship_eligibility": "unknown",
                "eligibility_automation_activated": False}
    with patch("backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope", side_effect=unknown):
        response = compare_oxford_course_choices(BASE, acknowledge_hypothetical=True)
    assert {item["initial_conditions_status"] for item in response["alternatives"]} == {"unknown"}
    assert response["overall_scholarship_eligibility"] == "unknown"


def test_what_if_rejects_forged_official_evidence_ids_even_if_engine_claims_prolog():
    def forged(*args):
        return {"status": "satisfied",
                "reason": "verified_course_initial_rule_tree_evaluated_by_prolog",
                "reasoning_engine": "swi_prolog",
                "source_ids": ["src_not_a_real_oxford_course"],
                "overall_scholarship_eligibility": "unknown",
                "eligibility_automation_activated": False}
    with patch("backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope", side_effect=forged):
        with pytest.raises(OxfordRouteWhatIfError, match="evidence provenance"):
            compare_oxford_course_choices(BASE, acknowledge_hypothetical=True)


def test_what_if_out_of_scope_unknown_uses_only_reviewed_route_source():
    def unknown(*args):
        return {"status": "unknown", "reason": "unreviewed_oxford_entry_cycle",
                "source_ids": ["attacker_controlled"],
                "overall_scholarship_eligibility": "unknown",
                "eligibility_automation_activated": False}
    with patch("backend.app.oxford_route_what_if.preview_oxford_verified_course_initial_scope", side_effect=unknown):
        out = compare_oxford_course_choices(BASE, acknowledge_hypothetical=True)
    assert all("attacker_controlled" not in r["source_ids"] for r in out["alternatives"])
    assert all(len(r["source_ids"]) == 1 for r in out["alternatives"])
