"""Guard Deakin award separation and applicant question scope across MVP updates.

These tests do not make or replace Prolog eligibility decisions.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_deakin_research_awards_already_in_catalog_and_not_confused_with_coursework():
    awards = {a['id']: a for a in json.loads((ROOT / 'data/verified/scholarships.json').read_text())}
    assert all(sid in awards for sid in (
        'deakin_international_20_merit', 'deakin_international_excellence',
        'deakin_rtp_research', 'deakin_dupr_research'))
    for sid in ('deakin_rtp_research', 'deakin_dupr_research'):
        assert 'phd' in awards[sid]['eligible_degree_levels']
        assert awards[sid]['funding_details']['coverage_class'] == 'tuition_plus_stipend'
        assert not awards[sid]['verification']['eligibility_automation_ready']
    assert awards['deakin_international_excellence']['funding_details']['coverage_class'] == 'partial_tuition'
    assert 'phd' not in awards['deakin_international_excellence']['eligible_degree_levels']


def test_deakin_excellence_specific_questions_scope_ui_only():
    ui = (ROOT / 'frontend/src/App.tsx').read_text()
    assert 'profile.target_degree_level === "bachelor"' in ui
    assert 'profile.target_degree_level === "master"' in ui
    assert 'profile.nationality.trim().toLowerCase()' in ui
    assert '"bangladesh", "bhutan", "india", "mauritius", "myanmar", "nepal"' in ui
    assert 'These answers are passed to SWI-Prolog; this form does not decide eligibility.' in ui
    assert 'is_deakin_excellence_resident_in_home_country' in ui
