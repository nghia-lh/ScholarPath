"""Batch 319: derived operands, scoped reuse and cross-view review metadata.
Operand capture is not a replacement for the separate real SWI tests below.
"""
from copy import deepcopy
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s
from backend.app.profile_evaluator import get_actual_value
from backend.app.scholarship_followup_service import _supplied_input_for_rule
from backend.app.verified_tree_bridge import _compile_rule

REAL = pytest.mark.skipif(not shutil.which('swipl'), reason='Actual SWI-Prolog required')

@pytest.fixture
def capture(monkeypatch):
    calls = []
    def inspect(rules, facts, resolver, sources):
        for i, rule in enumerate(rules):
            _compile_rule(rule, facts, resolver, sources, {}, f'r_{i}')
        calls.append(deepcopy(facts))
        return s._empty_component()
    monkeypatch.setattr(s, 'evaluate_verified_tree', inspect)
    return calls


def toefl(score=None, **other):
    return {'certificate': 'TOEFL iBT', 'test_date': '2025-08-01', 'score': score,
            'listening': 25, 'reading': 24, 'writing': 23, 'speaking': 22, **other}

@pytest.mark.parametrize('score,expected,conflict,derived', [(None,94,False,True),('',94,False,True),(94,94,False,False),(95,None,True,False),('bad',None,True,False),(121,None,True,False)])
def test_toefl_same_report_operands(capture, score, expected, conflict, derived):
    p = {'degree_level':'phd', 'language_certificates':[toefl(score)]}; before=deepcopy(p)
    out = s.evaluate_academic_readiness('griffith_guiprs', p, '6001')
    assert capture[0]['language_report_1_score'] == expected
    assert bool(out.get('language_report_conflicts')) is conflict
    assert bool(out.get('derived_language_facts')) is derived
    if conflict:
        assert all(value is None for value in capture[0].values())
    assert out['overall_admission_eligibility']=='unknown' and not out['scholarship_verdict_changed'] and p==before


def test_no_sum_across_reports_or_new_scale(capture):
    p={'degree_level':'phd','language_certificates':[toefl(writing=None),toefl(listening=None)]}
    out=s.evaluate_academic_readiness('griffith_guiprs',p,'6001')
    assert all(capture[0][f'language_report_{i}_score'] is None for i in (1,2))
    p['language_certificates']=[toefl(test_date='2026-01-21',listening=4,reading=4,writing=4,speaking=4)]
    s.evaluate_academic_readiness('griffith_guiprs',p,'6001')
    assert capture[-1]['language_report_1_score'] is None
    assert not out.get('derived_language_facts')


def secondary():
    return {'degree_level':'bachelor','academic_history':[{'degree_level':'high_school','status':'completed','completion_date':'2026-06-01','award_country':'Vietnam','secondary_qualification':'vietnam_diploma','vn_grade12_all_average':8.5}], 'programme_contexts':{'monash_c2001':{'commencement_date':'2027-03-01'}}}


def test_saved_context_and_unambiguous_diploma_reused(capture):
    p=secondary(); before=deepcopy(p)
    out=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001')
    assert out['derived_secondary_entry_route']=='vietnam'
    assert any(c.get('secondary_entry_score')==8.5 for c in capture)
    assert p==before
    capture.clear()
    s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001',{})
    assert not any(c.get('secondary_entry_score')==8.5 for c in capture)
    # A different course cannot use the stored commencement context.
    capture.clear(); s.evaluate_academic_readiness(s.DEAKIN,p,'deakin_cs')
    assert not any(c.get('secondary_entry_score') is not None for c in capture)

@pytest.mark.parametrize('change',['two_diplomas','alternative_test','wrong_country','unsupported'])
def test_ambiguous_secondary_never_picks_a_route(change):
    p=secondary(); routes=s.SECONDARY_ENTRY['monash_c2001'][3]
    if change=='two_diplomas': p['academic_history']*=2
    if change=='alternative_test': p['academic_tests']=[{'exam':'SAT'}]
    if change=='wrong_country': p['academic_history'][0]['award_country']='Australia'
    if change=='unsupported': p['academic_history'][0]['secondary_qualification']='other'
    assert s.declared_secondary_route(p,routes) is None


def test_route_source_gate(capture,monkeypatch):
    sources=s.get_verified_sources(); source=s.SECONDARY_ENTRY['monash_c2001'][1]
    monkeypatch.setattr(s,'get_verified_sources',lambda:[r for r in sources if r['id']!=source])
    out=s.evaluate_academic_readiness(s.MONASH,secondary(),'monash_c2001')
    assert 'derived_secondary_entry_route' not in out
    assert not any(c.get('secondary_entry_score') is not None for c in capture)

@pytest.mark.parametrize('nationality,manual,expected',[('Australia',None,True),('NZ',True,True),('AU',False,None),('Vietnam',None,None),('Vietnam',False,False),('Australia','yes',None)])
def test_primary_citizenship_is_only_positive_fact(nationality,manual,expected):
    field='has_griffith_vc_au_nz_citizenship'
    rule={'field':field,'operator':'equals','expected':False,'source_ids':['src_griffith_vice_chancellor_international']}
    p={'nationality':nationality,'institutional_claims':{'griffith':{field:manual}}}
    assert get_actual_value(p,rule) is expected
    assert get_actual_value(p,{**rule,'source_ids':['unrelated']}) is None


def test_followup_exact_report_and_maastricht_namespace():
    p={'language_certificates':[{'certificate':'TOEFL iBT','score':'90'}]}
    assert _supplied_input_for_rule(p,{'field':'language_certificates','certificate':'TOEFL iBT'})
    assert not _supplied_input_for_rule(p,{'field':'language_certificates','certificate':'IELTS Academic'})
    field='has_maastricht_2027_met_specific_programme_admission_requirements'
    rule={'field':field,'source_ids':['src_maastricht_nl_high_potential_scholarship']}
    assert _supplied_input_for_rule({'institutional_claims':{'maastricht_2027':{field:'yes'}}},rule)
    assert not _supplied_input_for_rule({'institutional_claims':{'bristol':{field:'yes'}}},rule)
    assert not _supplied_input_for_rule({'institutional_claims':{'maastricht_2027':{field:True}}},{**rule,'source_ids':['unrelated']})


def test_review_metadata_never_promotes_admission():
    r=s.programme_entry_review({'academic_entry_component':{'reasoning_engine':'swi_prolog','status':'violated'}, 'reviewed_english_pathways':{'reasoning_engine':'swi_prolog','status':'unknown'}, 'subject_prerequisite_component':{'reasoning_engine':'not_evaluated','status':'unknown'}})
    assert r['unmet_components']==['academic_entry_component'] and r['unknown_components']==['reviewed_english_pathways'] and r['full_admission_status']=='unknown'

@REAL
def test_real_toefl_derived_and_conflict():
    for score, expected in [(None,'satisfied'),(95,'unknown')]:
        out=s.evaluate_academic_readiness('griffith_guiprs',{'degree_level':'phd','language_certificates':[toefl(score)]},'6001')
        assert out['language_score_component']['reasoning_engine']=='swi_prolog'
        assert out['language_score_component']['status']==expected
        assert out['overall_admission_eligibility']=='unknown'

@REAL
def test_real_secondary_whatif_matches_direct_readiness():
    p=secondary(); q=deepcopy(p); q['academic_history'][0]['vn_grade12_all_average']=7
    direct=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001')
    row=next(r for r in s.compare_programme_language(p,q) if r['course_code']=='monash_c2001')
    pair=row['reviewed_component_comparisons']['academic_entry_component']
    assert pair['baseline']==direct['academic_entry_component']
    assert pair['baseline']['status']=='satisfied' and pair['scenario']['status']=='violated'
    assert row['scenario_entry_review']['full_admission_status']=='unknown'

@pytest.mark.parametrize('p,expected', [({'target_degree_level':'bachelor'},'bachelor'),({'degree_level':'bachelor','target_degree_level':'bachelor'},'bachelor'),({'degree_level':'bachelor','target_degree_level':'phd'},None),({'degree_level':'bachelor','target_degree_level':False},None)])
def test_degree_alias_shared_by_eligibility_and_readiness(p,expected,capture):
    assert get_actual_value(p,{'field':'degree_level'})==expected
    out=s.evaluate_academic_readiness(s.MONASH,p,'monash_c2001')
    assert ('programme_code' in out)==(expected=='bachelor')
