"""Regression guard for the Maastricht contextual follow-up UX, batch 158.

Visual and interaction acceptance is still required on Mac, but these protect
against accidentally restoring the programme dropdown to the general intake form.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")
DASHBOARD = (ROOT / "frontend/src/components/scholarships/ScholarshipDashboard.tsx").read_text(encoding="utf-8")


def test_maastricht_questions_are_not_shown_just_because_scholarship_is_visible():
    assert 'visibleScholarships.some((scholarship) => scholarship.id === "maastricht_nl_high_potential_scholarship") && (' not in APP
    assert '{maastrichtFollowUpOpen && (' in APP
    assert 'const [maastrichtFollowUpOpen, setMaastrichtFollowUpOpen] = useState(false)' in APP


def test_only_contextual_action_after_analysis_opens_followup():
    assert 'if (!hasEvaluated) return;' in APP
    assert 'setMaastrichtFollowUpOpen(true)' in APP
    assert 'hasResults && selected?.id === "maastricht_nl_high_potential_scholarship"' in DASHBOARD
    assert 'onClick={onReviewMaastricht}' in DASHBOARD
    assert 'onReviewMaastricht: () => void;' in DASHBOARD


def test_changes_in_followup_invalidate_old_evaluation():
    assert 'function updateProfile(' in APP
    updater = APP.split('  function updateProfile(', 1)[1].split('  function updateDegree(', 1)[0]
    assert 'clearEvaluation();' in updater
    assert 'onChange={(event) => updateProfile("maastricht_2027_programme", event.target.value)}' in APP
    assert 'Analyze My Profile again' in APP


def test_programme_whitelist_and_review_gate_remain_separate():
    assert 'maastricht2027Programmes.map((name)' in APP
    assert 'Maastricht supports provisional SWI-Prolog eligibility screening' in APP
    assert 'source-reviewed conditions' in DASHBOARD


def test_reset_and_sample_do_not_retain_old_followup():
    for heading in ('resetAll', 'trySampleProfile'):
        # Demo state and confirmation can precede the contextual follow-up reset.
        match = re.search(rf'^  function {heading}\([^\n]*\) \{{\n(.*?)^  \}}', APP, re.M | re.S)
        assert match is not None, f'Missing function: {heading}'
        body = match.group(1)
        assert 'setProfile(' in body
        assert 'setMaastrichtFollowUpOpen(false);' in body.split('setProfile(', 1)[0]
        assert 'clearEvaluation();' in body.split('setProfile(', 1)[1]
