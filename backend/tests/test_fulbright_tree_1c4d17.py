import copy
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from backend.app.fulbright_partial_tree_1c4d17 import (
    SID, KEY, SOURCES, FulbrightPreviewError, build_tree, preview_fulbright
)

ROOT = Path(__file__).resolve().parents[2]
DETAIL = ROOT/'data/review/fulbright_cycle_detail_1c4d16_corrected.json'


def fixture_data():
    d=json.loads(DETAIL.read_text(encoding='utf-8'))
    catalog=[{'id': SID, 'source_ids':['src_fulbright']}]
    reviews={SID:{'mandatory_requirements_exhaustive':False,
                  'automated_eligibility_allowed':False, KEY:d}}
    return catalog,reviews,d


def test_all_ten_source_scopes_and_tree_logic():
    _,_,d=fixture_data()
    tree,trace=build_tree(d)
    assert tree['operator']=='all'
    assert len(trace)==10
    assert len(tree['rules'])==12
    assert any(x['operator']=='any' for x in tree['rules'])
    assert sum(x['operator']=='not' for x in tree['rules'])==7


def test_wrong_cycle_rejected():
    c,r,_=fixture_data()
    with pytest.raises(FulbrightPreviewError):
        preview_fulbright(c,r,{},'2028-2029')


def test_exclusion_missing_fails_closed():
    _,_,d=fixture_data()
    d['rule_scopes']['explicit_ineligibility'].pop()
    with pytest.raises(FulbrightPreviewError):build_tree(d)


def test_source_tampering_rejected():
    _,_,d=fixture_data()
    d['rule_scopes']['core_eligibility'][0]['source_ids']=['fake']
    with pytest.raises(FulbrightPreviewError):build_tree(d)


def test_preview_only_invokes_prolog_and_never_activates():
    c,r,_=fixture_data()
    with patch('backend.app.fulbright_partial_tree_1c4d17.evaluate_verified_tree',
               return_value={'reasoning_engine':'swi_prolog','status':'satisfied'}) as engine:
        output=preview_fulbright(c,r,{})
    assert engine.call_count == 1
    assert output['overall_scholarship_eligibility']=='unknown'
    assert output['eligibility_automation_activated'] is False
    tree,prof,resolver,sources=engine.call_args.args
    assert sources==SOURCES
    assert resolver(prof,{'field':'fb_prior_fulbright_award'}) is None
    assert resolver(prof,{'field':'fb_post_bachelor_work_years'}) is None


def test_work_facts_do_not_require_related_to_field():
    c,r,_=fixture_data()
    p={'fulbright_2027_2028_facts':{'fb_post_bachelor_work_years':2.5}}
    with patch('backend.app.fulbright_partial_tree_1c4d17.evaluate_verified_tree',
               return_value={'reasoning_engine':'swi_prolog'}) as engine:
        preview_fulbright(c,r,p)
    resolver=engine.call_args.args[2]
    assert resolver(p,{'field':'fb_post_bachelor_work_years'})==2.5


def test_invalid_boolean_not_silent_false():
    c,r,_=fixture_data()
    p={'fulbright_2027_2028_facts':{'fb_prior_fulbright_award':'false'}}
    with patch('backend.app.fulbright_partial_tree_1c4d17.evaluate_verified_tree',
               return_value={'reasoning_engine':'swi_prolog'}) as engine:
        preview_fulbright(c,r,p)
    resolver=engine.call_args.args[2]
    assert resolver(p,{'field':'fb_prior_fulbright_award'}) is None


def test_untrusted_engine_rejected():
    c,r,_=fixture_data()
    with patch('backend.app.fulbright_partial_tree_1c4d17.evaluate_verified_tree',
               return_value={'reasoning_engine':'python'}) as engine:
        with pytest.raises(FulbrightPreviewError):preview_fulbright(c,r,{})


def test_actual_prolog_integration_if_available():
    import shutil
    if not shutil.which('swipl'):
        pytest.skip('SWI-Prolog not installed in this environment')
    c,r,_=fixture_data()
    p={'nationality':'Vietnam', 'field':'computer_science',
       'fulbright_2027_2028_facts':{'fb_prior_fulbright_award':True}}
    output=preview_fulbright(c,r,p)
    assert output['partial_tree_result']['reasoning_engine']=='swi_prolog'
    assert output['overall_scholarship_eligibility']=='unknown'
