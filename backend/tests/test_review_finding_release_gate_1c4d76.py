"""One mandatory research observation cannot silently bypass the shared review gate.

Synthetic rule checks and whole-catalog review status checks, not eligibility decisions.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_all, normalize_review
from scripts.stage_reviewed_requirement_trees_1c4d22 import build

ROOT = Path(__file__).resolve().parents[2]
SOURCE = [{"id": "src", "url": "https://example.invalid/test"}]
AWARD = {"id": "example_only", "source_ids": ["src"]}
RULE = {
    "id": "r1", "kind": "mandatory", "family": "academic_grade",
    "field": "gpa", "operator": "minimum", "expected": 3.0,
    "scale": "4.0", "source_ids": ["src"],
    "evidence_reviewed": True, "evidence_locator": "Synthetic paragraph",
    "evidence_excerpt": "Synthetic GPA condition.",
}
REVIEW = {
    "application_cycle": "synthetic 2025", "requirements": [RULE],
    "research_findings": [], "mandatory_requirements_exhaustive": True,
    "exceptions_reviewed": True, "programme_routes_reviewed": True,
    "cycle_evidence_reviewed": True, "reviewer_signoff": "Synthetic fixture",
    "unresolved_mandatory_requirements": [],
}


def test_no_findings_preserves_existing_release_review_contract():
    result = normalize_review(AWARD, REVIEW, SOURCE)
    assert result["status"] == "ready_for_human_release_review"
    assert result["eligibility_automation_activated"] is False
    assert result["unreconciled_finding_count"] == 0


def test_unmapped_mandatory_finding_blocks_signoff_only_release():
    review = copy.deepcopy(REVIEW)
    review["research_findings"] = [{
        "kind": "mandatory", "statement": "A different required condition",
        "source_ids": ["src"], "mapping_status": "unmapped",
    }]
    normalized = normalize_review(AWARD, review, SOURCE)
    staged = build([AWARD], SOURCE, {AWARD["id"]: review})["rows"][0]
    assert normalized["status"] == "incomplete_review"
    assert normalized["unreconciled_finding_count"] == 1
    assert staged["finding_links"] == normalized["finding_links"]
    assert "research_findings_not_fully_reconciled" in staged["blocking_issues"]
    assert normalized["eligibility_automation_activated"] is False


def test_mapping_label_without_exact_id_is_not_evidence():
    review = copy.deepcopy(REVIEW)
    review["research_findings"] = [{"kind": "mandatory", "mapping_status": "fully_mapped", "source_ids": ["src"]}]
    normalized = normalize_review(AWARD, review, SOURCE)
    assert normalized["status"] == "incomplete_review"
    assert "mapped_finding_missing_explicit_existing_requirement_id" in normalized["finding_links"][0]["problems"]


def test_source_mismatch_keeps_review_incomplete():
    review = copy.deepcopy(REVIEW)
    review["research_findings"] = [{
        "kind": "mandatory", "mapping_status": "fully_mapped",
        "requirement_id": "r1", "source_ids": ["other_source"],
    }]
    normalized = normalize_review(AWARD, review, SOURCE)
    assert normalized["status"] == "incomplete_review"
    assert "finding_claim_source_mismatch" in normalized["finding_links"][0]["problems"]


def test_exact_requirement_and_source_link_only_permits_human_release_review():
    review = copy.deepcopy(REVIEW)
    review["research_findings"] = [{
        "kind": "mandatory", "mapping_status": "fully_mapped",
        "requirement_id": "r1", "source_ids": ["src"],
    }]
    normalized = normalize_review(AWARD, review, SOURCE)
    assert normalized["status"] == "ready_for_human_release_review"
    assert normalized["unreconciled_finding_count"] == 0
    assert normalized["eligibility_automation_activated"] is False
    assert normalized["catalog_mutated"] is False


def test_every_catalog_scholarship_uses_same_reconciliation_and_stays_unreleased():
    awards = json.loads((ROOT / "data/verified/scholarships.json").read_text())
    sources = json.loads((ROOT / "data/verified/sources.json").read_text())
    reviews = json.loads((ROOT / "reports/requirement_reviews.json").read_text())
    before = json.dumps((awards, sources, reviews), sort_keys=True)
    normalized = normalize_all(awards, sources, reviews)
    staged = build(awards, sources, reviews)
    assert len(awards) == 54
    assert normalized["catalog_count"] == len(awards)
    staged_by_id = {r["scholarship_id"]: r for r in staged["rows"]}
    for row in normalized["scholarships"]:
        sid = row["scholarship_id"]
        if sid in reviews:
            assert row["finding_links"] == staged_by_id[sid]["finding_links"], sid
            if row["eligibility_blocking_finding_count"]:
                assert row["status"] != "ready_for_human_release_review", sid
        assert row.get("eligibility_automation_activated") is not True
        assert row.get("catalog_mutated") is not True
    assert json.dumps((awards, sources, reviews), sort_keys=True) == before


def test_malformed_or_empty_source_lists_never_reconcile_as_complete():
    from backend.app.requirement_normalizer import reconcile_research_findings

    claim = {'id': 'r1', 'source_ids': ['src']}
    for invalid in ([], ['src', 'src'], [''], [['src']], None):
        result = reconcile_research_findings({
            'research_findings': [{
                'kind': 'mandatory', 'mapping_status': 'fully_mapped',
                'requirement_id': 'r1', 'source_ids': invalid,
            }],
        }, [claim])
        assert result[0]['pending_human_review'] is True
        assert 'finding_claim_source_mismatch' in result[0]['problems']

    # Even identical empty source lists provide no traceable evidence.
    result = reconcile_research_findings({
        'research_findings': [{'kind': 'mandatory', 'mapping_status': 'fully_mapped',
                               'requirement_id': 'r1', 'source_ids': []}],
    }, [{'id': 'r1', 'source_ids': []}])
    assert result[0]['pending_human_review'] is True


def test_catalog_inventory_and_review_gate_have_identical_statuses_for_all_54():
    from scripts.audit_eligibility_readiness import inventory

    awards = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    canonical = {r['scholarship_id']: r['status'] for r in
                 normalize_all(awards, sources, reviews)['scholarships']}
    rows = inventory()['rows']
    assert len(rows) == len(canonical) == 54
    for row in rows:
        status = canonical[row['id']]
        assert row['canonical_normalizer_status'] == status, row['id']
        assert row['candidate_for_human_release_review'] is (
            status == 'ready_for_human_release_review'), row['id']
        assert row['catalog_automation_flag'] is (row['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_selection_funding_and_post_award_findings_are_not_entry_eligibility_rules():
    """A funding/renewal note must be preserved without becoming an entry gate."""
    review = copy.deepcopy(REVIEW)
    review['research_findings'] = [
        {'kind': 'funding', 'statement': 'Award amount pending official review',
         'mapping_status': 'unmapped'},
        {'kind': 'competitive', 'statement': 'Ranked by interview panel',
         'mapping_status': 'unmapped'},
        {'kind': 'post_award', 'statement': 'Renewal needs progress',
         'mapping_status': 'unmapped'},
    ]
    normalized = normalize_review(AWARD, review, SOURCE)
    staged = build([AWARD], SOURCE, {AWARD['id']: review})['rows'][0]
    assert normalized['status'] == 'ready_for_human_release_review'
    assert normalized['unreconciled_finding_count'] == 3
    assert normalized['eligibility_blocking_finding_count'] == 0
    assert all(x['pending_human_review'] for x in normalized['finding_links'])
    assert all(not x['eligibility_blocking'] for x in normalized['finding_links'])
    assert 'research_findings_not_fully_reconciled' not in staged['blocking_issues']
    assert staged['can_release'] is False  # Human review, never automatic release.


def test_mandatory_exceptions_and_unknown_finding_types_fail_closed():
    for kind in ('mandatory', 'mandatory_exception', 'exception',
                 'mandatory_conditional', 'condition', 'gpa_equivalence',
                 'new_undocumented_kind', None):
        review = copy.deepcopy(REVIEW)
        review['research_findings'] = [{
            'kind': kind, 'statement': 'Potential hard condition',
            'mapping_status': 'unmapped',
        }]
        normalized = normalize_review(AWARD, review, SOURCE)
        assert normalized['status'] == 'incomplete_review', kind
        assert normalized['eligibility_blocking_finding_count'] == 1, kind
        assert normalized['eligibility_automation_activated'] is False


def test_all_54_catalog_finding_kinds_are_accounted_for_in_correct_stage():
    awards = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    normalized = normalize_all(awards, sources, reviews)
    assert normalized['catalog_count'] == len(awards) == 54
    for row in normalized['scholarships']:
        sid = row['scholarship_id']
        assert len(row['finding_links']) == len(reviews[sid]['research_findings']), sid
        assert row['eligibility_blocking_finding_count'] == sum(
            x['eligibility_blocking'] for x in row['finding_links']), sid
        assert row['unreconciled_finding_count'] == sum(
            x['pending_human_review'] for x in row['finding_links']), sid
        assert row['eligibility_blocking_finding_count'] <= row['unreconciled_finding_count'], sid
        assert row['eligibility_automation_activated'] is False


def test_malformed_finding_kind_or_status_fails_closed_without_crashing_audit():
    from backend.app.requirement_normalizer import reconcile_research_findings

    for field, malformed in (('kind', ['mandatory']), ('mapping_status', ['fully_mapped']),
                             ('mapping_status', {'state': 'fully_mapped'})):
        finding = {'kind': 'mandatory', 'mapping_status': 'fully_mapped',
                   'requirement_id': 'r1', 'source_ids': ['src']}
        finding[field] = malformed
        links = reconcile_research_findings({'research_findings': [finding]},
                                             [{'id': 'r1', 'source_ids': ['src']}])
        assert len(links) == 1
        assert links[0]['eligibility_blocking'] is True
        assert links[0]['pending_human_review'] is True
