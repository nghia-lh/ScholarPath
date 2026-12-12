"""Bristol 2027/28 official-cycle and exclusions signoff is not eligibility release."""
import json
from pathlib import Path
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[2]
SID = 'bristol_think_big_scholarship'
SRC = 'src_bristol_think_big_2027_terms'


def _load():
    scholarships = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    review = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())[SID]
    return next(x for x in scholarships if x['id'] == SID), sources, review


def _flatten(nodes):
    if isinstance(nodes, list):
        for node in nodes:
            yield from _flatten(node)
    elif isinstance(nodes, dict):
        if 'field' in nodes:
            yield nodes
        for field in ('rules', 'condition', 'rule'):
            if field in nodes:
                yield from _flatten(nodes[field])


def test_two_official_policy_review_gates_closed_without_eligibility_release():
    scholarship, sources, review = _load()
    assert '2027' in review['application_cycle']
    assert review['exceptions_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['automated_eligibility_allowed'] is True
    assert review['unresolved_mandatory_requirements'] == []
    result = normalize_review(scholarship, review, sources)
    assert result['status'] == 'ready_for_human_release_review'
    assert result['final_eligibility_rules'] is None if 'final_eligibility_rules' in result else True


def test_official_exclusion_rules_preserved_and_source_scoped():
    scholarship, sources, review = _load()
    assert any(s['id'] == SRC and '2027' in s['title'] for s in sources)
    rules = {r['id']: r for r in _flatten(review['requirements'])}
    for key in ('bristol_2027_external_full_tuition_exclusion_1c4d105',
                'bristol_2027_september_entry_only',
                'bristol_2027_ucas_firm_choice',
                'bristol_2027_offer_received_before_8_april'):
        assert key in rules
        assert rules[key]['source_ids'] == [SRC]
        assert rules[key]['evidence_reviewed'] is True
    assert review['research_findings']
    assert any(f.get('key') == 'bristol_2027_discount_stacking' and
               f.get('mapping_status') == 'verified_funding_combination_policy_not_initial_eligibility'
               for f in review['research_findings'])
