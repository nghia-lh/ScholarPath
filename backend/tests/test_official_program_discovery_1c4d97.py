"""2027 source-backed program discovery, strict admission and funding safety."""
from __future__ import annotations

import pytest

from backend.app.verified_catalog import (
    get_verified_programs, get_verified_scholarships, get_verified_sources,
    search_verified_programs, source_ids_for_target,
)
from backend.app.scholarship_matching import find_program_scholarships, get_program_funding_coverage
from backend.app.verified_evaluation_service import evaluate_documented_target

IDS = {'bristol_msc_computer_science_conversion_2027',
       'melbourne_master_information_technology_2027'}


def test_all_real_programs_have_unique_ids_and_cited_sources():
    programs = get_verified_programs()
    sources = {s['id']: s for s in get_verified_sources()}
    assert len(programs) >= 3
    assert len({p['id'] for p in programs}) == len(programs)
    for p in programs:
        for sid in source_ids_for_target(p):
            assert sid in sources
            assert sources[sid]['url'].startswith('https://')
    assert IDS <= {p['id'] for p in programs}


@pytest.mark.parametrize('term,expected',[
    ('Conversion','bristol_msc_computer_science_conversion_2027'),
    ('Bristol','bristol_msc_computer_science_conversion_2027'),
    ('Information Technology','melbourne_master_information_technology_2027'),
    ('Melbourne','melbourne_master_information_technology_2027'),
    ('machine_learning','tuebingen_msc_machine_learning'),
])
def test_program_search_query(term,expected):
    assert expected in {p['id'] for p in search_verified_programs(q=term)}


def test_search_filter_country_degree_field_combined_and_exact():
    ids = {p['id'] for p in search_verified_programs(
        countries='Australia', degree_level='master',field='computer_science',q='Melbourne')}
    assert ids == {'melbourne_master_information_technology_2027'}
    assert search_verified_programs(countries='Japan',q='Melbourne') == []
    assert search_verified_programs(q='unrelated impossible query') == []


def test_2027_sources_keep_partial_admission_unreleased_and_no_fabricated_rules():
    for p in get_verified_programs():
        if p['id'] not in IDS: continue
        v=p['verification']
        assert v['requirements_complete'] is False
        assert v['eligibility_automation_ready'] is False
        assert not p['eligibility_rules']
        assert v['automation_blockers']
        assert p['funding']['scholarship_award_confirmed'] is False
        result=evaluate_documented_target(p, {'ielts':9.0},'admission')
        assert result['status']=='unknown'
        assert result['evaluation_performed'] is False
        assert result['reasoning_engine']=='not_evaluated'


def test_program_funding_relationships_never_claim_unverified_matches():
    assert len(get_verified_scholarships()) == 54
    for pid in IDS:
        coverage=get_program_funding_coverage(pid)
        assert coverage['total_evaluated']==54
        assert coverage['verified_matches']==0
        assert coverage['needs_verification']==54
        preliminary=find_program_scholarships(pid)
        assert preliminary['eligibility_evaluated'] is False
        assert all(x['match_status']=='potential_unverified' for x in preliminary['candidates'])


def test_api_query_param_is_wired_without_prolog():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client=TestClient(app)
    response=client.get('/api/verified/programs',params={'q':'Bristol','countries':'United Kingdom'})
    assert response.status_code==200
    body=response.json()
    assert body['total']==1
    assert body['programs'][0]['id']=='bristol_msc_computer_science_conversion_2027'
    assert body['programs'][0]['verification']['eligibility_automation_ready'] is False
