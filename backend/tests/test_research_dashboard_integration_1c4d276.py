"""Batch 276: exact profile inputs for the separate NUS admission preview."""
import shutil

import pytest

from backend.app import verified_catalog
from backend.app import nus_computing_admission_preview as module

PROGRAMME = 'nus_computing_phd_computer_science_2026_27'
BASE = dict(selected_verified_programme_id=PROGRAMME, nus_entry_cycle='2026/27',
            degree_level='phd', is_international_student=True,
            has_relevant_bachelor_or_master_degree=True, prior_degree_english_medium=False)


def preview(profile):
    return module.preview_nus_computing_admission(
        profile, verified_catalog.get_verified_programs(), verified_catalog.get_verified_sources())


@pytest.mark.parametrize('certificate,score,field,expected', [
    ('IELTS Academic', '7.0', 'ielts_overall', 7.0),
    ('IELTS General Training', '8.0', 'ielts_overall', None),
    ('TOEFL iBT', '95', 'toefl_ibt', 95.0),
    ('TOEFL iBT', '5.5', 'toefl_ibt', None),
])
def test_structured_profile_score_reaches_existing_prolog_tree(monkeypatch, certificate, score, field, expected):
    def capture(rules, profile, resolve, trusted):
        leaves = rules[1]['rule']['rules']
        leaf = next(r for r in leaves if r['field'] == field)
        assert resolve(profile, leaf) == expected
        assert trusted == {module.ADMISSION_SOURCE_ID}
        return {'status': 'unknown', 'reasoning_engine': 'swi_prolog', 'conditions': []}
    monkeypatch.setattr(module, 'evaluate_verified_tree', capture)
    result = preview({**BASE, 'language_certificates': [{'certificate': certificate, 'score': score}]})
    assert result['overall_admission_eligibility'] == 'unknown'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['official_source_url'] == module.ADMISSION_SOURCE_URL


@pytest.mark.parametrize('conflict', [{'degree_level':'research_master'}, {'research_study_mode':'part_time'},
                                      {'nus_entry_cycle':'2027/28'}, {'selected_verified_programme_id': []}])
def test_unreviewed_admission_scope_never_invokes_prolog(monkeypatch, conflict):
    monkeypatch.setattr(module, 'evaluate_verified_tree', lambda *_: pytest.fail('untrusted route'))
    result = preview({**BASE, **conflict})
    assert result['status'] == 'unknown' and result['reasoning_engine'] is None


def test_asean_claim_does_not_gate_independent_admission(monkeypatch):
    def capture(rules, profile, resolve, trusted):
        return {'status': 'unknown', 'reasoning_engine': 'swi_prolog', 'conditions': []}
    monkeypatch.setattr(module, 'evaluate_verified_tree', capture)
    assert preview({**BASE, 'is_nus_asean_research_degree_at_nus': False})['reasoning_engine'] == 'swi_prolog'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('certs,expected', [
    ([{'certificate':'IELTS Academic', 'score':'7.0'}], 'satisfied'),
    ([{'certificate':'IELTS Academic', 'score':'5.5'}, {'certificate':'TOEFL iBT', 'score':'85'}], 'violated'),
    ([{'certificate':'IELTS General Training', 'score':'8.0'}], 'unknown'),
])
def test_actual_prolog_admission_from_main_profile(certs, expected):
    result = preview({**BASE, 'language_certificates':certs})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['conditions']
    assert result['overall_scholarship_eligibility'] == 'unknown'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_main_ui_api_separates_nus_admission_from_scholarship():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    profile = {**BASE, 'nationality':'Vietnam',
               'has_nus_research_upper_honours_or_equivalent':True,
               'language_certificates':[{'certificate':'IELTS Academic','score':'7.0'}]}
    client = TestClient(app)
    result = client.post('/api/verified/screen-mvp-scholarships', json={'profile':profile})
    assert result.status_code == 200, result.text
    row = next(r for r in result.json()['results'] if r['target_id']=='nus_research_scholarship')
    assert row['status']=='unknown'
    assert row['bounded_initial_scheme_eligibility']['status']=='eligible'
    assert row['bounded_initial_scheme_eligibility']['reasoning_engine']=='swi_prolog'
    staged = client.post('/api/verified/staged-profile-comparison',
                         json={'profile':profile,'scholarship_id':'nus_research_scholarship'})
    assert staged.status_code==200, staged.text
    admission = staged.json()['results'][0]['nus_computing_admission_preview']
    assert admission['status']=='satisfied' and admission['reasoning_engine']=='swi_prolog'
    assert admission['overall_admission_eligibility']=='unknown'
    assert admission['overall_scholarship_eligibility']=='unknown'
