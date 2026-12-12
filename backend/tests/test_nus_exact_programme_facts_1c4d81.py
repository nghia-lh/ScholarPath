"""NUS provider-listed exact programmes furnish facts, not eligibility decisions.

The policy listing says 'includes' for faculties, so absence from the
confirmed subset is UNKNOWN, never an automatic programme rejection.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_all
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'src_nus_science_technology_undergraduate'
SID = 'nus_science_technology_undergraduate'
SCHOOL_RULE = {'field':'nus_undergraduate_school', 'operator':'one_of',
               'expected':['Computing','Engineering','Science'],
               'verified':True, 'source_ids':[SOURCE]}
EXCLUDED_RULE = {'field':'is_nus_scitech_excluded_programme','operator':'equals',
                 'expected':True,'verified':True,'source_ids':[SOURCE]}


def _catalog():
    read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))
    return read('data/verified/scholarships.json'),read('data/verified/sources.json'),read('reports/requirement_reviews.json')


@pytest.mark.parametrize('programme,school,excluded', [
    ('Computer Science','Computing',False),
    ('Artificial Intelligence','Computing',False),
    ('Computer Engineering','Engineering',False),
    ('Robotics & Machine Intelligence','Engineering',False),
    ('Data Science and Analytics','Science',False),
    ('Pharmaceutical Science','Science',False),
    ('Pharmacy','Science',True),
    ('Environmental Studies','Science',True),
    ('Infrastructure and Project Management','Engineering',True),
])
def test_explicit_nus_programme_gives_source_scoped_facts(programme,school,excluded):
    profile={'nus_scitech_programme_name':programme}
    assert get_actual_value(profile,SCHOOL_RULE)==school
    assert get_actual_value(profile,EXCLUDED_RULE) is excluded


def test_missing_unlisted_and_generic_programmes_are_unknown():
    for profile in ({}, {'field':'Computer Science'},
                    {'nus_scitech_programme_name':'computer science'},
                    {'nus_scitech_programme_name':'AI'},
                    {'nus_scitech_programme_name':'Some other NUS programme'},
                    {'nus_scitech_programme_name':123}):
        assert get_actual_value(profile,SCHOOL_RULE) is None
        assert get_actual_value(profile,EXCLUDED_RULE) is None


def test_conflicts_are_unknown_not_overwritten():
    profile={'nus_scitech_programme_name':'Pharmacy',
             'nus_undergraduate_school':'Computing',
             'is_nus_scitech_excluded_programme':False}
    assert get_actual_value(profile,SCHOOL_RULE) is None
    assert get_actual_value(profile,EXCLUDED_RULE) is None
    profile={'nus_scitech_programme_name':'Pharmaceutical Science',
             'nus_undergraduate_school':'Science',
             'is_nus_scitech_excluded_programme':True}
    assert get_actual_value(profile,SCHOOL_RULE)=='Science'
    assert get_actual_value(profile,EXCLUDED_RULE) is None


def test_same_field_on_other_scholarship_cannot_inherit_nus_mapping():
    profile={'nus_scitech_programme_name':'Computer Science'}
    for scope in (['src_nus_asean_undergraduate'], [], ['invalid'], [SOURCE,'other']):
        rule={**SCHOOL_RULE, 'source_ids':scope}
        assert get_actual_value(profile,rule) is None
        rule={**EXCLUDED_RULE, 'source_ids':scope}
        assert get_actual_value(profile,rule) is None


def test_every_scholarship_keeps_its_source_scope_and_release_closed():
    awards,sources,reviews=_catalog()
    assert len(awards)==len(reviews)==54
    for award in awards:
        sid=award['id']
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        claims=reviews[sid]['requirements']
        if sid != SID:
            assert not any(n.get('field') in ('nus_undergraduate_school','is_nus_scitech_excluded_programme')
                           for n in claims)
    assert not any(s['eligibility_automation_activated']
                   for s in normalize_all(awards,sources,reviews)['scholarships'])
    validate_rule(SCHOOL_RULE)
    validate_rule(EXCLUDED_RULE)


@pytest.mark.skipif(shutil.which('swipl') is None,reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('programme,expected', [
    ('Computer Science','satisfied'),
    ('Pharmaceutical Science','satisfied'),
    ('Pharmacy','violated'),
    ('Some other NUS programme','unknown'),
])
def test_real_prolog_whole_staged_tree_with_named_programme(programme,expected):
    awards,sources,reviews=_catalog()
    profile={'nationality':'Vietnam', 'degree_level':'bachelor', 'is_nus_scitech_asian_citizen':True,
             'is_transfer_applicant':False,'is_full_time_study':True,
             'is_applying_to_nus_undergraduate_admission':True,
             'nus_scitech_programme_name':programme}
    out=preview_staged_requirements(awards,sources,reviews,SID,profile)
    assert out['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert out['staged_requirements_result']['status']==expected
    assert out['overall_scholarship_eligibility']=='unknown'
    assert not out['eligibility_automation_activated']


def test_frontend_passes_optional_programme_without_replacing_common_field():
    app=(ROOT / 'frontend/src/App.tsx').read_text(encoding='utf-8')
    assert 'profile.nus_scitech_programme_name.trim() || null' in app
    assert 'scholarship.id === "nus_science_technology_undergraduate"' in app
    assert 'profile.target_degree_level === "bachelor"' in app
    assert 'onChange={(event) =>' in app
    assert 'Scholarship' in app
