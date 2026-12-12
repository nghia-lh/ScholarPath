"""Reuse the Prolog-derived academic and language components; no new inputs."""
import shutil
import pytest
from backend.app import research_it_2027_initial_release as au
from backend.app.research_official_funding_reference import official_research_application_award_terms


def profile(**changes):
    return {**dict(degree_level='phd', research_entry_cycle='2027',
        selected_verified_programme_id=au.POLICIES[au.MONASH]['programme_id'],
        research_study_mode='full_time', research_campus='Clayton',
        is_international_student=True, is_currently_enrolled_research=False, is_deferred_research=False,
        monash_prior_degree_type='bachelor', monash_prior_degree_years=4,
        monash_prior_relevant_discipline=True, monash_prior_research_project=True,
        monash_prior_honours_equivalence='H2A', monash_grc_equivalence_confirmed=False,
        monash_proposed_commencement_date='2027-07-01',monash_application_submitted_date='2027-02-01', language_certificates=[{
            'certificate':'IELTS Academic', 'score':'7', 'reading':'6', 'listening':'6', 'speaking':'6',
            'writing':'6', 'test_date':'2026-07-01', 'test_centre':'official_centre'}]), **changes}


@pytest.mark.parametrize('engine,academic,english,expected', [
    ('swi_prolog','satisfied',True,('satisfied',True)),
    ('swi_prolog','violated',None,('violated',None)),
    ('swi_prolog','unknown',False,(None,False)),
    ('python','satisfied','true',(None,None)),
])
def test_compose_existing_facts_without_python_verdict(engine,academic,english,expected,monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert rules[0]['operator']=='all'
        leaves=rules[0]['rules']
        assert [resolver(facts,r) for r in leaves]==list(expected)
        assert [r['expected'] for r in leaves]==['satisfied',True]
        assert sources=={au.MONASH_ACADEMIC_SOURCE_ID,au.POLICIES[au.MONASH]['source_id']}
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    result=au._evaluate_monash_declared_minimum({'reasoning_engine':engine,'status':academic},english)
    assert result['status']=='unknown'
    assert result['overall_admission_eligibility']==result['overall_scholarship_eligibility']=='unknown'


def test_verified_current_stipend_procedure_terms_are_not_eligibility_rules():
    out=official_research_application_award_terms(au.MONASH)
    ref=out['selection_procedure_reference']
    assert ref['procedure_version']=='3.1' and ref['amendment_effective']=='2026-05-28'
    assert ref['stipend_duration_reference']['phd_eft_years']==3.5
    assert ref['stipend_duration_reference']['research_master_eft_years']==2
    assert ref['stipend_duration_reference']['prior_study_reduces_duration'] is True
    assert ref['concurrent_stipends_permitted'] is True
    assert out['eligibility_result']=='not_evaluated_here' and out['award_received']=='not_determined'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('changes,expected',[
    ({},'satisfied'),
    ({'monash_prior_honours_equivalence':'H2B_65_plus'},'violated'),
    ({'monash_prior_honours_equivalence':None},'unknown'),
    ({'language_certificates':[]},'unknown'),
    ({'language_certificates':[], 'meets_monash_mgs_english_proficiency':False},'violated'),
    ({'meets_monash_mgs_english_proficiency':False},'unknown'),
    ({'language_certificates':[], 'meets_monash_mgs_english_proficiency':True},'satisfied'),
    ({'language_certificates':[], 'monash_elp_prior_study_route':'monash_qualification',
      'monash_elp_prior_study_completed':True,'monash_elp_prior_study_english':True,
      'monash_elp_prior_study_fte_years':'2','monash_elp_prior_study_completed_date':'2025-02-01',
      'monash_application_submitted_date':'2027-02-01'},'unknown'),
    ({'degree_level':'research_master','selected_verified_programme_id':au.MASTER_ROUTES[au.MONASH]['programme_id'],
      'research_campus':'Australia','is_monash_mgs_research_at_australian_campus':True,
      'monash_prior_honours_equivalence':'H2B_65_plus'},'satisfied'),
])
def test_combined_actual_profile(changes,expected):
    out=au.evaluate_research_it_bounded_initial(au.MONASH,profile(**changes))
    result=out['declared_minimum_preview']
    assert result['reasoning_engine']=='swi_prolog' and result['status']==expected
    assert out['catalog_wide_release'] is False
    assert out['overall_catalog_scholarship_eligibility']=='unknown'
