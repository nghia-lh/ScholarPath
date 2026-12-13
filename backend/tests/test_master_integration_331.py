"""Preserve proof snapshots in the follow-up and What-if integration."""
from copy import deepcopy
import shutil
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import staged_what_if as wi, scholarship_followup_service as followup
from backend.app.verified_tree_bridge import _compile_rule, _restore_tree, evaluate_verified_tree
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_catalog import get_verified_scholarships
from scripts.audit_final_traceability_304 import leaves


def scope_row():
    return {'scope':'released_published_initial_eligibility_NOT_award_selection','scholarship_id':'fixture',
            'comparison_performed':False,'eligibility_changed':False,'reasoning_engine':'mixed',
            'baseline_prolog_status':'unknown','baseline_conditions':[{'status':'unknown'}],
            'baseline_scope_exclusion':None,'scenario_prolog_status':None,'scenario_conditions':[],
            'scenario_scope_exclusion':'out_of_reviewed_degree_route_scope',
            'availability_checked':False,'award_selection_guaranteed':False}


def test_selected_whatif_returns_scope_exclusion_not_validation_error(monkeypatch):
    row=scope_row()
    def run(*args):
        raise wi.ScopedWhatIfError(row)
    monkeypatch.setattr(wi,'compare_verified_what_if',run)
    result=TestClient(app).post('/api/verified/verified-what-if',json={'baseline':{},'scenario':{'degree_level':'phd'},'scholarship_id':'fixture'})
    assert result.status_code==200 and result.json()==row
    assert wi._valid_scope_comparison(result.json())


def test_actual_operand_reused_for_followup(monkeypatch):
    monkeypatch.setattr(followup,'get_actual_value',lambda *a:pytest.fail('Resolver executed twice'))
    for actual in (False,0,3.4,'Vietnam'):
        assert followup._has_comparable_input({}, {}, {'actual':actual})
    assert not followup._has_comparable_input({}, {}, {'actual':None})
    assert not followup._has_comparable_input({}, {}, {'actual':6,'actual_is_lower_bound':True})


def leaf(sid,field):
    award=next(a for a in get_verified_scholarships() if a['id']==sid)
    return next(r for _,r in leaves(award['eligibility_rules']) if r['field']==field)


@pytest.mark.parametrize('sid,field,profile,actual,expected',[
    ('maastricht_nl_high_potential_scholarship','is_maastricht_2027_35_or_younger_on_sept_1',{'institutional_claims':{'maastricht_2027':{'date_of_birth':'1992-09-01'}}},True,'date_of_birth'),
    ('griffith_guiprs','has_guiprs_2027_honours_2a_or_equivalent',{},True,'academic_history'),
    ('griffith_guiprs','has_guiprs_2027_honours_2a_or_equivalent',{'institutional_claims':{'griffith_guiprs':{'has_guiprs_2027_honours_2a_or_equivalent':True}}},True,None),
])
def test_structured_input_provenance_transported(sid,field,profile,actual,expected):
    rule=leaf(sid,field); facts={}; old=deepcopy(profile)
    expr=_compile_rule(rule,profile,lambda *_:actual,set(rule['source_ids']),facts,'key')
    restored=_restore_tree({'expression':expr,'status':'satisfied','actual':actual})
    assert restored.get('profile_input_field')==expected
    assert restored['actual'] is actual and profile==old


@pytest.mark.skipif(not shutil.which('swipl'),reason='SWI-Prolog required')
def test_live_date_provenance_and_verdict():
    rule=leaf('maastricht_nl_high_potential_scholarship','is_maastricht_2027_35_or_younger_on_sept_1')
    for birth,status in [('1991-09-01','violated'),('1991-09-02','satisfied')]:
        p={'institutional_claims':{'maastricht_2027':{'date_of_birth':birth}}}
        r=evaluate_verified_tree([rule],p,get_actual_value,set(rule['source_ids']))
        assert r['status']==status and r['reasoning_engine']=='swi_prolog'
        assert r['conditions'][0]['profile_input_field']=='date_of_birth'
