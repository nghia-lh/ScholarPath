"""Verify cycle-scoped academic branches without claiming complete awards.

Run against all 54 catalog IDs; these staged fragments never release awards.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from backend.app.scholarship_criteria_service import build_criteria_matrix, FAMILIES
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SCOPE = {
    'monash_graduate_scholarship': ('monash_mgs_2026_research_degree', {'research_master', 'phd'}),
    'monash_international_tuition_scholarship': ('monash_mits_2026_research_degree', {'research_master', 'phd'}),
    'anu_university_research_scholarship': ('anu_urs_2026_hdr_degree', {'research_master', 'phd'}),
    'uq_graduate_research_school_scholarship': ('uq_uqgrss_2026_hdr_degree', {'research_master', 'phd', 'professional_doctorate'}),
    'erasmus_mundus_joint_masters': ('erasmus_emjm_2025_master_target', {'master'}),
    'anu_phd_scholarship': ('anu_phd_2026_degree_scope', {'phd', 'professional_doctorate'}),
}


def load():
    return tuple(json.loads((ROOT / p).read_text(encoding='utf-8')) for p in (
        'data/verified/scholarships.json', 'data/verified/sources.json', 'reports/requirement_reviews.json'))


def test_full_54_catalog_and_no_hidden_promotion():
    awards, sources, reviews = load()
    matrix = build_criteria_matrix(awards, sources, reviews)
    assert len(awards) == len(reviews) == matrix['catalog_count'] == 54
    assert {a['id'] for a in awards} == {x['scholarship_id'] for x in matrix['scholarships']}
    assert all(set(x['criteria']) == set(FAMILIES) for x in matrix['scholarships'])
    assert all(not x['eligibility_automation_activated'] for x in matrix['scholarships'])
    assert all(a['verification']['eligibility_automation_ready'] is False and not a.get('eligibility_rules') for a in awards if a['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_six_new_scoped_fragments_are_reviewable_but_incomplete():
    awards, sources, reviews = load()
    awards = {a['id']: a for a in awards}
    for sid, (rid, allowed) in SCOPE.items():
        review = reviews[sid]
        assert review['application_cycle'] and review['unresolved_mandatory_requirements']
        assert review['mandatory_requirements_exhaustive'] is False
        assert review['automated_eligibility_allowed'] is False
        rule = next(x for x in review['requirements'] if x.get('id') == rid)
        assert rule['operator'] == 'one_of' and set(rule['expected']) == allowed
        assert rule['evidence_reviewed'] and rule['evidence_excerpt']
        assert set(rule['source_ids']) <= set(awards[sid]['source_ids'])
        proposal = normalize_review(awards[sid], review, sources)
        assert proposal['status'] == 'incomplete_review'
        assert proposal['eligibility_automation_activated'] is False
        assert proposal['evidence_gate_status'] == 'ready'


def test_distinct_admission_conditions_not_erased_by_stage_degree_only():
    _, _, reviews = load()
    anu = reviews['anu_university_research_scholarship']['research_findings']
    assert any('H1' in f['statement'] and f.get('kind') == 'mandatory' for f in anu)
    assert any('full-time salary' in f['statement'] for f in anu)
    uq = reviews['uq_graduate_research_school_scholarship']['research_findings']
    assert any('nomination' in f['statement'] for f in uq)
    erasmus = reviews['erasmus_mundus_joint_masters']['research_findings']
    assert any('before master begins' in f['statement'] for f in erasmus)
    mits = reviews['monash_international_tuition_scholarship']['research_findings']
    assert any('not itself promise a stipend' in f['statement'] for f in mits)
    phd = reviews['anu_phd_scholarship']['research_findings']
    assert any('full-time' in f['statement'] and f.get('kind') == 'mandatory' for f in phd)


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,degree,expected', [
    ('monash_graduate_scholarship', 'research_master', 'unknown'),
    ('monash_international_tuition_scholarship', 'master', 'violated'),
    ('anu_university_research_scholarship', 'phd', 'satisfied'),
    ('uq_graduate_research_school_scholarship', 'professional_doctorate', 'satisfied'),
    ('erasmus_mundus_joint_masters', 'master', 'satisfied'),
    ('anu_phd_scholarship', 'research_master', 'violated'),
    ('anu_phd_scholarship', None, 'unknown'),
])
def test_only_scoped_degree_leaf_is_executed_by_prolog(sid, degree, expected):
    awards, sources, reviews = load()
    profile = {} if degree is None else {'degree_level': degree}
    result = preview_staged_requirements(awards, sources, reviews, sid, profile)
    assert result['status'] == 'partial_prolog_preview'
    assert result['staged_requirements_result']['status'] == expected
    assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False
