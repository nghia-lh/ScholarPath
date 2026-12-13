"""Final policy integrity and Maastricht date-derived fact regression."""
from copy import deepcopy
from datetime import date
import shutil
import pytest
from backend.app import profile_evaluator as pe, verified_catalog as vc
from backend.app.source_evidence import audit_target_evidence
from backend.app.verified_evaluation_service import evaluate_documented_target
from backend.app.scholarship_followup_service import _supplied_input_for_rule
from backend.app.fact_identity import same_json_fact
from scripts.audit_final_traceability_304 import audit, policy_shape
SID = 'maastricht_nl_high_potential_scholarship'
FIELD = 'is_maastricht_2027_35_or_younger_on_sept_1'
SOURCE = pe.MAASTRICHT_2027_SOURCE

def award():
    return next(x for x in vc.get_verified_scholarships() if x['id'] == SID)

def age_rule():
    return next(x for x in award()['eligibility_rules'] if x.get('field') == FIELD)

@pytest.mark.parametrize('change', [
    {'status': 'unreviewed'}, {'source_type': 'community_forum'},
    {'country': 'Australia'}, {'scholarship_id': 'other_award'},
    {'program_id': 'other_programme'}, {'status': 'official_source_reviewed_partial'},
])
def test_catalog_source_metadata_blocks_before_inference(monkeypatch, change):
    sources = vc.get_verified_sources()
    next(x for x in sources if x['id'] == SOURCE).update(change)
    monkeypatch.setattr(pe, 'evaluate_target', lambda *a, **k: pytest.fail('Untrusted source reached evaluator'))
    result = evaluate_documented_target(award(), {}, 'scholarship', sources=sources)
    assert result['evaluation_performed'] is False
    assert result['status'] == 'unknown'
    assert result['evidence_audit']['evidence_status'] == 'needs_review'

def test_rule_cannot_borrow_another_scholarship_source():
    target = award()
    rule = next(x for x in target['eligibility_rules'] if x.get('field') == FIELD)
    rule['source_ids'] = ['src_griffith_guiprs']
    report = audit_target_evidence(target, vc.get_verified_sources())
    assert report['evidence_status'] == 'needs_review'
    assert any('not owned' in issue for issue in report['issues'])

def test_all_nested_review_leaves_match_exact_structure():
    report = audit()
    assert not report['structural_errors']
    assert len(report['rows']) == 10
    assert sum(len(row['requirement_review_trace']) for row in report['rows']) == 112
    assert all(row['review_tree_structure_matches'] for row in report['rows'])
    assert all(x['trace_status'] == 'exact_leaf_match' for row in report['rows'] for x in row['requirement_review_trace'])
    assert report['full_coverage_certified'] is False

@pytest.mark.parametrize('mutate', [
    lambda a: a.update(operator='all'),
    lambda a: a['rules'][0].update(expected=1),
    lambda a: a['rules'][0].update(source_ids=['other']),
    lambda a: a['rules'][0].update(scale='10'),
    lambda a: a['rules'].reverse(),
])
def test_tree_match_rejects_changed_logic_and_typed_operands(mutate):
    original = {'operator': 'any', 'rules': [age_rule(), {'operator':'equals','field':'other','expected':False,'source_ids':[SOURCE]}]}
    other = deepcopy(original)
    mutate(other)
    assert not same_json_fact(policy_shape(original), policy_shape(other))

@pytest.mark.parametrize('raw', ['1991-02-30', '1991-09', '2027-09-02', 1991, True, []])
def test_malformed_date_cannot_be_rescued_by_legacy_claim(monkeypatch, raw):
    monkeypatch.setattr(pe, 'evaluate_verified_tree', lambda *a, **k: pytest.fail('Invalid fact reached engine'))
    assert pe.maastricht_age_fact({'date_of_birth':raw, FIELD:True}) is None

def test_date_ordinal_handoff_and_legacy_conflict(monkeypatch):
    def engine(rules, facts, resolver, sources):
        assert rules[0]['expected'] == date(1991, 9, 2).toordinal()
        assert facts['birth_date_ordinal'] == date(1991, 9, 1).toordinal()
        assert sources == {SOURCE}
        return {'reasoning_engine':'swi_prolog', 'status':'violated'}
    monkeypatch.setattr(pe, 'evaluate_verified_tree', engine)
    assert pe.maastricht_age_fact({'date_of_birth':'1991-09-01'}) is False
    assert pe.maastricht_age_fact({'date_of_birth':'1991-09-01',FIELD:True}) is None
    assert pe.maastricht_age_fact({FIELD:True}) is True
    assert pe.maastricht_age_fact({FIELD:1}) is None

def test_supplied_date_not_a_duplicate_age_question():
    profile = {'institutional_claims': {'maastricht_2027': {'date_of_birth': 'invalid'}}}
    assert _supplied_input_for_rule(profile, age_rule()) is True

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('birthday,claim,expected', [
    ('1991-09-01',None,False), ('1991-09-02',None,True),
    ('1992-02-29',None,True), ('1991-09-01',True,None),
    ('1991-09-02',False,None), ('1991-09-02',True,True),
])
def test_real_prolog_age_boundary_and_conflicts(birthday,claim,expected):
    profile = {'institutional_claims': {'maastricht_2027': {'date_of_birth':birthday,FIELD:claim}}}
    assert pe.get_actual_value(profile, age_rule()) is expected

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('birthday,claim,status', [
    ('1991-09-01', None, 'violated'), ('1991-09-02', None, 'satisfied'),
    ('1991-09-01', True, 'unknown'),
])
def test_age_fact_in_existing_prolog_award_leaf(birthday, claim, status):
    profile = {'institutional_claims': {'maastricht_2027': {'date_of_birth':birthday, FIELD:claim}}}
    result = pe.evaluate_verified_tree([age_rule()], profile, pe.get_actual_value, {SOURCE})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == status
    leaf = result['conditions'][0]
    assert leaf['status'] == status and leaf['source_ids'] == [SOURCE]
    assert 'birth date' in leaf['note']
