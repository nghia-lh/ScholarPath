"""Transport-integrity regressions: Prolog owns all inference, Python rejects corruption."""
from copy import deepcopy

import pytest

from backend.app import verified_tree_bridge as bridge
from backend.app.profile_evaluator import get_actual_value

SRC = 'synthetic_source'


def leaf(name='ielts'):
    return {'operator': 'minimum', 'field': name, 'expected': 6.5,
            'verified': True, 'source_ids': [SRC]}


def execute(monkeypatch, rules, transform):
    monkeypatch.setattr(bridge.shutil, 'which', lambda _: '/synthetic/swipl')

    def fake_prolog(requests, values):
        def wrap(expr):
            kind = expr['kind']
            if kind in {'all', 'any', 'at_least'}:
                children = [wrap(e) for e in expr['items']]
            elif kind == 'not':
                children = [wrap(expr['item'])]
            elif kind == 'conditional':
                children = [wrap(expr['condition']), wrap(expr['requirement'])]
            else:
                children = []
            result = {'status': 'unknown', 'expression': deepcopy(expr)}
            if not children:
                result['actual'] = values[expr['field']]
            if children:
                result['children'] = children
            if kind == 'conditional':
                result['applicability'] = 'unknown'
            return result

        reply = {'reasoning_engine': 'swi_prolog', 'status': 'unknown',
                 'checks': [dict(id=r['id'], **wrap(r['expr'])) for r in requests]}
        return transform(reply)

    monkeypatch.setattr(bridge, 'evaluate_requirements', fake_prolog)
    return bridge.evaluate_verified_tree(rules, {}, get_actual_value, {SRC})


def identity(reply):
    return reply


def test_valid_nested_prolog_response_accepted(monkeypatch):
    rule = {'operator': 'conditional', 'condition': leaf(),
            'rule': {'operator': 'not', 'rule': leaf('toefl')}}
    result = execute(monkeypatch, [rule], identity)
    assert result['status'] == 'unknown'
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['conditions'][0]['operator'] == 'conditional'


@pytest.mark.parametrize('mutation', [
    lambda r: r.update(checks=[]),
    lambda r: r['checks'][0].update(id='requirement_123'),
    lambda r: r['checks'][0].update(status='eligible'),
    lambda r: r['checks'][0]['expression'].update(value=8.0),
    lambda r: r.update(status='satisfied'),
    lambda r: r.update(reasoning_engine='python_reference_fallback'),
])
def test_corrupt_top_level_response_rejected(monkeypatch, mutation):
    def corrupt(reply):
        mutation(reply)
        return reply
    with pytest.raises((bridge.RuleTreeError, RuntimeError)):
        execute(monkeypatch, [leaf()], corrupt)


@pytest.mark.parametrize('mutation', [
    lambda r: r['checks'][0]['children'].pop(),
    lambda r: r['checks'][0]['children'][0].update(status='eligible'),
    lambda r: r['checks'][0]['children'][0]['expression'].update(field='wrong'),
    lambda r: r['checks'][0].update(applicability='garbage'),
])
def test_corrupt_nested_explanation_rejected(monkeypatch, mutation):
    rule = {'operator': 'conditional', 'condition': leaf(),
            'rule': {'operator': 'any', 'rules': [leaf('toefl'), leaf('ielts')]}}
    def corrupt(reply):
        mutation(reply)
        return reply
    with pytest.raises(bridge.PrologResponseError):
        execute(monkeypatch, [rule], corrupt)
