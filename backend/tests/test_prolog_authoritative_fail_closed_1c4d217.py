"""Batch 217: no eligibility decision from Python; Prolog handles unknown input."""
import shutil
from unittest.mock import patch
import pytest
from backend.app.prolog_bridge import evaluate_requirements
from backend.app.scholarship_prolog_bridge import check_with_prolog


def test_missing_swipl_never_falls_back_to_python_decision():
    with patch('backend.app.prolog_bridge.shutil.which', return_value=None):
        response = evaluate_requirements(
            [{'id':'gpa','expr':{'kind':'min','field':'gpa','value':3.0}}],
            {'gpa':3.9},
        )
    assert response['status'] == 'unknown'
    assert response['reasoning_engine'] == 'unavailable'
    assert response['missing_or_failed'] == ['gpa']
    assert response['checks'][0]['status'] == 'unknown'


def test_missing_swipl_empty_rule_set_does_not_become_eligible():
    with patch('backend.app.prolog_bridge.shutil.which', return_value=None):
        response = evaluate_requirements([], {})
    assert response['status'] == 'unknown'
    assert response['checks'] == []


@pytest.mark.skipif(not shutil.which('swipl'), reason='SWI-Prolog required')
@pytest.mark.parametrize('expected,actual', [
    ([], 'Vietnam'), (['Vietnam'], 'unknown'), (['Vietnam'], None),
])
def test_prolog_one_of_rejects_invalid_or_missing_inputs(expected, actual):
    assert check_with_prolog('one_of', expected, actual)['status'] == 'unknown'


@pytest.mark.skipif(not shutil.which('swipl'), reason='SWI-Prolog required')
def test_prolog_equals_unknown_never_is_violated():
    assert check_with_prolog('equals', 'Vietnam', 'unknown')['status'] == 'unknown'
    assert check_with_prolog('equals', 'Vietnam', 'Thailand')['status'] == 'violated'
    assert check_with_prolog('equals', 'Vietnam', 'Vietnam')['status'] == 'satisfied'
