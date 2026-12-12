"""First deep cycle-scoped crosscheck, never a full-eligibility release.

Every catalog entry must remain auditable while verified claims are staged only.
No inference or rule creation from unstructured research prose is permitted.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_criteria_service import build_criteria_matrix, FAMILIES
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
BATCH = (
    'mext_undergraduate', 'mext_research_students', 'jasso_honors',
    'gks_undergraduate', 'gks_graduate', 'daad_master_studies',
    'daad_stem', 'daad_epos', 'nus_research_scholarship',
    'nus_asean_research_scholarship',
)
NEW_ATOMS = {
    'mext_undergraduate': 'mext_2027_embassy_undergraduate_level',
    'daad_master_studies': 'daad_master_degree_target',
    'daad_stem': 'daad_stem_master_level',
    'nus_research_scholarship': 'nus_research_degree_scope',
    'nus_asean_research_scholarship': 'nus_asean_research_phd_scope',
}

def load():
    def get(path):
        return json.loads((ROOT/path).read_text(encoding='utf-8'))
    return get('data/verified/scholarships.json'), get('data/verified/sources.json'), get('reports/requirement_reviews.json')


def test_all_54_are_audited_by_all_families_and_all_ten_in_batch_are_present():
    awards, sources, reviews = load()
    matrix = build_criteria_matrix(awards, sources, reviews)
    assert len(awards) == len(reviews) == matrix['catalog_count'] == 54
    assert len(matrix['scholarships']) == 54
    assert set(BATCH).issubset({row['scholarship_id'] for row in matrix['scholarships']})
    assert all(set(row['criteria']) == set(FAMILIES) for row in matrix['scholarships'])
    assert all(not row['criterion_review_complete'] for row in matrix['scholarships'] if row['scholarship_id'] != 'monash_international_merit_undergraduate')
    assert all(not row['eligibility_automation_activated'] for row in matrix['scholarships'])
    for award in awards:
        assert award['verification']['eligibility_automation_ready'] is (award['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert bool(award.get('eligibility_rules')) is (award['id'] in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_all_ten_have_cycle_source_observations_not_exhaustive_release():
    awards, sources, reviews = load()
    by_award = {a['id']: a for a in awards}
    registered = {s['id'] for s in sources}
    for sid in BATCH:
        r = reviews[sid]
        assert r['research_findings'], sid
        assert r['mandatory_requirements_exhaustive'] is False
        assert r['automated_eligibility_allowed'] is False
        assert r['unresolved_mandatory_requirements'], sid
        for fact in r['research_findings']:
            assert fact['source_ids'] and set(fact['source_ids']) <= (registered & set(by_award[sid]['source_ids']))


def test_staged_rules_are_real_scoped_atoms_and_stay_incomplete():
    awards, sources, reviews = load()
    by_award = {a['id']: a for a in awards}
    for sid, rule_id in NEW_ATOMS.items():
        assert any(x['id'] == rule_id for x in reviews[sid]['requirements'])
        normalized = normalize_review(by_award[sid], reviews[sid], sources)
        assert normalized['status'] == 'incomplete_review'
        assert normalized['evidence_gate_status'] == 'ready'
        assert normalized['eligibility_automation_activated'] is False
        assert any(x['id'] == rule_id and x['evidence_excerpt_present'] for x in normalized['source_trace'])


def test_dont_confuse_jasso_230_with_generic_four_point_gpa():
    a,s,r=load()
    # 2026 general JASSO scheme has staged non-grade policy atoms, but
    # no invented JASSO annual GPA/grade numeric conversion.
    assert r['jasso_honors']['requirements']
    assert all(rule.get('field') not in {'gpa','jasso_gpa','jasso_grade'}
               for rule in r['jasso_honors']['requirements'])
    findings = r['jasso_honors']['research_findings']
    assert any(x.get('key')=='jasso_gpa_230_special' and 'JASSO' in x['statement'] for x in findings)
    assert any(x.get('key')=='jasso_language_alternative' and 'CEFR' in x['statement'] for x in findings)


def test_gks_route_and_cycle_are_never_interchanged():
    _, _, reviews = load()
    u = reviews['gks_undergraduate']['research_findings']
    g = reviews['gks_graduate']['research_findings']
    assert any(x.get('key')=='gks_2027_route' and x['application_cycle']=='2027 GKS-U' for x in u)
    assert any(x.get('key')=='gks_2026_route' and x['application_cycle']=='2026 GKS-G' for x in g)
    assert reviews['gks_undergraduate']['requirements']
    assert all(leaf['source_ids']==['src_gks_u_2027_official'] for group in reviews['gks_undergraduate']['requirements'] for leaf in (group['rules'] if group.get('operator')=='any' else [group]))
    # 2026 GKS-G now has its own official six-way academic alternatives,
    # while 2027 GKS-U remains separate and cannot inherit this rule.
    branches = reviews['gks_graduate']['requirements']
    assert len(branches) == 1 and branches[0]['operator'] == 'any'
    assert len(branches[0]['rules']) == 6
    assert all(x['id'].startswith('gks_g_2026_') for x in branches[0]['rules'])


@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog is required")
def test_early_academic_scope_does_not_silently_decide_documents_or_experience():
    awards, sources, reviews = load()
    for sid in ('daad_stem','daad_master_studies','mext_undergraduate','nus_research_scholarship'):
        before = copy.deepcopy((awards, sources, reviews))
        result = preview_staged_requirements(awards, sources, reviews, sid, {'degree_level':'master'})
        assert result['overall_scholarship_eligibility']=='unknown'
        assert result['eligibility_automation_activated'] is False
        assert (awards, sources, reviews) == before


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog is required')
@pytest.mark.parametrize('sid,degree,expected', [
    ('mext_undergraduate','bachelor','satisfied'),
    ('mext_undergraduate','master','violated'),
    ('daad_stem','master','satisfied'),
    ('daad_stem','phd','violated'),
    ('nus_research_scholarship','research_master','unknown'),
    ('nus_research_scholarship','phd','unknown'),
    ('nus_research_scholarship','bachelor','violated'),
    ('nus_asean_research_scholarship','phd','unknown'),
    ('nus_asean_research_scholarship','master','violated'),
    ('nus_asean_research_scholarship',None,'unknown'),
])
def test_real_prolog_only_for_staged_academic_scope(sid, degree, expected):
    a,s,r=load()
    profile={'degree_level':degree} if degree is not None else {}
    # Batch 226 also checks ASEAN membership, official upper-honours equivalence,
    # and NUS research route: degree plus nationality alone remains UNKNOWN.
    if sid == 'nus_asean_research_scholarship' and degree == 'phd':
        profile['nationality'] = 'Vietnam'
    result=preview_staged_requirements(a,s,r,sid,profile)
    assert result['status']=='partial_prolog_preview'
    assert result['staged_requirements_result']['status']==expected
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'
