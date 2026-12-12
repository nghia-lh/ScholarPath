import importlib.util
import json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'scripts'/'populate_all54_requirement_reviews_1c4d9.py'
spec=importlib.util.spec_from_file_location('all54_reviews_1c4d9',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def sample():
 return json.loads((ROOT/'data/verified/scholarships.json').read_text()),json.loads((ROOT/'data/verified/sources.json').read_text())

def test_every_catalog_id_has_a_record():
 catalog,sources=sample(); out,rows=mod.validate_and_plan(catalog,sources,{})
 assert len(out)==len(catalog)==54
 assert {r['scholarship_id'] for r in rows}=={c['id'] for c in catalog}

def test_existing_reviews_preserved():
 catalog,sources=sample(); old={'griffith_international_academic_merit':{'manually_entered':'preserve'}}
 out,rows=mod.validate_and_plan(catalog,sources,old)
 assert out['griffith_international_academic_merit'] is old['griffith_international_academic_merit']
 assert len(out)==54

def test_no_automatic_activation_and_pending_not_false_verified():
 catalog,sources=sample();out,rows=mod.validate_and_plan(catalog,sources,{})
 assert all(not x['automated_eligibility_allowed'] for x in out.values())
 assert all(not x['mandatory_requirements_exhaustive'] for x in out.values())
 assert any(r['review_state']=='catalog_source_pending_review' for r in rows)
 assert all(not x['research_findings'] for x in out.values() if x.get('source_review_status')=='source_review_pending')

def test_named_provider_findings_are_source_grounded():
 catalog,sources=sample();out,_=mod.validate_and_plan(catalog,sources,{})
 for sid in mod.ADDITIONAL:
  assert out[sid]['research_findings']
  assert all(x['source_ids'] for x in out[sid]['research_findings'])
 assert out['daad_epos']['requirements']==[]

def test_bad_source_ref_fails_closed():
 catalog,sources=sample();catalog[0]={**catalog[0],'source_ids':['nonexistent']}
 with pytest.raises(ValueError):mod.validate_and_plan(catalog,sources,{})

def test_orphan_existing_review_rejected():
 catalog,sources=sample()
 with pytest.raises(ValueError):mod.validate_and_plan(catalog,sources,{'nonexistent':{}})
