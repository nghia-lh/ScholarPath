import shutil
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.staged_what_if import compare_bounded_what_if
from backend.app import nus_bounded_initial_release as nus
from backend.app.research_it_2027_initial_release import POLICIES as AU
from backend.app.oxford_bounded_initial_release import SID

NUS = 'nus_research_scholarship'
BASE = {'degree_level':'phd','nationality':'Vietnam','nus_entry_cycle':'2026/27',
        'selected_verified_programme_id':'nus_computing_phd_computer_science_2026_27'}
HONOURS = 'has_nus_research_upper_honours_or_equivalent'

@pytest.mark.parametrize('sid', [SID, *nus.POLICIES, *AU])
def test_unreviewed_scope_is_not_a_prolog_verdict(sid):
    result = compare_bounded_what_if({}, {'gpa':3.5}, sid)
    assert result['catalog_wide_release'] is False
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    for key in ('baseline','scenario'):
        assert result[key]['evaluation_performed'] is False
        assert result[key]['reasoning_engine'] == 'not_evaluated'
        assert result[key]['status'] == 'unknown'
        assert result[key]['prolog_status'] is None


def test_http_rejects_unsupported_and_unchanged():
    client = TestClient(app)
    url = '/api/verified/bounded-research-what-if'
    assert client.post(url,json={'baseline':{},'scenario':{'gpa':3},'scholarship_id':'fake'}).status_code == 422
    assert client.post(url,json={'baseline':{},'scenario':{},'scholarship_id':NUS}).status_code == 422
    assert client.post(url,json={'baseline':{},'scenario':{'gpa':3},'scholarship_id':NUS}).status_code == 200


def test_python_result_cannot_be_published(monkeypatch):
    def bad(sid, p):
        return {'scholarship_id':sid,'catalog_wide_release':False,
                'overall_catalog_scholarship_eligibility':'unknown','award_received':'not_determined',
                'application_availability_checked':False,'evaluation_performed':True,
                'status':'eligible','prolog_status':'satisfied','reasoning_engine':'python','conditions':[{}]}
    monkeypatch.setattr(nus,'evaluate_nus_bounded_initial',bad)
    with pytest.raises(RuntimeError,match='SWI-Prolog'):
        compare_bounded_what_if({}, {'gpa':3},NUS)


@pytest.mark.skipif(not shutil.which('swipl'), reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('claim,expected', [(True,'eligible'),(False,'ineligible'),(None,'unknown')])
def test_real_nus_what_if_matches_profile_screen(claim,expected):
    baseline = {**BASE,HONOURS:False if claim is True else True}
    scenario = {**BASE,HONOURS:claim}
    response = TestClient(app).post('/api/verified/bounded-research-what-if',json={
        'baseline':baseline,'scenario':scenario,'scholarship_id':NUS})
    assert response.status_code == 200,response.text
    result = response.json()
    expected_screen = nus.evaluate_nus_bounded_initial(NUS,scenario)
    assert result['scenario']['status'] == expected == expected_screen['status']
    assert result['scenario']['conditions'] == expected_screen['conditions']
    assert result['scenario']['reasoning_engine'] == 'swi_prolog'
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'


@pytest.mark.skipif(not shutil.which('swipl'), reason='Requires real SWI-Prolog')
def test_scope_conflict_not_converted_to_ineligible():
    base = {**BASE,HONOURS:True}
    result = compare_bounded_what_if(base,{**base,'is_full_time_study':False},NUS)
    assert result['baseline']['status']=='eligible'
    assert result['scenario']['status']=='unknown'
    assert result['scenario']['evaluation_performed'] is False
    assert result['scenario']['conditions']==[]
