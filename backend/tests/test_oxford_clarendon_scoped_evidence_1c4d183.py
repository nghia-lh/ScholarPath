"""Oxford Clarendon Batch 183: audited findings, no premature release.

No inferred award, GPA cutoff, publication rank or release attestation.
"""
import json
from pathlib import Path

from backend.app.requirement_normalizer import normalize_review, reconcile_research_findings
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
SID = 'oxford_clarendon_scholarship'


def fixtures():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf-8'))
    catalog = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    reviews = read('reports/requirement_reviews.json')
    return next(s for s in catalog if s['id'] == SID), sources, reviews[SID]


def leaves(nodes):
    for node in nodes:
        if node.get('operator') in {'not', 'conditional'}:
            yield from leaves([node['rule']])
            if node['operator'] == 'conditional':
                yield from leaves([node['condition']])
        elif node.get('operator') in {'all', 'any', 'at_least'}:
            yield from leaves(node['rules'])
        else:
            yield node


def test_scope_and_deadline_observations_link_to_real_reviewed_rules():
    award, sources, review = fixtures()
    atoms = list(leaves(review['requirements']))
    findings = review['research_findings']
    links = reconcile_research_findings(review, atoms)
    assert len(atoms) == 4
    assert links[0]['link_verified'] and not links[0]['eligibility_blocking']
    assert links[1]['link_verified'] and not links[1]['eligibility_blocking']
    assert findings[0]['requirement_id'] == 'oxford_clarendon_new_masters_or_dphil_scope'
    assert findings[1]['requirement_id'] == 'oxford_clarendon_new_degree_course_funding_deadline'
    for finding in findings[:2]:
        rule = next(x for x in atoms if x['id'] == finding['requirement_id'])
        assert finding['source_ids'] == rule['source_ids']
        assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
    result = normalize_review(award, review, sources)
    assert result['status'] == 'incomplete_review'
    assert result['eligibility_blocking_finding_count'] == 0  # Batch 185 linked both existing exception rules
    assert not result['catalog_mutated'] and not result['eligibility_automation_activated']


def test_selection_publications_and_funding_never_become_hard_eligibility():
    award, sources, review = fixtures()
    fields = {x['field'] for x in leaves(review['requirements'])}
    assert 'gpa' not in fields
    assert not any('paper' in x or 'rank' in x or 'publication' in x for x in fields)
    competitive = next(x for x in review['research_findings'] if x.get('key') == 'clarendon_publications_optional_evidence')
    assert competitive['kind'] == 'competitive'
    assert 'CORE A*/A/B/C' in competitive['statement']
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is False
    assert not award['verification']['eligibility_automation_ready']
    assert award['eligibility_rules'] == []
    assert award['funding_details']['review_status'] == 'verified_components_not_full_cost_of_living_guarantee'


def test_batch_does_not_change_mvp_release_count():
    summary = summarize()
    assert summary['groups']['primary']['fully_verified'] == 10
    row = next(x for x in summary['groups']['primary']['per_scholarship'] if x['id'] == SID)
    assert len(row['remaining_release_gates']) == 1
    assert row['findings'] == 0  # No unmapped mandatory finding; five gates still closed
