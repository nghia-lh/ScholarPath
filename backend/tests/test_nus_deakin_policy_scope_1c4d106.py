"""Source-reviewed mandatory citizenship and Deakin exact-course evidence.

No Python evaluation of scholarship eligibility; SWI-Prolog remains authoritative.
"""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.scholarship_followup_service import SPECIALIZED_FIELDS
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
NUS = 'nus_science_technology_undergraduate'
SOURCE = 'src_nus_science_technology_undergraduate'
DEAKIN = 'src_deakin_international_20_merit'


def review():
    return json.loads((ROOT / 'reports/requirement_reviews.json').read_text())


def test_asian_citizenship_is_a_separate_mandatory_fact_with_correct_source():
    r = review()
    rules = [x for x in r[NUS]['requirements'] if x.get('field') == 'is_nus_scitech_asian_citizen']
    assert len(rules) == 1
    rule = rules[0]
    assert rule['expected'] is True and rule['operator'] == 'equals'
    assert rule['kind'] == 'mandatory' and rule['source_ids'] == [SOURCE]
    assert rule['evidence_reviewed'] and rule['evidence_excerpt']
    assert 'is_nus_scitech_asian_citizen' in SPECIALIZED_FIELDS
    validate_rule({**rule, 'verified': True})
    for value in (None, 'yes', 1, 0, [], {}):
        assert get_actual_value({'is_nus_scitech_asian_citizen': value}, rule) is None
    assert get_actual_value({'nationality': 'United States'}, rule) is None
    assert get_actual_value({'nationality': 'United States', 'is_nus_scitech_asian_citizen': False}, rule) is False
    assert get_actual_value({'is_nus_scitech_asian_citizen': True}, rule) is True
    assert get_actual_value({'is_nus_scitech_asian_citizen': False}, rule) is False
    assert get_actual_value({'is_nus_scitech_asian_citizen': True}, {**rule, 'source_ids': ['src_nus_asean_undergraduate']}) is None
    with pytest.raises(ValueError):
        validate_rule({**rule, 'source_ids': ['src_nus_asean_undergraduate'], 'verified': True})


def test_deakin_listed_course_codes_are_exclusion_facts_not_general_approval():
    rule = next(x['rule'] for x in review()['deakin_international_20_merit']['requirements'] if x.get('operator') == 'not' and x['rule'].get('field') == 'is_deakin_excluded_health_programme')
    validate_rule({**rule, 'verified': True})

    def value(code, assertion=None):
        claims = {'deakin_programme_code': code}
        if assertion is not None:
            claims['is_deakin_excluded_health_programme'] = assertion
        return get_actual_value({'institutional_claims': {'deakin_20_merit': claims}}, rule)

    for code in ('H309','h309','H911','D302','H765'):
        assert value(code) is True
    assert value('H309', False) is None  # conflicting declared fact
    assert value('H309', True) is True
    for code in ('', 'Z999', 'H999', None, 309):
        assert value(code) is None  # not in exclusion list != automatic approval
    assert value('Z999', False) is False  # explicit self-report remains a fact, Prolog evaluates
    assert get_actual_value({'institutional_claims': {'deakin_20_merit': {'deakin_programme_code':'H309'}}},
                            {**rule, 'source_ids': ['src_deakin_international_excellence']}) is None


def test_frontend_collects_both_facts_and_release_is_still_locked():
    app = (ROOT / 'frontend/src/App.tsx').read_text()
    assert 'profile.nus_scitech_asian_citizen === "" ? null' in app
    assert 'deakin_programme_code: profile.deakin_programme_code.trim() || null' in app
    r = review()
    assert all(not data['automated_eligibility_allowed'] for sid,data in r.items() if sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert len(r) == 54


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('asian,expected', [(True,'satisfied'),(False,'violated'),(None,'unknown')])
def test_real_prolog_nus_asian_citizenship(asian, expected):
    read = lambda x: json.loads((ROOT / x).read_text())
    awards = read('data/verified/scholarships.json')
    sources = read('data/verified/sources.json')
    r = review()
    profile = {'nationality':'Vietnam','degree_level':'bachelor','is_full_time_study':True,
               'is_transfer_applicant':False,'is_applying_to_nus_undergraduate_admission':True,
               'nus_scitech_programme_name':'Computer Science',
               'is_nus_scitech_asian_citizen':asian}
    result = preview_staged_requirements(awards,sources,r,NUS,profile)
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['staged_requirements_result']['status']==expected
    assert result['overall_scholarship_eligibility']=='unknown'
