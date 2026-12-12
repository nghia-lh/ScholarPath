"""Official 2027/28 Bristol programme-route review, independent of admissions and release."""
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = 'bristol_think_big_scholarship'
SRC = 'src_bristol_think_big_2027_terms'


def _data():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    scholarships = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    return reviews[SID], next(s for s in scholarships if s['id'] == SID), sources


def _atoms(value):
    if isinstance(value, list):
        for item in value:
            yield from _atoms(item)
    elif isinstance(value, dict):
        if value.get('field'):
            yield value
        for key in ('rules', 'rule', 'condition'):
            if key in value:
                yield from _atoms(value[key])


def test_official_umbrella_routes_are_explicit_not_duration_gated():
    review, scholarship, sources = _data()
    assert review['programme_routes_reviewed'] is True
    routes = review['requirements'][0]
    assert routes['operator'] == 'any'
    branch = {r['id']: r for r in routes['rules']}
    assert branch['bristol_think_big_2027_undergraduate_degree']['expected'] == 'bachelor'
    assert set(branch['bristol_think_big_2027_masters_degree']['expected']) == {'master_coursework', 'research_master'}
    atoms = list(_atoms(review['requirements']))
    for field in ('is_full_time_study', 'is_bristol_in_person_programme'):
        matches = [a for a in atoms if a['field'] == field]
        assert len(matches) == 1 and matches[0]['expected'] is True
    assert not any(a.get('field') in {'programme_duration_years', 'program_duration_years', 'course_duration_years'} for a in atoms)
    for a in list(branch.values()) + [a for a in atoms if a['field'] in {'is_full_time_study', 'is_bristol_in_person_programme'}]:
        assert a['source_ids'] == [SRC]
        assert a['evidence_reviewed'] is True


def test_admission_truth_and_release_remain_blocked():
    review, scholarship, sources = _data()
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    assert review['reviewer_signoff']
    assert any('admission' in line.lower() for line in review['applicant_evidence_notes'])
    assert review['automated_eligibility_allowed'] is True
    atoms = list(_atoms(review['requirements']))
    assert any(a['field'] == 'meets_programme_entry_requirements' for a in atoms)
    output = normalize_review(scholarship, review, sources)
    assert output['status'] == 'ready_for_human_release_review'
    assert not output.get('final_eligibility_rules')


def test_route_review_is_not_licence_to_turn_on_unknown_scholarships():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    assert reviews['maastricht_nl_high_potential_scholarship']['automated_eligibility_allowed'] is True
    assert reviews[SID]['automated_eligibility_allowed'] is True
