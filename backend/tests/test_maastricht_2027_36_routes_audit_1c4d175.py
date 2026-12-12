"""2027/28 Maastricht official scholarship route audit (NOT an eligibility release).

Source: Maastricht University, UM NL High Potential 2027-2028 participating
Master's programmes PDF, 31-08-2025 version 1, pages 1-2.
Only SWI-Prolog decides programme membership and applicant admission truth.
"""
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'maastricht_nl_high_potential_scholarship'
FIELD = 'maastricht_2027_programme'
SRC = 'src_maastricht_hhp_participating_programmes_2027_28'
ADMISSION_FIELD = 'has_maastricht_2027_met_specific_programme_admission_requirements'


def evidence():
    load = lambda path: json.loads((ROOT / path).read_text(encoding='utf-8'))
    awards = load('data/verified/scholarships.json')
    sources = load('data/verified/sources.json')
    review = load('reports/requirement_reviews.json')[SID]
    listed = load('data/verified/maastricht_2027_programmes.json')
    award = next(x for x in awards if x['id'] == SID)
    normalized = normalize_review(award, review, sources)
    route = next(x for x in normalized['proposed_eligibility_rules'] if x.get('field') == FIELD)
    admission = next(x for x in normalized['proposed_eligibility_rules'] if x.get('field') == ADMISSION_FIELD)
    return award, review, sources, listed, normalized, route, admission


def test_official_2027_28_exact_36_programme_scope_signoff():
    award, review, sources, listed, normalized, route, admission = evidence()
    names = listed['programmes']
    assert listed['cycle'] == '2027/2028'
    assert listed['official_url'] == 'https://www.maastrichtuniversity.nl/file/um-hhpstudieprogrammas-2027-2028pdf'
    assert len(names) == len(set(names)) == 36
    # Stable independent digest of the 36 names transcribed from both pages
    # of the official programme PDF. Detects incomplete/corrupted lists.
    assert hashlib.sha256('\n'.join(names).encode('utf-8')).hexdigest() == '0c44ea7b9a71ec23fe82451dc4bf576b764839a6312cb62074576bd0ae63663b'
    assert next(s for s in sources if s['id'] == SRC)['url'] == listed['official_url']
    assert route['source_ids'] == [SRC] and route['expected'] == names
    assert admission['source_ids'] == ['src_maastricht_nl_high_potential_scholarship']
    assert route['verified'] is True and admission['verified'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    assert normalized['status'] == 'ready_for_human_release_review'
    assert 'programme-specific' in ' '.join(review['nonblocking_review_notes']).lower()


def test_only_source_scoped_programme_and_admission_facts():
    *_, route, admission = evidence()
    selected = 'LLM European Law School: spec. Law & AI'
    assert get_actual_value({'institutional_claims': {'maastricht_2027': {FIELD: selected}}}, route) == selected
    assert get_actual_value({'institutional_claims': {'bristol': {FIELD: selected}}}, route) is None
    assert get_actual_value({FIELD: selected}, route) is None
    assert get_actual_value({'institutional_claims': {'maastricht_2027': {ADMISSION_FIELD: True}}}, admission) is True
    assert get_actual_value({'institutional_claims': {'bristol': {ADMISSION_FIELD: True}}}, admission) is None
    assert get_actual_value({ADMISSION_FIELD: True}, admission) is None


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_every_official_programme_and_negative_routes_in_real_prolog():
    *_, listed, normalized, route, admission = evidence()
    for name in listed['programmes']:
        result = evaluate_verified_tree([route], {'institutional_claims': {'maastricht_2027': {FIELD: name}}}, get_actual_value, {SRC})
        assert result['reasoning_engine'] == 'swi_prolog'
        assert result['status'] == 'satisfied', name
    # Source-backed excluded programmes (official 2027/28 UM pages).
    for name in ('MSc Systems Biology and Bioinformatics', 'MSc Biobased Materials'):
        result = evaluate_verified_tree([route], {'institutional_claims': {'maastricht_2027': {FIELD: name}}}, get_actual_value, {SRC})
        assert result['status'] == 'violated', name
    result = evaluate_verified_tree([route], {'institutional_claims': {'maastricht_2027': {}}}, get_actual_value, {SRC})
    assert result['status'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('admission_answer,expected', [(True, 'satisfied'), (False, 'violated'), (None, 'unknown')])
def test_programme_list_does_not_imply_programme_admission(admission_answer, expected):
    *_, route, admission = evidence()
    claims = {FIELD: 'MA European Studies'}
    if admission_answer is not None:
        claims[ADMISSION_FIELD] = admission_answer
    result = evaluate_verified_tree([route, admission], {'institutional_claims': {'maastricht_2027': claims}}, get_actual_value, {SRC, 'src_maastricht_nl_high_potential_scholarship'})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
