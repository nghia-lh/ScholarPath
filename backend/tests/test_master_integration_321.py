"""Batch 321: scope-safe readiness and core fail-closed regression."""
import shutil
import pytest
from backend.app import profile_evaluator as pe, scholarship_academic_readiness as ar
from backend.app.main import health
from backend.app.prolog_bridge import evaluate_requirements

@pytest.mark.parametrize('raw,expected', [('4','4.0'),('4.0','4.0'),(4,'4.0'),('10','10.0'),('100.0','100'),(100,'100'),(True,None),('bad',None),(7,None),(None,None),(float('nan'),None)])
def test_maastricht_same_scale_guard(raw, expected):
    assert pe.get_actual_value({'gpa_scale':raw},{'field':'gpa_scale'}) == expected


def component(status, engine='swi_prolog'):
    return {'status':status, 'reasoning_engine':engine}


def test_partial_readiness_keeps_most_complete_prolog_paths():
    result = ar.programme_entry_review({
        'academic_entry_component':component('unknown'),
        'language_score_component':component('violated'),
        'standard_dated_score_component':component('violated'),
        'reviewed_english_pathways':component('satisfied'),
        'research_qualification_component':component('violated'),
        'research_standard_pathways':component('satisfied'),
    })
    assert result['unmet_components']==[]
    assert result['unknown_components']==['academic_entry_component']
    assert result['component_statuses']['reviewed_english_pathways']=='satisfied'
    assert result['component_statuses']['research_standard_pathways']=='satisfied'
    assert result['full_admission_status']=='unknown'


def test_partial_readiness_includes_unmet_grade_and_score_when_no_combined_path():
    result = ar.programme_entry_review({
        'reviewed_english_pathways':component('unknown','not_evaluated'),
        'language_score_component':component('violated'),
        'research_qualification_component':component('unknown'),
    })
    assert result['unmet_components']==['language_score_component']
    assert result['unknown_components']==['research_qualification_component']
    assert result['full_admission_status']=='unknown'


def test_health_separates_demo_from_verified_catalog():
    result=health()
    assert result['data']=='mixed_catalogs'
    assert result['verified_catalog']=='/api/verified/scholarships'
    assert result['synthetic_demo_catalog']=='/api/catalog'
    assert result['evidence_reverified_by_health'] is False


@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
@pytest.mark.parametrize('count,values,expected', [
    (3,[True,True],'unknown'), (3,[False,False],'unknown'),
    (2,[True,True],'eligible'), (2,[True,False],'ineligible'),
    (2,[True,None],'unknown'), (1,[True,None],'eligible'),
    (1,[False,False],'ineligible'), (1,[],'unknown'),
])
def test_at_least_invalid_cardinality_and_valid_cases(count, values, expected):
    items=[{'kind':'equals','field':f'fact_{i}','value':True} for i in range(len(values))]
    reply=evaluate_requirements([{'id':'cardinality','expr':{'kind':'at_least','count':count,'items':items}}],{f'fact_{i}':v for i,v in enumerate(values)})
    assert reply['reasoning_engine']=='swi_prolog'
    assert reply['status']==expected


@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
def test_same_scale_maastricht_guard_and_threshold_are_evaluated_by_prolog():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    sid=pe.MAASTRICHT_2027_SOURCE
    rules=[{'operator':'all','rules':[
        {'field':'gpa_scale','operator':'equals','expected':'4.0','verified':True,'source_ids':[sid]},
        {'field':'gpa','operator':'minimum','expected':3.0,'scale':'4.0','verified':True,'source_ids':[sid]},
    ]}]
    for scale in ('4', '4.0', 4):
        for gpa,expected in ((3.0,'satisfied'),(2.9,'violated')):
            out=evaluate_verified_tree(rules,{'gpa':gpa,'gpa_scale':scale},pe.get_actual_value,{sid})
            assert out['reasoning_engine']=='swi_prolog'
            assert out['status']==expected


GUPRS_SAME_DEGREE = {'field':'has_guprs_2027_no_same_or_higher_degree_conflict','operator':'equals','expected':True,'verified':True,'source_ids':['src_griffith_guprs']}

@pytest.mark.parametrize('target,record,claim,expected', [
    ('phd',{'degree_level':'phd','status':'completed'},None,False),
    ('phd',{'degree_level':'phd','status':'completed'},False,False),
    ('phd',{'degree_level':'phd','status':'completed'},True,None),
    ('phd',{'degree_level':'phd','status':'completed'},1,None),
    ('phd',{'degree_level':'phd','status':'in_progress'},None,None),
    ('phd',{'degree_level':'master','status':'completed'},None,None),
    ('research_master',{'degree_level':'phd','status':'completed'},None,None),
])
def test_guprs_reuses_completed_doctorate_without_inferring_absence(target,record,claim,expected):
    p={'degree_level':target,'academic_history':[record],'institutional_claims':{'griffith_guprs':{GUPRS_SAME_DEGREE['field']:claim}}}
    assert pe.get_actual_value(p,GUPRS_SAME_DEGREE) is expected
    assert pe.get_actual_value(p,{**GUPRS_SAME_DEGREE,'source_ids':['src_griffith_guiprs']}) is None


@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
def test_guprs_prior_doctorate_reuses_existing_prolog_or():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.verified_catalog import get_verified_scholarships
    award=next(a for a in get_verified_scholarships() if a['id']=='griffith_guprs')
    group=next(g for g in award['eligibility_rules'] if g.get('operator')=='any' and any(r.get('field')==GUPRS_SAME_DEGREE['field'] for r in g['rules']))
    for target,claim,expected in [('phd',None,'violated'),('phd',True,'unknown'),('research_master',None,'satisfied')]:
        profile={'degree_level':target,'academic_history':[{'degree_level':'phd','status':'completed'}], 'institutional_claims':{'griffith_guprs':{GUPRS_SAME_DEGREE['field']:claim}}}
        result=evaluate_verified_tree([group],profile,pe.get_actual_value,{'src_griffith_guprs'})
        assert result['reasoning_engine']=='swi_prolog'
        assert result['status']==expected
