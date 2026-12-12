"""Bristol 2027/28: reconcile ONLY source-matched rules; keep awards & release separate."""
import json
from pathlib import Path
from backend.app.requirement_normalizer import reconcile_research_findings, normalize_review
from scripts.audit_eligibility_readiness import _pending_research_findings

ROOT = Path(__file__).resolve().parents[2]
SID = 'bristol_think_big_scholarship'
TERMS = 'src_bristol_think_big_2027_terms'

def _fixture():
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    award = next(x for x in json.loads((ROOT / 'data/verified/scholarships.json').read_text()) if x['id'] == SID)
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    return review, award, sources

def _leaves(node):
    if 'id' in node:
        yield node
    for v in node.values():
        if isinstance(v, dict): yield from _leaves(v)
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, dict): yield from _leaves(item)

def test_reconciled_bristol_2027_facts_are_exact_source_and_rule_backed():
    review, award, sources = _fixture()
    rules = [leaf for node in review['requirements'] for leaf in _leaves(node)]
    links = reconcile_research_findings(review, rules)
    findings = review['research_findings']
    mapped = [(f, l) for f, l in zip(findings, links) if f.get('mapping_status') == 'mapped_to_reviewed_rule']
    assert len(mapped) >= 8
    assert all(l['link_verified'] and not l['eligibility_blocking'] for _, l in mapped)
    # No broad unreviewed assertion that all rules or exceptions are complete.
    assert _pending_research_findings(review) == []
    stacking = next(f for f in findings if f.get('key') == 'bristol_2027_discount_stacking')
    assert stacking['kind'] == 'funding'
    assert stacking['mapping_status'] == 'verified_funding_combination_policy_not_initial_eligibility'
    assert stacking['evidence_reviewed'] is True
    assert 'financial_feasibility.py' in stacking['policy_implementation']
    norm = normalize_review(award, review, sources)
    assert norm['status'] == 'ready_for_human_release_review'
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True

def test_bristol_ambassador_expectation_is_post_award_only():
    review, _, _ = _fixture()
    ambassador = [f for f in review['research_findings'] if f.get('key') == 'bristol_2027_ambassador_expectation_post_award']
    assert len(ambassador) == 1
    fact = ambassador[0]
    assert fact['kind'] == 'post_award'
    assert fact['source_ids'] == [TERMS]
    assert fact['evidence_reviewed'] is True
    assert fact['evidence_excerpt']
    assert not any('ambassador' in str(q.get('field', '')).lower() for n in review['requirements'] for q in _leaves(n))

def test_reconciliation_cannot_fake_a_new_source_mapping():
    review, _, _ = _fixture()
    rules = [leaf for node in review['requirements'] for leaf in _leaves(node)]
    candidate = next(f for f in review['research_findings'] if f.get('key') == 'bristol_2027_offer_received')
    original_id = candidate['requirement_id']
    candidate['source_ids'] = ['src_maastricht_nl_high_potential_scholarship']
    link = reconcile_research_findings(review, rules)
    index = review['research_findings'].index(candidate)
    assert candidate['requirement_id'] == original_id
    assert 'finding_claim_source_mismatch' in link[index]['problems']
    assert link[index]['eligibility_blocking']
