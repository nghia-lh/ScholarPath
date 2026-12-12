from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('batch27', ROOT / 'scripts/validate_official_batch_1c4d27.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def load():
    catalog = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    batch = json.loads((ROOT / 'data/review/official_requirement_evidence_1c4d27.json').read_text())
    return catalog, sources, batch


def test_full_catalog_manifest_and_no_release():
    a, s, b = load()
    r = module.validate(a, s, b)
    assert set(r['catalog_ids']) == {x['id'] for x in a}
    assert r['source_page_checked_count'] == 7
    assert r['catalog_size'] == 54
    assert r['source_observations_count'] == 36
    assert r['full_eligibility_released_count'] == 0


def test_no_duplicate_previous_scholarship_batch():
    a, s, b = load()
    previous = {'records': [{'scholarship_id':'nus_research_scholarship'}]}
    with pytest.raises(module.EvidenceBatchError):
        module.validate(a, s, b, (previous,))


def test_deterministic_and_no_input_mutation():
    a, s, b = load()
    before = copy.deepcopy((a,s,b))
    assert module.validate(a,s,b) == module.validate(a,s,b)
    assert (a,s,b) == before


def test_duplicate_observation_rejected():
    a,s,b = load()
    b['records'][0]['observations'].append(copy.deepcopy(b['records'][0]['observations'][0]))
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)


def test_orphan_or_duplicate_scholarship_rejected():
    a,s,b = load()
    b['records'][0]['scholarship_id'] = 'not_in_catalog'
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)
    a,s,b = load()
    a.append(copy.deepcopy(a[0]))
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)


def test_source_ownership_and_domain_guard():
    a,s,b = load()
    b['records'][0]['registered_source_id'] = 'src_nus_research'
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)
    a,s,b = load()
    b['records'][0]['official_url'] = 'https://not-official.example/mext'
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)


def test_missing_cycle_or_scope_is_blocked():
    a,s,b = load()
    b['records'][0]['review_scope'] = ''
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)


def test_missing_tracing_or_hidden_promotion_rejected():
    a,s,b = load()
    b['records'][0]['observations'][0]['source_section'] = ''
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)
    a,s,b = load()
    b['records'][0]['observations'][0]['status'] = 'eligible'
    with pytest.raises(module.EvidenceBatchError): module.validate(a,s,b)


def test_hard_soft_differences_are_preserved():
    _,_,b = load()
    by_id = {r['scholarship_id']:r for r in b['records']}
    nus = by_id['nus_research_scholarship']['observations']
    assert next(x for x in nus if x['key']=='gre')['classification'] == 'optional_competitive'
    assert next(x for x in nus if x['key']=='documents')['classification'] == 'mandatory_general'
    assert by_id['nus_asean_research_scholarship']['eligibility_automation_ready'] is False


def test_no_generalized_program_specific_requirements():
    _,_,b = load()
    r = {x['scholarship_id']:x for x in b['records']}
    assert 'programme' in r['erasmus_mundus_joint_masters']['observations'][1]['unresolved'] or 'consortium' in r['erasmus_mundus_joint_masters']['observations'][1]['statement']
    for x in r.values():
        assert x['full_requirements_verified'] is False

@pytest.mark.parametrize('degree,status', [('phd','satisfied'), ('master','violated'), (None,'unknown')])
def test_nus_asean_source_scoped_phd_atom_uses_swi_prolog(degree, status):
    """Single sourced degree atom, NEVER a complete scholarship decision."""
    import shutil
    if shutil.which('swipl') is None:
        pytest.skip('SWI-Prolog unavailable on test host')
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.profile_evaluator import get_actual_value
    a,s,b = load()
    nus = next(x for x in b['records'] if x['scholarship_id']=='nus_asean_research_scholarship')
    assert next(x for x in nus['observations'] if x['key']=='degree')['source_section'] == 'Eligibility: Qualification Types'
    atom = {'field':'degree_level','operator':'equals','expected':'phd','verified':True,
            'source_ids':['src_nus_asean']}
    result = evaluate_verified_tree([atom], {'target_degree_level':degree}, get_actual_value, {'src_nus_asean'})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status
    # The award still has unverified degree-programme, academic and document rules.
    assert nus['eligibility_automation_ready'] is False
