"""Official Maastricht 2027/28 programme whitelist: verified, scoped, SWI-Prolog only."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import (get_actual_value, validate_rule, MAASTRICHT_2027_PROGRAMMES)
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree
ROOT=Path(__file__).resolve().parents[2]
SID='maastricht_nl_high_potential_scholarship'
SOURCE='src_maastricht_hhp_participating_programmes_2027_28'
FIELD='maastricht_2027_programme'

def setup():
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    review=json.loads((ROOT/'reports/requirement_reviews.json').read_text())[SID]
    award=next(x for x in awards if x['id']==SID)
    rule=next(x for x in review['requirements'] if x.get('field')==FIELD)
    return award,review,sources,rule

def test_official_list_integrity_and_release_safety():
    award,review,sources,rule=setup()
    doc=json.loads((ROOT/'data/verified/maastricht_2027_programmes.json').read_text())
    assert doc['cycle']=='2027/2028'
    assert len(doc['programmes'])==36 and len(set(doc['programmes']))==36
    assert doc['programmes']==MAASTRICHT_2027_PROGRAMMES==rule['expected']
    assert rule['source_ids']==[SOURCE] and rule['operator']=='one_of'
    assert rule['evidence_reviewed'] and rule['evidence_excerpt']
    assert next(s for s in sources if s['id']==SOURCE)['url']==doc['official_url']
    validate_rule({**rule,'verified':True})
    norm=normalize_review(award,review,sources)
    assert norm['status']=='ready_for_human_release_review'
    assert review['automated_eligibility_allowed'] is True
    assert award['verification']['eligibility_automation_ready'] is True

def test_source_scope_raw_values_and_no_python_whitelist_decision():
    _,_,_,rule=setup()
    profile=lambda value:{'institutional_claims':{'maastricht_2027':{FIELD:value}}}
    for name in [MAASTRICHT_2027_PROGRAMMES[0],'MSc Systems Biology and Bioinformatics']:
        assert get_actual_value(profile(name),rule)==name
    assert get_actual_value(profile(''),rule) is None
    assert get_actual_value({'institutional_claims':{'bristol':{FIELD:MAASTRICHT_2027_PROGRAMMES[0]}}},rule) is None
    assert get_actual_value(profile(MAASTRICHT_2027_PROGRAMMES[0]),{**rule,'source_ids':['src_griffith_guprs']}) is None
    with pytest.raises(ValueError): validate_rule({**rule,'verified':True,'source_ids':['src_griffith_guprs']})
    with pytest.raises(ValueError): validate_rule({**rule,'verified':True,'expected':rule['expected'][:-1]})

@pytest.mark.skipif(shutil.which('swipl') is None, reason='requires SWI-Prolog')
@pytest.mark.parametrize('name,status',[
    ('MA European Studies','satisfied'),
    ('LLM European Law School: spec. Law & AI','satisfied'),
    ('Research Master Cognitive and Clinical Neuroscience: spec. Fundamental Neuroscience','satisfied'),
    ('MSc Systems Biology and Bioinformatics','violated'),
    (None,'unknown'),
])
def test_swi_prolog_decides_whitelist_membership(name,status):
    award,review,sources,rule=setup()
    norm=normalize_review(award,review,sources)
    compiled=next(x for x in norm['proposed_eligibility_rules'] if x.get('field')==FIELD)
    claims={} if name is None else {FIELD:name}
    result=evaluate_verified_tree([compiled],{'institutional_claims':{'maastricht_2027':claims}},get_actual_value,{SOURCE})
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==status

def test_frontend_has_identical_list_and_scoped_profile_field():
    app=(ROOT/'frontend/src/App.tsx').read_text()
    component=(ROOT/'frontend/src/maastricht2027Programmes.ts').read_text()
    arr=component.split('= ',1)[1].rsplit(';',1)[0]
    assert json.loads(arr)==MAASTRICHT_2027_PROGRAMMES
    assert 'maastricht_2027_programme: profile.maastricht_2027_programme || null' in app
    assert 'maastricht2027Programmes.map' in app
    assert 'value="__not_listed__"' in app
