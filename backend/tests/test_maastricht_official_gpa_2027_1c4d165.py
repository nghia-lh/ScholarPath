"""Maastricht 2027/28: only official GPA scale equivalents enter SWI-Prolog."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT = Path(__file__).resolve().parents[2]
SID = 'maastricht_nl_high_potential_scholarship'
SOURCE = 'src_maastricht_nl_high_potential_scholarship'


def data():
    read = lambda file: json.loads((ROOT / file).read_text())
    return (next(a for a in read('data/verified/scholarships.json') if a['id']==SID),
            read('reports/requirement_reviews.json')[SID], read('data/verified/sources.json'))


def gpa_rule():
    award, review, sources = data()
    normalized = normalize_review(award, review, sources)
    assert normalized['status'] == 'ready_for_human_release_review'
    assert review['automated_eligibility_allowed'] is True
    rule = next(r for r in normalized['proposed_eligibility_rules']
                if r.get('operator') == 'any' and any('gpa_scale' in str(c) for c in r.get('rules', [])))
    return rule


def test_source_cited_exact_scale_thresholds_only():
    _, review, _ = data()
    # A single GPA policy group; duplicated mandatory trees can create
    # redundant or unknown Prolog explanations.
    matching = [node for node in review['requirements']
                if isinstance(node, dict) and node.get('operator') == 'any'
                and 'gpa' in str(node)]
    assert len(matching) == 1
    assert 'maastricht_2027_gpa_four_scale_check' in str(matching[0])
    rule = gpa_rule()
    assert len(rule['rules']) == 3
    assert {(branch['rules'][0]['expected'], branch['rules'][1]['expected'])
            for branch in rule['rules']} == {('4.0',3.0),('10.0',7.5),('100',75)}
    for branch in rule['rules']:
        guard, threshold = branch['rules']
        assert branch['operator'] == 'all'
        assert guard['field'] == 'gpa_scale'
        assert threshold['field'] == 'gpa' and threshold['scale'] == guard['expected']
        assert guard['source_ids'] == threshold['source_ids'] == [SOURCE]
        assert threshold['evidence_reviewed']
        validate_rule(guard)
        validate_rule(threshold)
        with pytest.raises(ValueError):
            validate_rule({**guard, 'source_ids': ['src_griffith_guprs']})


@pytest.mark.parametrize('scale,score,expected', [
    ('4.0',3.0,'satisfied'),('4.0',2.99,'violated'),
    ('10.0',7.5,'satisfied'),('10.0',7.49,'violated'),
    ('100',75,'satisfied'),('100',74.9,'violated'),
    ('4.0',None,'unknown'),('10.0',None,'unknown'),
    (None,3.5,'unknown'),('5.0',4.0,'unknown'),
])
@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_gpa_prolog_exact_scale_threshold(scale,score,expected):
    rule = gpa_rule()
    profile = {'gpa':score,'gpa_scale':scale}
    result = evaluate_verified_tree([rule],profile,get_actual_value,{SOURCE})
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected
