"""GUPRS 2027 standard-condition review gates, without early eligibility release."""
import json
from pathlib import Path
from unittest.mock import patch

from scripts.audit_research_mvp_1c4d144 import audit

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_guprs'
REVIEW_PATH = ROOT / 'reports/requirement_reviews.json'


def _guprs_report():
    return next(row for row in audit()['scholarships'] if row['id'] == SID)


def test_standard_2027_exceptions_and_cycle_are_reviewed_but_not_released():
    review = json.loads(REVIEW_PATH.read_text())[SID]
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    item = _guprs_report()
    assert item['official_policy_sections_mapped'] == 8
    assert not item['release_blockers']
    assert item['eligibility_release']
    assert item['overall_eligibility'] == 'unknown'  # candidate facts not supplied
    assert len(item['unresolved_mandatory']) == 0


def test_reviewed_exceptions_signoff_fails_closed_if_one_policy_or_is_corrupted():
    data = json.loads(REVIEW_PATH.read_text())
    rows = data[SID]['requirements']
    prior_award = next(r for r in rows if r.get('operator') == 'any'
                       and any(c.get('field') == 'has_guprs_2027_no_previous_equivalent_award'
                               for c in r['rules']))
    prior_award['operator'] = 'all'
    # Feed changed staged reviews only; catalog remains real.
    original_read_text = Path.read_text

    def patched_read(path, *args, **kwargs):
        if str(path) == str(REVIEW_PATH):
            return json.dumps(data)
        return original_read_text(path, *args, **kwargs)

    with patch.object(Path, 'read_text', patched_read):
        report = _guprs_report()
    assert 'guprs_2027_policy_section_mapping_incomplete' in report['release_blockers']
    assert 'reviewed_exceptions_mapping_invalid' in report['release_blockers']
    assert 'reviewed_2027_cycle_mapping_invalid' in report['release_blockers']


def test_reviewed_2027_cycle_must_match_official_cycle():
    data = json.loads(REVIEW_PATH.read_text())
    data[SID]['application_cycle'] = 'undated'
    original_read_text = Path.read_text

    def patched_read(path, *args, **kwargs):
        if str(path) == str(REVIEW_PATH):
            return json.dumps(data)
        return original_read_text(path, *args, **kwargs)

    with patch.object(Path, 'read_text', patched_read):
        report = _guprs_report()
    assert 'reviewed_2027_cycle_mapping_invalid' in report['release_blockers']
