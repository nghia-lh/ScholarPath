"""Regression guards: Bristol and Clarendon should be contextual post-analysis follow-ups.

These are source-level UX contract checks and do not replace a manual browser UAT.
"""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
APP = (ROOT / "frontend/src/App.tsx").read_text(encoding="utf-8")
DASHBOARD = (ROOT / "frontend/src/components/scholarships/ScholarshipDashboard.tsx").read_text(encoding="utf-8")


def test_not_asked_merely_because_scholarship_is_visible():
    for scholarship in ("bristol_think_big_scholarship", "oxford_clarendon_scholarship"):
        assert f'visibleScholarships.some((scholarship) => scholarship.id === "{scholarship}") && (' not in APP
    for name in ("bristolFollowUpOpen", "oxfordFollowUpOpen"):
        assert f'{{{name} && (' in APP
        assert f'const [{name}, set{name[0].upper() + name[1:]}] = useState(false)' in APP


def test_detail_action_is_gated_by_completed_analysis():
    for institution, sid in (("Bristol", "bristol_think_big_scholarship"), ("Oxford", "oxford_clarendon_scholarship")):
        assert f'onReview{institution}: () => void;' in DASHBOARD
        assert f'onClick={{onReview{institution}}}' in DASHBOARD
        assert f'hasResults && selected?.id === "{sid}"' in DASHBOARD
        assert f'onReview{institution}={{() => {{\n            if (!hasEvaluated) return;' in APP


def test_followup_keeps_original_fields_and_invalidates_prior_results():
    assert 'clearEvaluation();' in APP.split('  function updateProfile(',1)[1].split('  function updateDegree(',1)[0]
    for field in ('bristol_overseas_fee','bristol_external_full_tuition','oxford_new_degree_funding_deadline'):
        assert f'profile.{field}' in APP
    assert 'bristol: {' in APP and 'oxford: {' in APP
    assert 'Bristol initial eligibility is assessed through the verified SWI-Prolog service' in APP
    assert 'Clarendon has not passed full release review' in APP


def test_reset_and_sample_close_all_scoped_followups():
    for heading in ('resetAll', 'trySampleProfile'):
        # The sample loader now accepts demo arguments and confirms replacement.
        # Check the function body, not an exact signature or a fixed text offset.
        match = re.search(rf'^  function {heading}\([^\n]*\) \{{\n(.*?)^  \}}', APP, re.M | re.S)
        assert match is not None, f'Missing function: {heading}'
        body = match.group(1)
        assert 'setProfile(' in body
        before_profile = body.split('setProfile(', 1)[0]
        for state in ('Maastricht', 'Bristol', 'Oxford'):
            assert f'set{state}FollowUpOpen(false);' in before_profile
        assert 'clearEvaluation();' in body.split('setProfile(', 1)[1]
