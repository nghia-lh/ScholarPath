"""GUPRS 2027: policy-to-Prolog mapping completeness is NOT eligibility."""
import copy
import json
from pathlib import Path

from scripts.audit_research_mvp_1c4d144 import (
    _guprs_policy_coverage, audit, GUPRS_2027_POLICY_SECTIONS,
)

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guprs'


def _review():
    return json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]


def test_all_public_initial_application_sections_have_exact_source_bound_groups():
    rows = _guprs_policy_coverage(_review())
    assert len(rows) == len(GUPRS_2027_POLICY_SECTIONS) == 8
    assert all(row['mapping_verified'] for row in rows)
    assert len({row['key'] for row in rows}) == 8


def test_bad_or_operator_is_not_mistaken_for_equivalent_prolog_policy():
    review = copy.deepcopy(_review())
    prior = next(r for r in review['requirements']
                 if r.get('operator') == 'any' and
                 any(x.get('field') == 'has_guprs_2027_no_previous_equivalent_award'
                     for x in r['rules']))
    prior['operator'] = 'all'
    rows = _guprs_policy_coverage(review)
    assert not next(x for x in rows if x['key'] == 'prior_equivalent_award')['mapping_verified']


def test_missing_evidence_or_wrong_scholarship_source_fails_mapping():
    review = copy.deepcopy(_review())
    target = next(r for r in review['requirements'] if
                  r.get('field') == 'has_guprs_2027_eligible_hdr_entry_or_enrolment')
    target['source_ids'] = ['src_griffith_guiprs']
    assert not next(x for x in _guprs_policy_coverage(review)
                    if x['key'] == 'hdr_entry')['mapping_verified']
    target['source_ids'] = ['src_griffith_guprs']
    target['evidence_reviewed'] = False
    assert not next(x for x in _guprs_policy_coverage(review)
                    if x['key'] == 'hdr_entry')['mapping_verified']


def test_no_signoff_from_complete_staging_and_no_other_award_changed():
    report = audit()
    assert not report['all_still_blocked']
    guprs = next(x for x in report['scholarships'] if x['id'] == SID)
    assert guprs['official_policy_sections_mapped'] == 8
    assert guprs['official_policy_sections_total'] == 8
    assert guprs['overall_eligibility'] == 'unknown'
    assert guprs['eligibility_release'] is True
    assert not guprs['release_blockers']
    assert _review()['automated_eligibility_allowed'] is True
    for row in report['scholarships']:
        assert row['overall_eligibility'] == 'unknown'
        assert row['eligibility_release'] is (row['id'] != 'oxford_clarendon_scholarship')


def test_policy_cycle_label_does_not_accidentally_reference_guiprs():
    cycle = _review()['application_cycle']
    assert '2027' in cycle
    assert 'GUPRS' in cycle and 'GUIPRS' not in cycle
