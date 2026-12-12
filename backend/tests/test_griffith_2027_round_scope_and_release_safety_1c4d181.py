"""2027 Griffith HDR route visibility and standard/strategic release safeguards.

Official pages:
  https://www.griffith.edu.au/apply/research-study
  https://www.griffith.edu.au/research-study/scholarships/guiprs
  https://www.griffith.edu.au/research-study/scholarships/guprs

Application dates are readiness information. They never act as scholarship
eligibility evidence, and strategic-variant rules must not be invented.
"""
import copy
import json
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
AWARDS = ('griffith_guiprs', 'griffith_guprs')


def dataset():
    awards = {a['id']: a for a in json.loads((ROOT/'data/verified/scholarships.json').read_text())}
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    sources = json.loads((ROOT/'data/verified/sources.json').read_text())
    return awards, reviews, sources


def test_2027_rounds_identical_for_the_same_griffith_hdr_application_route():
    awards, _, sources = dataset()
    assert any(s['id']=='src_griffith_research_2027_key_dates' and s['url']=='https://www.griffith.edu.au/apply/research-study' for s in sources)
    guiprs = awards['griffith_guiprs']['application_round_guidance']
    guprs = awards['griffith_guprs']['application_round_guidance']
    assert guiprs['cycle'] == guprs['cycle'] == '2027'
    assert guiprs['eligibility_effect'] == guprs['eligibility_effect'] == 'none'
    assert guiprs['nature'] == guprs['nature'] == 'application_window_information_only'
    assert guiprs['source_ids'] == guprs['source_ids'] == ['src_griffith_research_2027_key_dates']
    assert guiprs['rounds'] == guprs['rounds']
    assert len(guiprs['rounds']) == 3


def test_international_pathway_round_does_not_become_open_merit_for_everyone():
    awards, _, _ = dataset()
    for award_id in AWARDS:
        rounds = {r['id']:r for r in awards[award_id]['application_round_guidance']['rounds']}
        first = rounds['2027_international_round_1']
        second = rounds['2027_international_griffith_pathway_round_2']
        assert first['status_as_of_2026_12_10'] == 'closed'
        assert first['deadline'] == 'not_specified_in_source_excerpt'
        assert second['opens'] == '2026-11-02'
        assert second['closes'] == '2027-02-05'
        assert 'Pathway' in second['audience']
        assert '40 credit points' in second['note']
        assert '10 years' in second['note']
        assert 'Round 2' not in first['audience']


def test_standard_source_does_not_authorise_unreviewed_strategic_variant():
    awards, reviews, sources = dataset()
    for sid in AWARDS:
        policy = reviews[sid]['policy_family_reviews']['griffith_2027_standard_vs_strategic_scope_1c4d181']
        assert policy['strategic_allocation_additional_requirements_possible'] is True
        assert policy['strategic_allocation_applicant_rules_verified_exhaustively'] is False
        assert policy['application_round_and_deadline_not_academic_eligibility'] is True
        assert policy['decision_engine'] == 'swi_prolog_only'
        assert reviews[sid]['mandatory_requirements_exhaustive'] is True  # STANDARD umbrella only
        assert reviews[sid]['automated_eligibility_allowed'] is True
        assert awards[sid]['eligibility_rules']
        assert awards[sid]['verification']['eligibility_automation_ready']
        report = normalize_review(awards[sid], reviews[sid], sources)
        assert report['status'] == 'ready_for_human_release_review'
        assert report['proposed_eligibility_rules']
        assert report['eligibility_blocking_finding_count'] == 0
    assert summarize()['groups']['primary']['fully_verified'] == 10


def test_fake_release_without_completion_does_not_pass_evidence_review():
    awards, reviews, sources = dataset()
    for sid in AWARDS:
        award = copy.deepcopy(awards[sid])
        review = copy.deepcopy(reviews[sid])
        review['mandatory_requirements_exhaustive'] = False
        review['automated_eligibility_allowed'] = True
        # A single release toggle is not sufficient; it cannot manufacture
        # reviewed strategic eligibility or waive an unfinished mandatory gate.
        result = normalize_review(award, review, sources)
        assert result['status'] == 'incomplete_review'
        assert result['eligibility_blocking_finding_count'] == 0
