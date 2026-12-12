"""Review work queue must not confuse policy completeness with applicant input.

This is metadata-only. It does not evaluate student eligibility or sign off
any scholarship for automated eligibility.
"""
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_catalog import get_verified_scholarships
from scripts.report_mvp_readiness import ROOT, summarize


def _reviews():
    return json.loads((ROOT / 'reports' / 'requirement_reviews.json').read_text())


def test_54_scholarships_retain_review_safety_with_grouped_notes():
    reviews = _reviews()
    catalog = get_verified_scholarships()
    assert len(reviews) == len(catalog) == 54
    for scholarship in catalog:
        review = reviews[scholarship['id']]
        assert review['automated_eligibility_allowed'] is (scholarship['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        for key in ('unresolved_mandatory_requirements',
                    'applicant_evidence_notes', 'decision_support_notes',
                    'cycle_evidence_notes'):
            notes = review.get(key, [])
            assert isinstance(notes, list)
            assert len(notes) == len(set(notes))
            assert all(isinstance(note, str) and note.strip() for note in notes)


def test_monash_and_griffith_notes_are_split_without_discarding_claims():
    reviews = _reviews()
    for sid, lengths in (
        ('monash_international_merit_undergraduate', (0, 2, 5, 0)),
        ('griffith_vice_chancellor_international', (0, 6, 2, 1)),
    ):
        review = reviews[sid]
        fields = ('unresolved_mandatory_requirements',
                  'applicant_evidence_notes', 'decision_support_notes',
                  'cycle_evidence_notes')
        assert tuple(len(review.get(field, [])) for field in fields) == lengths
        assert len({s for field in fields for s in review.get(field, [])}) == sum(lengths)
        assert review['mandatory_requirements_exhaustive'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert review['exceptions_reviewed'] is True
        assert review['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_grouped_notes_do_not_release_scholarship_or_change_staged_rules():
    reviews = _reviews()
    from backend.app.verified_catalog import get_verified_sources
    scholarships = {s['id']: s for s in get_verified_scholarships()}
    sources = get_verified_sources()
    for sid in ('monash_international_merit_undergraduate',
                'griffith_vice_chancellor_international'):
        norm = normalize_review(scholarships[sid], reviews[sid], sources)
        assert norm['status'] == ('ready_for_human_release_review' if sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'} else 'incomplete_review')
        assert norm['eligibility_automation_activated'] is False
        assert bool(norm['missing_attestations']) is (sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    report = summarize()
    rows = {r['id']: r for r in report['groups']['primary']['per_scholarship']}
    assert rows['monash_international_merit_undergraduate']['unresolved_review_items'] == 0
    assert rows['griffith_vice_chancellor_international']['unresolved_review_items'] == 0
    assert rows['monash_international_merit_undergraduate']['decision_support_notes'] == 5
    assert report['groups']['primary']['fully_verified'] == 10
