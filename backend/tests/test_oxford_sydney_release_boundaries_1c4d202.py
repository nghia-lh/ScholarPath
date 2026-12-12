"""Batch 202 — cycle-scoped Sydney evidence and Oxford release boundaries.

These are source/evidence assertions, NOT substitute Prolog eligibility verdicts.
"""
import copy
from unittest.mock import patch
import pytest
from scripts import audit_research_release_candidates_1c4d198 as audit_module


def test_official_sydney_2027_candidate_is_named_and_unreleased():
    row = audit_module.audit()['external_sydney_candidate']
    assert row['selected_award_variant'] == 'USYDIS_Stipend'
    assert row['verified_policy_cycle'] == '2027'
    assert row['named_award_evidence_consistent'] is True
    assert row['in_verified_catalog'] is False
    assert row['ready_for_release'] is False
    assert row['eligibility_status'] == 'unknown'
    draft = row['initial_applicant_policy_draft']
    assert row['policy_draft_consistent'] is True
    assert draft['publication_allowed'] is False
    assert draft['mandatory_source_observations'][2]['operator'] == 'OR'
    assert draft['mandatory_source_observations'][-1]['reasoning_engine_required'] == 'swi_prolog'
    facts = row['2027_source_observations_only']
    assert facts['stipend_aud_annual_2027'] == 44293
    assert facts['target_award'] == 'USYDIS_Stipend'
    assert len(facts['submission_deadlines_by_research_period']) == 2
    assert 'separately' in facts['funding_tuition']


def test_oxford_classified_notes_do_not_unblock_global_release():
    report = audit_module.audit()
    ox = report['targets']['oxford_clarendon_scholarship']
    assert ox['review_notes_classified_as_separate_stages'] is True
    assert ox['unclassified_review_notes'] == []
    assert ox['unresolved_review_notes'] == 3  # preserved for audit trail
    assert ox['release_gate_still_closed'] is True
    assert 'automated_eligibility_allowed' in ox['missing_review_signoffs']
    assert report['blocker_summary']['initial_eligibility_releases_in_this_batch'] == 0


def test_sydney_drift_fails_closed(monkeypatch):
    original = audit_module.ROOT
    import json
    from pathlib import Path
    data = json.loads((original/'data/review/research_mvp_candidates_1c4d143.json').read_text())
    syd = next(x for x in data['candidates'] if x['id']=='sydney_international_scholarship')
    syd['selected_award_variant'] = 'RTP_Stipend'
    class FakePath:
        def __init__(self, relative): self.relative = str(relative).lstrip('/')
        def __truediv__(self, other): return FakePath(self.relative + '/' + str(other))
        def read_text(self, encoding='utf-8'):
            if self.relative.endswith('research_mvp_candidates_1c4d143.json'):
                return json.dumps(data)
            return (original/self.relative).read_text(encoding=encoding)
    monkeypatch.setattr(audit_module, 'ROOT', FakePath(''))
    with pytest.raises(ValueError, match='identity/cycle'):
        audit_module.audit()
