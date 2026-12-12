"""Real end-to-end API acceptance. No fake scholarship verdicts."""
import shutil
import pytest
from scripts.demo_mvp_prolog_1c4d235 import run_final_api_acceptance

@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_final_api_integration():
    report = run_final_api_acceptance()
    assert report['passed'] and report['what_if_rows_checked'] == 10
    assert report['screened_reference_records'] == 5
    assert not report['browser_interaction_tested']
