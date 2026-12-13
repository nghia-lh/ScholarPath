"""Phase 1/3/7: source-bound GPA operands and study-mode integrity."""
import copy
import shutil

import pytest
from pydantic import ValidationError

from backend.app import scholarship_gpa_reference as gpa
from backend.app import verified_tree_bridge as bridge
from backend.app.profile_evaluator import get_actual_value

SID = gpa.GRIFFITH_MERIT_GPA_AWARD
SRC = 'src_griffith_international_academic_merit'
RULE = {'field':'gpa', 'operator':'minimum', 'expected':4.5, 'scale':'7.0', 'verified':True, 'source_ids':[SRC]}
MODE = 'is_maastricht_2027_participating_full_time_master'
MSRC = 'src_maastricht_nl_high_potential_scholarship'
MODE_RULE = {'field':MODE, 'operator':'equals', 'expected':True, 'verified':True, 'source_ids':[MSRC]}

def request(**changes):
    args = dict(scholarship_id=SID, original_gpa=3.2, original_scale=4, minimum_passing_grade=2, qualification_type='tertiary')
    return gpa.GpaReferenceRequest(**{**args, **changes})

def profile(**changes):
    return {**{'gpa':3.2, 'gpa_scale':'4.0', 'gpa_minimum_passing_grade':2, 'gpa_qualification_type':'tertiary', 'griffith_commencement_intake':'2027-T1'}, **changes}

@pytest.mark.parametrize('field,value',[('original_gpa',True),('original_gpa','3.2'),('minimum_passing_grade',False),('minimum_passing_grade','2')])
def test_reference_request_rejects_coercion(field,value):
    with pytest.raises(ValidationError):
        request(**{field:value})

def test_omitted_qualification_is_not_tertiary():
    result = gpa.lookup_reference(gpa.GpaReferenceRequest(scholarship_id=SID, original_gpa=3.2, original_scale=4, minimum_passing_grade=2))
    assert result['status']=='qualification_required'
    assert 'original_scale_threshold' not in result
    assert result['eligibility_status'] is None

@pytest.mark.parametrize('mutation', ['missing','duplicate','url','status','source_type','scholarship_id','academic_cycle'])
def test_reference_requires_exact_independently_registered_source(monkeypatch,mutation):
    original=gpa.get_verified_sources()
    matched=next(s for s in original if s['id']==gpa.GRIFFITH_MERIT_GPA_SOURCE_ID)
    sources=[s for s in original if s['id']!=matched['id']]
    if mutation=='duplicate': sources.extend([matched,copy.deepcopy(matched)])
    elif mutation!='missing': sources.append({**matched,mutation:'untrusted'})
    monkeypatch.setattr(gpa,'get_verified_sources',lambda:sources)
    with pytest.raises(ValueError,match='source is absent'):
        gpa.lookup_reference(request())
    assert bridge._apply_official_griffith_gpa_reference([RULE],profile())==[RULE]

@pytest.mark.parametrize('mutation,value',[('source_url','https://example.edu/tampered'),('academic_cycle','2027-2028'),('target_minimum_gpa',6),('target_scale',10),('source_id','other')])
def test_table_cannot_rebind_to_other_policy(monkeypatch,mutation,value):
    rules=gpa._load_rules()
    monkeypatch.setattr(gpa,'_load_rules',lambda:[{**rules[0],mutation:value}])
    with pytest.raises(ValueError): gpa.lookup_reference(request())

def test_reference_provenance_and_unchanged_rule():
    result=gpa.lookup_reference(request())
    assert result['source_id']==gpa.GRIFFITH_MERIT_GPA_SOURCE_ID
    assert result['source_url']==gpa.GRIFFITH_MERIT_GPA_URL
    assert result['original_scale_threshold']==2.4
    rules=copy.deepcopy([RULE]); out=bridge._apply_official_griffith_gpa_reference(rules,profile())
    assert out[0]['expected']==2.4 and rules==[RULE]
    assert gpa.GRIFFITH_MERIT_GPA_SOURCE_ID in out[0]['official_gpa_reference_note']

@pytest.mark.parametrize('changes',[{'griffith_commencement_intake':'2027garbage'},{'griffith_commencement_intake':'2027-T4'},{'griffith_commencement_intake':2027},{'griffith_commencement_intake':'2025-T3','gpa_reference_academic_cycle':'2026-2027'},{'griffith_commencement_intake':'2027-T2','gpa_reference_academic_cycle':'2028-2029'},{'gpa':True},{'gpa_minimum_passing_grade':False},{'gpa_minimum_passing_grade':'2'}])
def test_invalid_scope_or_operands_do_not_rewrite(changes):
    assert bridge._apply_official_griffith_gpa_reference([RULE],profile(**changes))==[RULE]

@pytest.mark.parametrize('mode,flat,raw,expected',[('part_time',None,None,False),('part_time',None,False,False),('part_time',None,True,None),('full_time',None,None,None),('full_time',None,True,True),('full_time',False,True,None),('bad',None,True,None),(None,None,True,True),('part_time',None,1,None)])
def test_maastricht_mode_is_reused_without_inventing_application(mode,flat,raw,expected):
    p={'study_mode':mode,'is_full_time_study':flat,'institutional_claims':{'maastricht_2027':{MODE:raw}}}
    assert get_actual_value(p,MODE_RULE) is expected

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('mode,raw,status',[('part_time',None,'violated'),('part_time',True,'unknown'),('full_time',None,'unknown'),('full_time',True,'satisfied')])
def test_live_maastricht_mode_rule(mode,raw,status):
    p={'study_mode':mode,'institutional_claims':{'maastricht_2027':{MODE:raw}}}
    result=bridge.evaluate_verified_tree([MODE_RULE],p,get_actual_value,{MSRC})
    assert result['status']==status and result['reasoning_engine']=='swi_prolog'


def test_registry_rows_match_published_page_ten_for_supported_scales():
    # Independently transcribed from the official PDF, p. 10. No interpolation.
    expected = {
        4: {1:1.5, 1.5:2, 1.75:2.2, 2:2.4, 2.25:2.6, 2.33:2.7},
        10: {3:4.2, 4:5, 5:5.9, 6:6.7},
        100: {33:55.3, 35:56.6, 39.5:49.5, 40:50, 45:54.1, 46:55,
              48:56.6, 50:58.4, 51:59.1, 54:61.6, 55:62.5, 60:66.6,
              61:67.5, 64:70, 65:70.8, 70:75},
    }
    registered = gpa._verified_rules(gpa._catalog())[SID][0]
    actual = {}
    for row in registered['equivalent_source_thresholds']:
        actual.setdefault(row['scale'], {})[row['pass_mark']] = row['minimum_gpa']
    assert actual == expected
