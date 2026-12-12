"""Official provider evidence is cycle- and route-specific; never auto-release rules.

Covers all catalog IDs/families as well as JASSO, Clarendon and Bristol case studies.
This is an evidence integration test, not proof that the other 51 reviews are complete.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from backend.app.scholarship_criteria_service import FAMILIES, build_criteria_matrix, CriterionCoverageError
from backend.app.scholarship_followup_service import plan_all_scholarship_followups

ROOT = Path(__file__).resolve().parents[2]

def load():
    def read(path):
        return json.loads((ROOT/path).read_text(encoding='utf-8'))
    return (read('data/verified/scholarships.json'), read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'),
            tuple(read(f'data/review/official_requirement_evidence_1c4d{i}.json') for i in (26,27)))

def matrix():
    return build_criteria_matrix(*load())

def rows():
    return {r['scholarship_id']: r for r in matrix()['scholarships']}

def obs(sid, family):
    return rows()[sid]['criteria'][family]['observations']

def test_every_scholarship_and_family_including_historical_is_visited():
    a, s, r, b = load()
    m = build_criteria_matrix(a,s,r,b)
    assert len(a)==len(r)==m['catalog_count']==54
    assert len({x['id'] for x in a})==54
    assert [x['scholarship_id'] for x in m['scholarships']]==[x['id'] for x in a]
    assert all(set(x['criteria'])==set(FAMILIES) and x['eligibility_automation_activated'] is False for x in m['scholarships'])
    assert all(not x['verification'].get('eligibility_automation_ready') for x in a if x['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_jasso_general_gpa_is_not_an_invented_numerical_cutoff():
    g=obs('jasso_honors','academic_grade')
    assert any(o['key']=='jasso_general_grade_annual_guideline' and o['classification']=='requirement_observation' for o in g)
    award=next(a for a in load()[0] if a['id']=='jasso_honors')
    assert not award.get('eligibility_rules')
    assert not any(x.get('field') in ('gpa','subject_gpa') for x in load()[2]['jasso_honors']['requirements'])


def test_jasso_reservation_route_is_not_general_jasso_eligibility():
    route=next(x for x in obs('jasso_honors','eligible_programme_or_route') if x['key']=='jasso_eju_reservation_route_202606')
    assert route['application_cycle']=='EJU June 2026 reservation'
    assert 'src_jasso_eju_reservation_202606' in route['source_ids']
    assert 'EJU June 2026 reservation' not in [o['application_cycle'] for o in obs('jasso_honors','degree_and_study_mode')]
    assert load()[2]['jasso_honors']['mandatory_requirements_exhaustive'] is False


def test_clarendon_competitive_gpa_not_promoted_to_hard_floor():
    o=next(x for x in obs('oxford_clarendon_scholarship','academic_grade') if x['key']=='clarendon_gpa_3_7_guideline_not_cutoff')
    assert o['classification']=='competitive'
    assert rows()['oxford_clarendon_scholarship']['criteria']['academic_grade']['structured_claim_ids']==[]
    assert 'clarendon_nationality_unrestricted' in [x['key'] for x in obs('oxford_clarendon_scholarship','nationality_or_residency')]


def test_bristol_renewal_mark_not_misclassified_as_initial_requirement():
    g=next(x for x in obs('bristol_think_big_scholarship','academic_grade') if x['key']=='bristol_2027_undergrad_renewal_mark')
    assert g['application_cycle']=='2027/28'
    assert g['classification']=='informational_not_an_exemption'
    assert rows()['bristol_think_big_scholarship']['criteria']['academic_grade']['structured_claim_ids']==[]
    assert rows()['bristol_think_big_scholarship']['criteria']['academic_grade']['status']=='observed_needs_rule_review'


def test_unreleased_catalog_still_asks_no_unverified_course_gpa():
    import shutil, pytest
    if shutil.which("swipl") is None:
        pytest.skip("SWI-Prolog needed when a catalog scholarship is released")
    outcome=plan_all_scholarship_followups({'gpa':3.8,'nationality':'VN'})
    assert outcome['catalog_count']==54
    awards = load()[0]
    released = {award['id'] for award in awards
                if award.get('verification', {}).get('eligibility_automation_ready') is True}
    assert released == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    assert {r['target_id'] for r in outcome['scholarships']} == {award['id'] for award in awards}
    for row in outcome['scholarships']:
        if row['target_id'] in released:
            assert row['stage'] != 'evidence_incomplete'
        else:
            assert not row['questions'] and row['stage'] == 'evidence_incomplete'


def test_source_ownership_and_cycle_metadata_are_preserved():
    a,s,r,b=load(); result=build_criteria_matrix(a,s,r,b)
    owned={x['id']:set(x['source_ids']) for x in a}
    for row in result['scholarships']:
        for cell in row['criteria'].values():
            for observation in cell['observations']:
                assert observation['application_cycle'] is None or isinstance(observation['application_cycle'],str)
                assert set(observation['source_ids']) <= owned[row['scholarship_id']]
    assert len({x['id'] for x in s})==len(s)


def test_scope_collision_detection_is_within_cycle_not_across_cycles():
    a,s,r,b=load()
    f=next(x for x in r['oxford_clarendon_scholarship']['research_findings'] if x.get('key')=='clarendon_gpa_3_7_guideline_not_cutoff')
    duplicate=copy.deepcopy(f)
    duplicate['application_cycle']='different archived cycle'
    r['oxford_clarendon_scholarship']['research_findings'].append(duplicate)
    build_criteria_matrix(a,s,r,b)  # Same observation in a DISTINCT verified scope is not deduped.
    r['oxford_clarendon_scholarship']['research_findings'][-1]['application_cycle']=f['application_cycle']
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a,s,r,b)


def test_no_implicit_release_or_prolog_rules_created_by_observations():
    a,s,r,b=load()
    for sid in ('jasso_honors','oxford_clarendon_scholarship','bristol_think_big_scholarship'):
        award=next(x for x in a if x['id']==sid)
        if sid == 'bristol_think_big_scholarship':
            assert r[sid]['mandatory_requirements_exhaustive'] is True
            assert r[sid]['automated_eligibility_allowed'] is True
            assert award['eligibility_rules']
            assert award['verification']['eligibility_automation_ready'] is True
        else:
            assert not r[sid]['automated_eligibility_allowed']
            assert r[sid]['mandatory_requirements_exhaustive'] is (sid == 'oxford_clarendon_scholarship')
            assert not award.get('eligibility_rules')
            assert not award['verification']['eligibility_automation_ready']
    assert build_criteria_matrix(a,s,r,b)['eligibility_decisions_made']==0
