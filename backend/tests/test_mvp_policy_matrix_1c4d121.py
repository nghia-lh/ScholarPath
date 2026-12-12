"""DSS evidence-worklist regression: read-only, every source-linked leaf traceable."""
import json
import subprocess
import sys
from pathlib import Path

from scripts.report_mvp_readiness import summarize
from scripts.audit_eligibility_readiness import _leaves

ROOT = Path(__file__).resolve().parents[2]

def test_monash_2027_metadata_and_no_unearned_release():
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    sources = {s['id']: s for s in json.loads((ROOT / 'data/verified/sources.json').read_text())}
    review = reviews['monash_international_merit_undergraduate']
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    leaves = [leaf for claim in review['requirements'] for leaf in _leaves(claim)]
    assert len(leaves) == 11
    assert len({leaf['id'] for leaf in leaves}) == len(leaves)
    assert all(leaf['evidence_reviewed'] is True and leaf['evidence_excerpt'].strip() for leaf in leaves)
    assert all(source_id in sources and sources[source_id]['url'].startswith('https://')
               for leaf in leaves for source_id in leaf['source_ids'])
    assert review['policy_family_reviews']['cycle']['cycle'] == 'Semester 1 2027'

def test_roadmap_matrix_outputs_exact_reviewed_policy_not_eligibility():
    cmd = [sys.executable, '-m', 'scripts.report_mvp_readiness', '--policy-matrix', '--top', '6']
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    assert proc.stdout.count('POLICY MATRIX:') == 6
    assert 'monash_international_merit_undergraduate' in proc.stdout
    assert 'griffith_vice_chancellor_international' in proc.stdout
    assert 'SOURCE-LINKED' in proc.stdout
    assert "NOT nationality one_of ['Australia', 'New Zealand']" in proc.stdout
    assert 'NOT is_griffith_excluded_programme equals True' in proc.stdout
    assert 'https://www.monash.edu/' in proc.stdout
    assert 'not establish completeness' in proc.stdout
    assert '0/25' not in proc.stdout or 'release' in proc.stdout

def test_review_matrix_scope_unchanged():
    summary = summarize()
    assert summary['full_catalog_count'] == 54
    assert summary['groups']['primary']['count'] == 25
    assert summary['groups']['primary']['fully_verified'] == 10
    assert summary['full_catalog_staged_atoms'] == 244  # 241 prior atoms + 3 NUS ASEAN preliminary facts; release remains closed


def test_swi_prolog_smoke_scenarios_when_engine_available():
    import shutil
    import pytest
    if shutil.which('swipl') is None:
        pytest.skip('SWI-Prolog not installed')
    cmd = [sys.executable, '-m', 'scripts.report_mvp_readiness', '--prolog-smoke']
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    # Keep the six original safety scenarios as a minimum contract, and verify
    # newer scenarios by identity rather than freezing the total PASS count.
    # Additional Prolog scenarios must not make this regression fail.
    required = {
        ("monash_international_merit_undergraduate", "all_known_staged"): ("released_initial=satisfied",),
        ("monash_international_merit_undergraduate", "excluded_current_student"): ("released_initial=violated",),
        ("monash_international_merit_undergraduate", "missing_offer"): ("released_initial=unknown",),
        ("griffith_vice_chancellor_international", "all_known_staged"): ("released_initial=satisfied",),
        ("griffith_vice_chancellor_international", "excluded_nationality"): ("released_initial=violated",),
        ("griffith_vice_chancellor_international", "missing_nationality_declaration"): ("released_initial=unknown",),
        ("unsw_international_scientia_coursework", "known_term1_2027"): ("released_initial=satisfied",),
        ("unsw_international_scientia_coursework", "not_international"): ("released_initial=violated",),
        ("unsw_international_scientia_coursework", "missing_offer_and_pending_route"): ("released_initial=unknown",),
        ("unsw_international_scientia_coursework", "pending_year12_alternative"): ("released_initial=satisfied",),
        ("unsw_international_student_award", "all_known_coursework"): ("released_initial=satisfied",),
        ("unsw_international_student_award", "not_international"): ("released_initial=violated",),
        ("unsw_international_student_award", "missing_admission_offer"): ("released_initial=unknown",),
        ("unsw_international_student_award", "published_country_Vietnam"): ("criterion=satisfied",),
        ("unsw_international_student_award", "published_country_Thailand"): ("criterion=unknown",),
        ("griffith_international_academic_merit", "all_known_coursework"): ("released_initial=satisfied",),
        ("griffith_international_academic_merit", "excluded_australian_citizenship"): ("released_initial=violated",),
        ("griffith_international_academic_merit", "missing_gpa_scale"): ("released_initial=unknown",),
        ("griffith_international_academic_merit", "excluded_code_5099"): ("criterion=violated",),
        ("griffith_international_academic_merit", "excluded_code_9999"): ("criterion=unknown",),
    }
    passed_lines = [line.strip() for line in proc.stdout.splitlines() if line.strip().startswith("PASS ")]
    assert len(passed_lines) >= len(required), proc.stdout
    for (scholarship, scenario), statuses in required.items():
        matching = [line for line in passed_lines if line.startswith(f"PASS {scholarship} / {scenario}:")]
        assert len(matching) == 1, f"Missing or duplicated {scholarship}/{scenario}: {proc.stdout}"
        assert all(status in matching[0] for status in statuses), matching[0]
        assert ("award=unknown" if "released_initial=" in matching[0] else "overall=unknown") in matching[0], matching[0]
        assert "engine=swi_prolog" in matching[0], matching[0]
    assert 'All configured SWI-Prolog DSS checks passed' in proc.stdout


def test_published_initial_policy_audit_separate_from_release_gates():
    summary = summarize()
    assert summary['groups']['primary']['published_initial_policy_audits'] == 6
    rows = {r['id']: r for r in summary['groups']['primary']['per_scholarship']}
    monash = rows['monash_international_merit_undergraduate']
    assert monash['initial_public_policy_audited'] is True
    assert monash['remaining_release_gates'] == []
    assert monash['approved_release_checks']
    assert summary['groups']['primary']['fully_verified'] == 10
    assert sum(r['initial_public_policy_audited'] for r in rows.values()) == 6
