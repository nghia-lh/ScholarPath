"""GUPRS 2027 application rounds are useful DSS context, NEVER Prolog rules."""
import json
from pathlib import Path
from backend.app.verified_catalog import get_verified_scholarships, search_verified_scholarships
from scripts.audit_research_mvp_1c4d144 import audit

ROOT = Path(__file__).resolve().parents[2]

def test_griffith_rounds_are_independent_of_eligibility_release():
    catalog = get_verified_scholarships()
    assert len(catalog) == 54
    item = next(x for x in catalog if x['id'] == 'griffith_guprs')
    metadata = item['application_round_guidance']
    assert metadata['nature'] == 'application_window_information_only'
    assert metadata['eligibility_effect'] == 'none'
    assert item['eligibility_rules']
    assert item['verification']['eligibility_automation_ready'] is True
    assert audit()['all_still_blocked'] is False
    source = next(s for s in json.loads((ROOT / 'data/verified/sources.json').read_text())
                  if s['id'] == 'src_griffith_research_2027_key_dates')
    assert metadata['source_url'] == source['url']
    assert metadata['source_ids'] == [source['id']]

def test_round_2_dates_and_disallowed_shortcut():
    item = next(s for s in get_verified_scholarships() if s['id'] == 'griffith_guprs')
    rounds = {r['id']: r for r in item['application_round_guidance']['rounds']}
    assert len(rounds) == 3
    assert rounds['2027_international_round_1']['status_as_of_2026_12_10'] == 'closed'
    assert 'closes' not in rounds['2027_international_round_1']
    for rid in ('2027_domestic_round_2', '2027_international_griffith_pathway_round_2'):
        assert rounds[rid]['opens'] == '2026-11-02'
        assert rounds[rid]['closes'] == '2027-02-05'
    assert '40 credit points' in rounds['2027_international_griffith_pathway_round_2']['note']
    assert 'last 10 years' in rounds['2027_international_griffith_pathway_round_2']['note']
    reviewed = json.loads((ROOT/'reports/requirement_reviews.json').read_text())['griffith_guprs']
    assert not any('pathway_round' in str(r) for r in reviewed['requirements'])
    assert reviewed['automated_eligibility_allowed'] is True

def test_discovery_preserves_closed_round_scholarship():
    available = search_verified_scholarships(scope='mvp', countries='Australia',degree_level='phd')
    assert any(s['id'] == 'griffith_guprs' for s in available)
    from fastapi.testclient import TestClient
    from backend.app.main import app
    response = TestClient(app).get('/api/verified/scholarships',params={'scope':'mvp'})
    assert response.status_code == 200
    item = next(s for s in response.json()['scholarships'] if s['id']=='griffith_guprs')
    assert item['application_round_guidance']['eligibility_effect'] == 'none'

def test_ui_displays_rounds_in_overview_and_not_prolog():
    ui = (ROOT/'frontend/src/components/scholarships/ScholarshipDashboard.tsx').read_text()
    assert 'scholarship-round-guidance' in ui
    assert 'Official Griffith key dates' in ui
    assert 'selected.application_round_guidance?.nature === "application_window_information_only"' in ui
