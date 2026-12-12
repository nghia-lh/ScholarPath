"""Maastricht 2027/28 scholarship-level public policy exhaustiveness audit.

Only scholarship conditions are scoped here. All 36 programmes retain separate
UNKNOWN-safe applicant admission, and application/readiness is not eligibility.
No scholarship eligibility is decided in Python.
"""
import json
from pathlib import Path

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = 'maastricht_nl_high_potential_scholarship'
MAIN = 'src_maastricht_nl_high_potential_scholarship'
ROUTES = 'src_maastricht_hhp_participating_programmes_2027_28'

# Independently transcribed from the UM 2027/28 published 'Who is eligible?'
# and 'Proof of academic excellence' conditions, not generated from the KB.
EXPECTED = {
    'degree_level': MAIN,
    'is_maastricht_2027_non_excluded_nationality': MAIN,
    'has_maastricht_2027_no_excluded_dual_citizenship': MAIN,
    'is_maastricht_2027_participating_full_time_master': MAIN,
    'has_maastricht_2027_no_dutch_degree_enrolment': MAIN,
    'is_maastricht_2027_35_or_younger_on_sept_1': MAIN,
    'maastricht_2027_programme': ROUTES,
    'has_maastricht_2027_met_specific_programme_admission_requirements': MAIN,
    'has_maastricht_2027_ambassador_commitment': MAIN,
}


def evidence():
    read = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    review = read('reports/requirement_reviews.json')[SID]
    award = next(x for x in read('data/verified/scholarships.json') if x['id'] == SID)
    rules = normalize_review(award, review, read('data/verified/sources.json'))
    return review, award, rules


def test_every_mandatory_scholarship_policy_has_source_backed_rule():
    review, award, normalized = evidence()
    assert review['application_cycle'].startswith('2027/2028')
    assert len(review['requirements']) == 10
    assert normalized['status'] == 'ready_for_human_release_review'  # release still closed
    assert len(normalized['proposed_eligibility_rules']) == 10
    singles = {r['field']: r for r in review['requirements'] if 'field' in r}
    assert set(singles) == set(EXPECTED)
    for field, source in EXPECTED.items():
        rule = singles[field]
        assert rule['kind'] == 'mandatory', field
        assert rule['source_ids'] == [source], field
        assert rule['evidence_reviewed'] is True, field
        assert len(rule.get('evidence_excerpt', '').strip()) > 25, field
        assert rule.get('evidence_locator'), field
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['exceptions_reviewed'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True


def test_only_official_gpa_alternatives_are_encoded_as_or():
    review, _, normalized = evidence()
    alternatives = [r for r in review['requirements'] if r.get('operator') == 'any']
    assert len(alternatives) == 1
    branches = alternatives[0]['rules']
    assert len(branches) == 3
    thresholds = {'4.0': 3.0, '10.0': 7.5, '100': 75}
    assert len({b['rules'][0]['expected'] for b in branches}) == 3
    for b in branches:
        assert b['operator'] == 'all' and len(b['rules']) == 2
        scale, grade = b['rules']
        assert scale['field'] == 'gpa_scale' and scale['operator'] == 'equals'
        assert scale['expected'] in thresholds
        assert grade['field'] == 'gpa' and grade['operator'] == 'minimum'
        assert grade['expected'] == thresholds[scale['expected']]
        assert grade['scale'] == scale['expected']
        for rule in (scale, grade):
            assert rule['source_ids'] == [MAIN]
            assert rule['evidence_reviewed'] is True
            assert '7.5' in rule['evidence_excerpt']
    assert len(normalized['proposed_eligibility_rules']) == 10


def test_programme_admission_is_not_auto_inferred_and_application_dates_not_eligibility():
    review, award, normalized = evidence()
    admission = next(r for r in normalized['proposed_eligibility_rules']
                     if r.get('field') == 'has_maastricht_2027_met_specific_programme_admission_requirements')
    assert admission['verified'] is True
    assert get_actual_value({'degree_level': 'master_coursework',
                             'institutional_claims': {'maastricht_2027': {
                                 'maastricht_2027_programme': 'MA European Studies'}}}, admission) is None
    assert get_actual_value({'institutional_claims': {'bristol': {
        'has_maastricht_2027_met_specific_programme_admission_requirements': True}}}, admission) is None
    assert any('UNKNOWN' in msg for msg in review['nonblocking_review_notes'])
    forbidden = ('has_submitted_application', 'uploaded_document', 'visa_', 'application_deadline')
    assert not any(any(word in str(r.get('field','')) for word in forbidden)
                   for r in review['requirements'])
