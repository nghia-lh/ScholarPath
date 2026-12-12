"""32: official Deakin undergraduate percentage, safely staged only.

Coverage includes ALL 54 catalog records; only one cycle-scoped source-backed
atomic branch is promoted from prose to a staged claim (never eligibility).
"""
from __future__ import annotations
import copy
import json
import shutil
from pathlib import Path

import pytest
from backend.app.scholarship_criteria_service import build_criteria_matrix, CriterionCoverageError
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'deakin_international_20_merit'

def data():
    read=lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
    return (read('data/verified/scholarships.json'),read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'),
            tuple(read(f'data/review/official_requirement_evidence_1c4d{i}.json') for i in (26,27)))

def _deakin_grade_leaves(tree):
    def descend(node):
        if isinstance(node, list):
            for r in node: yield from descend(r)
        elif node.get('operator') in {'all','any','at_least'}:
            yield from descend(node['rules'])
        elif node.get('operator') == 'conditional':
            yield from descend(node['condition']); yield from descend(node['rule'])
        elif node.get('operator') == 'not':
            yield from descend(node['rule'])
        else: yield node
    return [x for x in descend(tree) if x.get('field')=='gpa']


def test_all_54_records_keep_all_criterion_families_unreleased():
    awards,sources,reviews,batches=data()
    matrix=build_criteria_matrix(awards,sources,reviews,batches)
    assert len(awards)==matrix['catalog_count']==54
    assert set(reviews)=={a['id'] for a in awards}
    assert all(len(row['criteria']) == len(matrix['families']) for row in matrix['scholarships'])
    assert all(not row['eligibility_automation_activated'] for row in matrix['scholarships'])
    assert all(not a['verification']['eligibility_automation_ready'] for a in awards if a['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    by_id={r['scholarship_id']:r for r in matrix['scholarships']}
    assert set(by_id[SID]['criteria']['academic_grade']['structured_claim_ids']) == {
        'deakin20_bachelor_official_average_65_percent',
        'deakin20_postgraduate_official_average_65_percent',
        'deakin20_postgraduate_india_resident_average_60_percent',
    }
    assert by_id[SID]['criterion_review_complete'] is False


def test_deakin_conditional_is_not_65_for_all_routes():
    awards,sources,reviews,_=data()
    review=reviews[SID]
    assert len(review['requirements'])==7
    bachelors, postgraduate=review['requirements'][5:7]
    assert bachelors['operator']==postgraduate['operator']=='conditional'
    assert bachelors['condition']['expected']=='bachelor'
    assert bachelors['rule']['expected']==65 and bachelors['rule']['scale']=='100'
    assert postgraduate['condition']['expected']==['master','master_coursework']
    assert postgraduate['rule']['operator']=='any'
    assert sorted((r['expected'] for r in _deakin_grade_leaves(postgraduate)))==[60,65]
    assert not review['mandatory_requirements_exhaustive']
    assert not review['cycle_evidence_reviewed']
    assert any('Indian' in finding['statement'] for finding in review['research_findings'])
    norm=normalize_review(next(a for a in awards if a['id']==SID),review,sources)
    assert norm['status']=='incomplete_review'
    assert norm['evidence_gate_status']=='ready'
    assert norm['eligibility_automation_activated'] is False
    assert len(norm['source_trace'])==12


def test_tree_index_detects_duplicate_inner_leaf():
    a,s,r,b=data()
    r[SID]['requirements'].append(copy.deepcopy(r[SID]['requirements'][5]['rule']))
    with pytest.raises(CriterionCoverageError, match='Duplicate'):
        build_criteria_matrix(a,s,r,b)


def test_tree_index_detects_invalid_nested_source():
    a,s,r,b=data()
    r[SID]['requirements'][5]['condition']['source_ids']=['src_other']
    with pytest.raises(CriterionCoverageError, match='unowned'):
        build_criteria_matrix(a,s,r,b)

@pytest.mark.parametrize('bad', [{'operator':'any','rules':[]},{'operator':'conditional','condition':{},'rule':{}}, {'operator':'at_least','count':2,'rules':[{'operator':'equals'}]}])
def test_malformed_nested_review_fails_closed(bad):
    a,s,r,b=data()
    r[SID]['requirements']=[bad]
    with pytest.raises(CriterionCoverageError):
        build_criteria_matrix(a,s,r,b)

def test_does_not_mutate_any_catalog_or_review_data(monkeypatch):
    from backend.app import verified_partial_preview as preview
    a,s,r,b=data();original=copy.deepcopy((a,s,r,b))
    def fake_prolog(rules, profile, resolver, trusted_sources):
        assert any(r['operator']=='conditional' for r in rules)
        assert trusted_sources=={'src_deakin_international_20_merit'}
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[]}
    monkeypatch.setattr(preview,'evaluate_verified_tree',fake_prolog)
    result=preview_staged_requirements(a,s,r,SID,{'degree_level':'bachelor','gpa':70,'gpa_scale':'100'})
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['status']=='partial_prolog_preview'
    assert (a,s,r,b)==original

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog needed')
@pytest.mark.parametrize('profile,expected,applicability',[
    ({'degree_level':'bachelor','gpa':70,'gpa_scale':'100'},'satisfied','applies'),
    ({'degree_level':'bachelor','gpa':60,'gpa_scale':'100'},'violated','applies'),
    ({'degree_level':'bachelor','gpa':3.5,'gpa_scale':'4'},'unknown','applies'),
    ({'degree_level':'bachelor'},'unknown','applies'),
    ({'degree_level':'master_coursework','gpa':65,'gpa_scale':'100'},'satisfied','not_applicable'),
    ({'gpa':65,'gpa_scale':'100'},'unknown','unknown'),
])
def test_real_swi_prolog_staged_branch_only(profile,expected,applicability):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.profile_evaluator import get_actual_value
    a,s,r,_=data()
    award=next(x for x in a if x['id']==SID)
    rules=normalize_review(award,r[SID],s)['proposed_eligibility_rules']
    branch=rules[5]
    out=evaluate_verified_tree([branch],profile,get_actual_value,set(award['source_ids']))
    assert out['reasoning_engine']=='swi_prolog'
    assert out['status']==expected
    assert out['conditions'][0]['applicability']==applicability
    # The whole staged preview remains NOT a released eligibility verdict.
    staged=preview_staged_requirements(a,s,r,SID,profile)
    assert staged['overall_scholarship_eligibility']=='unknown'
