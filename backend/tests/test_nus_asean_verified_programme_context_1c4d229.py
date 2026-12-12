"""NUS ASEAN IT research programme context: evidence facts only, SWI-Prolog verdicts."""
import copy
import json
import shutil
from pathlib import Path

import pytest

from backend.app.nus_asean_programme_context import resolve_nus_asean_programme_fact
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'nus_asean_research_scholarship'
CS = 'nus_computing_phd_computer_science_2026_27'
IS = 'nus_computing_phd_information_systems_2026_27'


def data():
    read=lambda f:json.loads((ROOT/f).read_text(encoding='utf-8'))
    return read('data/verified/scholarships.json'), read('data/verified/programs.json'), read('data/verified/sources.json'), read('reports/requirement_reviews.json')


@pytest.mark.parametrize('programme_id', [CS, IS])
def test_existing_official_computing_programme_provides_nus_research_fact(programme_id):
    _, programmes, sources, _ = data()
    raw={'degree_level':'phd','nationality':'Vietnam','selected_verified_programme_id':programme_id}
    facts, context=resolve_nus_asean_programme_fact(raw,programmes,sources)
    assert facts['is_nus_asean_research_degree_at_nus'] is True
    assert context['study_at_nus_fact_supplied'] is True
    assert context['source_id'].startswith('src_nus_computing_phd_')
    assert context['overall_scholarship_eligibility']=='unknown'
    assert 'is_nus_asean_research_degree_at_nus' not in raw


@pytest.mark.parametrize('selected', ['fake_phd','melbourne_master_information_technology_2027',''])
def test_unverified_selection_cannot_borrow_manual_true_claim(selected):
    _, programmes, sources, _ = data()
    facts, context=resolve_nus_asean_programme_fact({
        'selected_verified_programme_id':selected,
        'is_nus_asean_research_degree_at_nus':True,
    }, programmes, sources)
    assert facts['is_nus_asean_research_degree_at_nus'] is None
    assert context['study_at_nus_fact_supplied'] is False


def test_tampered_catalogue_or_source_fails_closed():
    _, programmes, sources, _ = data()
    for field, value in [('university','Elsewhere'), ('study_mode','part_time'),
                         ('degree_level','master'), ('verification',{'source_id':'untrusted'})]:
        altered=copy.deepcopy(programmes)
        next(p for p in altered if p['id']==CS)[field]=value
        facts,ctx=resolve_nus_asean_programme_fact({'selected_verified_programme_id':CS},altered,sources)
        assert facts.get('is_nus_asean_research_degree_at_nus') is None
        assert ctx['study_at_nus_fact_supplied'] is False
    altered_sources=copy.deepcopy(sources)
    next(s for s in altered_sources if s['id']=='src_nus_computing_phd_cs_2026')['url']='https://example.invalid'
    facts,ctx=resolve_nus_asean_programme_fact({'selected_verified_programme_id':CS},programmes,altered_sources)
    assert facts.get('is_nus_asean_research_degree_at_nus') is None
    assert ctx['study_at_nus_fact_supplied'] is False


def test_contradictory_self_report_not_overridden():
    _, programmes, sources, _=data()
    facts,ctx=resolve_nus_asean_programme_fact({'selected_verified_programme_id':CS,'is_nus_asean_research_degree_at_nus':False},programmes,sources)
    assert facts['is_nus_asean_research_degree_at_nus'] is None
    assert ctx['status']=='conflicting_profile_claim'


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Real SWI-Prolog required')
@pytest.mark.parametrize('programme_id,expected', [(CS,'satisfied'),(IS,'satisfied'),('invalid','unknown')])
def test_prolog_evaluates_existing_programme_and_never_releases_scholarship(programme_id,expected):
    awards,_,sources,reviews=data()
    profile={
        'degree_level':'phd','nationality':'Vietnam',
        'has_nus_asean_official_upper_honours_or_equivalent':True,
        'selected_verified_programme_id':programme_id,
    }
    output=preview_staged_requirements(awards,sources,reviews,SID,profile)
    assert output['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert output['staged_requirements_result']['status']==expected
    assert output['overall_scholarship_eligibility']=='unknown'
    assert output['eligibility_automation_activated'] is False
    assert output['nus_asean_programme_context']['study_at_nus_fact_supplied']==(programme_id!='invalid')
    assert output['nus_asean_policy_stages']['award_guaranteed'] is False
