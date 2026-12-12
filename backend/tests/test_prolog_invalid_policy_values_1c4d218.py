"""Fail-closed policy truth-table: SWI-Prolog remains the only decision engine."""
import shutil
import pytest
from backend.app.prolog_bridge import evaluate_requirements

pytestmark = pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog is required')


def evaluate(kind, actual, **policy):
    expr = {'kind': kind, 'field': 'criterion', **policy}
    result = evaluate_requirements([{'id': 'criterion', 'expr': expr}], {'criterion': actual})
    assert result['reasoning_engine'] == 'swi_prolog'
    return result


@pytest.mark.parametrize('expected', [None, 'unknown', 'not_provided', [], {}, ['valid']])
def test_invalid_equals_policy_never_falsely_excludes(expected):
    result = evaluate('equals', 'vietnam', value=expected)
    assert result['status'] == 'unknown'
    assert result['checks'][0]['status'] == 'unknown'


@pytest.mark.parametrize('options', [[], None, ['vietnam', None], ['vietnam', 'unknown'],
                                     ['vietnam', {}], [['vietnam']], ['not_provided']])
def test_invalid_in_policy_never_returns_eligibility(options):
    result = evaluate('in', 'vietnam', values=options)
    assert result['status'] == 'unknown'


@pytest.mark.parametrize('kind,actual,policy,expected', [
    ('equals', 'vietnam', {'value': 'vietnam'}, 'eligible'),
    ('equals', 'vietnam', {'value': 'singapore'}, 'ineligible'),
    ('in', 'vietnam', {'values': ['vietnam', 'singapore']}, 'eligible'),
    ('in', 'france', {'values': ['vietnam', 'singapore']}, 'ineligible'),
    ('in', 'unknown', {'values': ['vietnam', 'singapore']}, 'unknown'),
    ('min', 3.5, {'value': 3.0}, 'eligible'),
    ('max', 8.0, {'value': 7.0}, 'ineligible'),
    ('min', 3.5, {'value': 'bad'}, 'unknown'),
])
def test_valid_and_invalid_atomic_prolog_truth_table(kind, actual, policy, expected):
    assert evaluate(kind, actual, **policy)['status'] == expected


@pytest.mark.parametrize('count', [0, -1, 1.5, None])
def test_malformed_at_least_count_fails_closed(count):
    result = evaluate_requirements([{'id': 'publication_options', 'expr': {
        'kind': 'at_least', 'count': count,
        'items': [{'kind': 'equals', 'field': 'paper', 'value': True}]
    }}], {'paper': True})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == 'unknown'


def test_at_least_one_remains_valid_for_true_fact():
    result = evaluate_requirements([{'id': 'valid_options', 'expr': {
        'kind': 'at_least', 'count': 1,
        'items': [{'kind': 'equals', 'field': 'paper', 'value': True}]
    }}], {'paper': True})
    assert result['status'] == 'eligible'
