"""2027/28 Oxford Clarendon cycle audit, NOT eligibility or award release.

The official 2027/28 Christ Church page confirms Clarendon consideration;
programme deadlines/admission and final award selection remain separate.
"""
import json
from pathlib import Path
from copy import deepcopy

import pytest

from backend.app.requirement_normalizer import normalize_review
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'
AUDIT = 'oxford_clarendon_2027_28_cycle_evidence_1c4d193'
SOURCE = 'src_oxford_christ_church_clarendon_2027_28'


def load():
    def read(file):
        return json.loads((ROOT / file).read_text(encoding='utf-8'))
    awards = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    return awards, sources, reviews, next(x for x in awards if x['id'] == SID), reviews[SID]


def test_2027_cycle_source_is_official_and_catalog_linked():
    awards, sources, reviews, award, review = load()
    entries = [s for s in sources if s['id'] == SOURCE]
    assert len(entries) == 1
    official = entries[0]
    assert official['url'] == 'https://www.chch.ox.ac.uk/college/graduate/fees-scholarships-and-funding'
    assert official['status'] == 'official_source_reviewed'
    assert SOURCE in award['source_ids']
    assert len(awards) == 54 and len(sources) >= 82 and len({s["id"] for s in sources}) == len(sources)
    audit = review['policy_family_reviews'][AUDIT]
    assert audit['reviewed'] is True and audit['entry_cycle'] == '2027/28'
    assert audit['release_claim'] is False
    assert audit['college_partnership_eligibility_not_scheme_wide'] is True
    bound = {s['source_id'] for s in audit['official_sources']}
    assert bound <= set(award['source_ids'])
    assert bound == {
        SOURCE, 'src_oxford_clarendon_scholarship',
        'src_oxford_standard_scholarship_terms_2027_28',
        'src_oxford_dphil_computer_science_2027_28',
        'src_oxford_msc_advanced_computer_science_2027_28',
    }
    assert all(s['evidence_locator'] for s in audit['official_sources'])


def test_one_cycle_gate_reviewed_but_automatic_eligibility_stays_closed():
    awards, sources, _, award, review = load()
    assert review['cycle_evidence_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['exceptions_reviewed'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is False
    assert award['eligibility_rules'] == []
    assert award['verification']['eligibility_automation_ready'] is False
    audit = normalize_review(award, review, sources)
    assert audit['status'] == 'incomplete_review'
    assert audit['missing_attestations'] == []
    assert audit['eligibility_blocking_finding_count'] == 0
    assert audit['eligibility_automation_activated'] is False
    assert len(review['unresolved_mandatory_requirements']) == 3
    assert audit['source_content_reverified_in_this_run'] is False


def test_2027_selection_and_course_routes_are_separate():
    _, sources, _, award, review = load()
    audit = review['policy_family_reviews'][AUDIT]
    assert {'course_offer', 'waitlist_review', 'academic_ranking_and_award',
            'funding_package'} <= set(audit['separate_later_stages'])
    assert audit['unverified_course_routes_remain_unknown'] is True
    assert audit['no_document_upload_required'] is True
    assert 'course_specific_deadline' not in audit['verified_conditions']
    assert len(review['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']['routes']) == 4
    source_ids = {s['id'] for s in sources}
    assert set(award['source_ids']) <= source_ids
    assert 'GPA' not in str(review['requirements'])
    assert 'paper_count' not in str(review['requirements'])


def test_full_catalog_unaffected_and_release_count_still_ten():
    summary = summarize()
    row = next(r for r in summary['groups']['primary']['per_scholarship'] if r['id'] == SID)
    assert row['remaining_release_gates'] == ['automated_eligibility_allowed']
    assert row['findings'] == 0
    assert summary['groups']['primary']['fully_verified'] == 10
    assert summary['full_catalog_count'] == 54
    assert summary['prolog_authority_unchanged'] is True


@pytest.mark.parametrize('mutation', [
    lambda r: r.update(programme_routes_reviewed=True),
    lambda r: r.update(automated_eligibility_allowed=True),
    lambda r: r.update(cycle_evidence_reviewed=False),
    lambda r: r.update(unresolved_mandatory_requirements=[]),
])
def test_untrusted_review_mutations_never_release_without_all_gates(mutation):
    _, sources, _, award, review = load()
    modified = deepcopy(review)
    mutation(modified)
    state = normalize_review(award, modified, sources)
    # Clearing the review notes can make a proposal ready for HUMAN review;
    # it does not activate the Oxford scholarship in the verified catalog.
    expected = ('ready_for_human_release_review'
                if modified['unresolved_mandatory_requirements'] == []
                else 'incomplete_review')
    assert state['status'] == expected
    assert state['eligibility_automation_activated'] is False
