"""Real funding-component correctness across API and scholarship details, not eligibility."""
import json
from pathlib import Path
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.knowledge_base_validator import validate_knowledge_base

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'data/verified/scholarships.json'

def _awards():
    return {r['id']: r for r in json.loads(CATALOG.read_text(encoding='utf-8'))}

def test_guprs_2027_full_time_stipend_duration_and_no_tuition():
    guprs=_awards()['griffith_guprs']
    f=guprs['funding_details']
    assert f['tuition']['coverage']=='not_covered_by_this_award'
    assert f['stipend']['part_time_rate_percent_of_full_time']==50
    assert {(r['degree'],r['amount'],r['rate_year']) for r in f['stipend']['rates']}=={('research_master',38500,2027),('phd',38500,2027)}
    assert f['award_duration']=={'research_master_years_max':2,'phd_years_max':3,'phd_extension_months':'up_to_6_when_approved','continuation_condition':'satisfactory_HDR_progress_and_milestones'}
    assert f['source_ids']==['src_griffith_guprs']
    assert guprs['eligibility_rules']

def test_guiprs_is_not_stipend_and_does_not_inherit_guprs_extension():
    guiprs=_awards()['griffith_guiprs']['funding_details']
    assert guiprs['tuition']=={'coverage':'full_waiver','percent':100}
    assert guiprs['living_support']['coverage']=='not_included_in_this_award'
    assert 'stipend' not in guiprs
    assert guiprs['source_ids']==['src_griffith_guiprs']

def test_funding_components_reach_verified_scholarship_api():
    response=TestClient(app).get('/api/verified/scholarships',params={'scope':'mvp'})
    assert response.status_code==200
    j={r['id']:r for r in response.json()['scholarships']}
    for sid in ('griffith_guprs','griffith_guiprs'):
        assert sid in j
        assert j[sid]['funding_details']==_awards()[sid]['funding_details']
        assert j[sid]['verification']['eligibility_automation_ready'] is True

def test_frontend_displays_only_recorded_funding_and_honest_unknowns():
    ui=(ROOT/'frontend/src/components/scholarships/ScholarshipDashboard.tsx').read_text(encoding='utf-8')
    assert 'data-testid="verified-funding-breakdown"' in ui
    assert 'selected.funding_details.tuition.coverage === "not_covered_by_this_award"' in ui
    assert 'selected.funding_details.living_support?.coverage === "not_included_in_this_award"' in ui
    assert 'selected.funding_details.stipend?.rates?.length' in ui
    assert 'PhD extension up to 6 months only if approved' in ui
    assert 'does not imply a living stipend' in ui
