"""Batch 222: discovery fit is Prolog-owned and distinct from eligibility."""
from __future__ import annotations
import shutil
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from backend.app import programme_field_fit as fit
from backend.app.main import app


@pytest.mark.parametrize('pid,target', [
    ('tuebingen_msc_machine_learning', 'machine_learning'),
    ('bristol_msc_computer_science_conversion_2027', 'computer_science'),
    ('melbourne_master_information_technology_2027', 'information_technology'),
])
def test_verified_direct_fields_only_prolog(pid, target):
    output = fit.assess_programme_field_fit(pid, target)
    assert output['admission_eligibility'] == 'not_evaluated'
    assert output['scholarship_eligibility'] == 'not_evaluated'
    assert output['funding_award'] == 'not_evaluated'
    if shutil.which('swipl'):
        assert output['programme_fit'] == 'direct_match'
        assert output['reasoning_engine'] == 'swi_prolog'
    else:
        assert output['programme_fit'] == 'unknown'
        assert output['reasoning_engine'] == 'unavailable'


def test_unreviewed_interdisciplinary_area_does_not_get_inferred():
    output = fit.assess_programme_field_fit('bristol_msc_computer_science_conversion_2027', 'artificial_intelligence')
    assert output['programme_fit'] == 'unknown'
    assert output['interdisciplinary_field_source_reviewed'] is False


def test_untrusted_profile_cannot_inject_programme_fields():
    for input_value in ('clinical_medicine', 'medical_ai', '', 'PUBLIC HEALTH'):
        with pytest.raises(fit.ProgrammeFitInputError):
            fit.assess_programme_field_fit('tuebingen_msc_machine_learning', input_value)
    with pytest.raises(fit.ProgrammeFitInputError):
        fit.assess_programme_field_fit('unlisted_public_health_course', 'artificial_intelligence')


def test_unreviewed_research_areas_are_not_cross_matches():
    source = {'official': {'source_type': 'official_university_website',
                           'status': 'official_source_reviewed', 'country': 'Australia',
                           'url': 'https://university.example/research'}}
    programme = {'id': 'test_programme', 'country': 'Australia',
                 'verified_interdisciplinary_fields': [
                     {'field': 'artificial_intelligence', 'source_id': 'official',
                      'reviewed_for_programme_cycle': False},
                     {'field': 'data_science', 'source_id': 'unverified',
                      'reviewed_for_programme_cycle': True},
                 ]}
    assert fit._verified_interdisciplinary_fields(programme, source, {'official'}) == []
    programme['verified_interdisciplinary_fields'] = [
        {'field': 'artificial_intelligence', 'source_id': 'official',
         'reviewed_for_programme_cycle': True, 'programme_id': 'test_programme',
         'source_url': 'https://university.example/research',
         'evidence_excerpt': 'Reviewed computing research direction'},
    ]
    assert fit._verified_interdisciplinary_fields(programme, source, {'official'}) == ['artificial_intelligence']


def test_absence_of_prolog_never_falls_back_to_python(monkeypatch):
    monkeypatch.setattr(fit.shutil, 'which', lambda _: None)
    result = fit.assess_programme_field_fit('tuebingen_msc_machine_learning', 'machine_learning')
    assert result['programme_fit'] == 'unknown'
    assert result['reasoning_engine'] == 'unavailable'


def test_new_route_is_non_eligibility_and_validates_inputs():
    client = TestClient(app)
    ok = client.post('/api/verified/programme-field-fit', json={
        'programme_id': 'tuebingen_msc_machine_learning',
        'target_field': 'machine_learning',
    })
    assert ok.status_code == 200
    assert ok.json()['scholarship_eligibility'] == 'not_evaluated'
    assert client.post('/api/verified/programme-field-fit', json={
        'programme_id': 'fake', 'target_field': 'machine_learning',
    }).status_code == 422


@pytest.mark.skipif(not shutil.which('swipl'), reason='Requires Mac SWI-Prolog')
@pytest.mark.parametrize('target,direct,cross,exhaustive,expected', [
    ('artificial_intelligence', ['computer_science'], ['artificial_intelligence'], False, 'interdisciplinary_match'),
    ('artificial_intelligence', ['artificial_intelligence'], ['artificial_intelligence'], False, 'direct_match'),
    ('artificial_intelligence', ['computer_science'], [], False, 'unknown'),
    ('artificial_intelligence', ['computer_science'], [], True, 'not_matched'),
    ('artificial_intelligence', [], [], False, 'unknown'),
    ('artificial_intelligence', ['unknown'], [], True, 'unknown'),
])
def test_prolog_four_way_truth_table(target,direct,cross,exhaustive,expected):
    assert fit._prolog_fit(target,direct,cross,exhaustive) == expected
