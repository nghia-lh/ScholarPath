import copy
import importlib.util
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('fulbright_corrected', ROOT / 'scripts/upgrade_fulbright_review_1c4d16.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
F = json.loads((ROOT/'data/review/fulbright_cycle_detail_1c4d16_corrected.json').read_text(encoding='utf-8'))

def fixture():
    ids = ['fulbright_vietnamese_student_program','daad_epos','mext_research_students']
    c = [{'id': x} for x in ids]
    r = {x: {'requirements': [], 'automated_eligibility_allowed': False, 'mandatory_requirements_exhaustive':False} for x in ids}
    return c, r

def test_five_source_exclusions():
    claims = F['rule_scopes']['explicit_ineligibility']
    assert len(claims) == 5
    assert {c['id'] for c in claims} == {'prior_fulbright_award','living_or_studying_abroad','recent_us_bachelor_or_master','mission_staff_and_family','recent_full_postgraduate_award'}

def test_core_language_and_work_and_degree():
    core = {c['id']:c for c in F['rule_scopes']['core_eligibility']}
    assert 'language_any_of' in core and 'experience_after_degree' in core and 'bachelor_completed' in core
    assert 'two years' in core['experience_after_degree']['statement'].lower()

def test_field_table_not_scholarship_gpa_or_grade():
    assert F['gpa']['programme_has_explicit_minimum_gpa'] is False
    assert all('automatic' not in c['kind'] for c in F['rule_scopes']['programme_specific'])
    assert any('2018' in c['statement'] for c in F['rule_scopes']['programme_specific'])

def test_existing_review_preserved_and_legacy_kept():
    c,r=fixture()
    r['fulbright_vietnamese_student_program']['verified_cycle_detail_1c4d16']={'old':'preserve'}
    o, changed=mod.merge(c,r,F)
    assert changed
    assert o['daad_epos']==r['daad_epos']
    assert o['fulbright_vietnamese_student_program']['verified_cycle_detail_1c4d16']=={'old':'preserve'}
    assert mod.KEY not in r['fulbright_vietnamese_student_program']
    assert o['fulbright_vietnamese_student_program']['automated_eligibility_allowed'] is False

def test_idempotent():
    c,r=fixture()
    o,_=mod.merge(c,r,F)
    o2,changed=mod.merge(c,o,F)
    assert not changed and o2==o

def test_no_wrong_cycle():
    c,r=fixture(); f=copy.deepcopy(F); f['application_cycle']='2028-2029'
    with pytest.raises(ValueError): mod.merge(c,r,f)

def test_broken_source_rejected():
    c,r=fixture(); f=copy.deepcopy(F); f['rule_scopes']['explicit_ineligibility'][0]['source_ids']=['invented']
    with pytest.raises(ValueError): mod.merge(c,r,f)

def test_missing_exclusions_rejected():
    c,r=fixture(); f=copy.deepcopy(F); f['rule_scopes']['explicit_ineligibility']=[]
    with pytest.raises(ValueError): mod.merge(c,r,f)

def test_conflict_rejected():
    c,r=fixture(); o,_=mod.merge(c,r,F)
    f=copy.deepcopy(F); f['unresolved'].append('different')
    with pytest.raises(ValueError): mod.merge(c,o,f)

def test_signed_off_review_rejected():
    c,r=fixture();r['fulbright_vietnamese_student_program']['automated_eligibility_allowed']=True
    with pytest.raises(ValueError): mod.merge(c,r,F)

def test_54_real_catalog_compatible_if_present():
    p=ROOT/'data/verified/scholarships.json'; q=ROOT/'reports/requirement_reviews.json'
    if not p.exists() or not q.exists():pytest.skip('No full local catalog fixture')
    catalog=json.loads(p.read_text()); reviews=json.loads(q.read_text())
    o,_=mod.merge(catalog,reviews,F)
    assert len(o)==len(catalog) and set(o)==set(reviews)
