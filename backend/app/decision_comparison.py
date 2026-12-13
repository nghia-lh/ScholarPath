"""Transparent multi-criteria exploration, NOT scholarship eligibility reasoning.

Costs, academic-fit judgments and awards are supplied by the user. Financial
arithmetic is delegated to the existing financial engine; SWI-Prolog remains
sole authority for requirement matching. No automatic eligibility filtering.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from .financial_feasibility import FinancialPlanError, evaluate_financial_plan


class DecisionComparisonError(ValueError):
    pass


def _number(value: Any, field: str, lower: Decimal, upper: Decimal) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise DecisionComparisonError(f'{field} must be a number')
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        raise DecisionComparisonError(f'{field} must be a finite number') from exc
    if not d.is_finite() or d < lower or d > upper:
        raise DecisionComparisonError(f'{field} must be between {lower} and {upper}')
    return d


def _precise_score(row: dict, academic_weight: Decimal, key: str) -> Decimal:
    """Unrounded MCDM score; only presentation may round to two decimals."""
    gap = Decimal(row[key]['remaining_gap'])
    cost = Decimal(row['total_cost'])
    financial_score = max(Decimal('0'), (Decimal('1') - gap / cost) * 100)
    academic_score = Decimal(str(row['academic_fit']))
    return academic_weight * academic_score + (Decimal('1') - academic_weight) * financial_score


def _ranking(rows: list[dict], academic_weight: Decimal, key: str) -> list[dict]:
    sortable = []
    for row in rows:
        gap = Decimal(row[key]['remaining_gap'])
        cost = Decimal(row['total_cost'])
        # Comparable within each study-period scenario; 0 gap = 100 points.
        financial_score = max(Decimal('0'), (Decimal('1') - gap / cost) * 100)
        academic_score = Decimal(str(row['academic_fit']))
        score = _precise_score(row, academic_weight, key)
        sortable.append({
            '_exact_score': score,
            'id': row['id'], 'score': round(float(score), 2),
            'academic_score': round(float(academic_score), 2),
            'financial_score': round(float(financial_score), 2),
            'remaining_gap': row[key]['remaining_gap'],
        })
    sortable.sort(key=lambda item: (-item['_exact_score'], item['id']))
    return [{**{k: v for k, v in item.items() if k != '_exact_score'}, 'rank': n}
            for n, item in enumerate(sortable, start=1)]


def _financial_ranking(rows: list[dict], key: str) -> list[dict]:
    # Unknown academic fit stays null. Same financial utility as MCDM, without
    # inventing an academic value solely to multiply it by zero.
    scored = []
    for row in rows:
        gap = Decimal(row[key]['remaining_gap'])
        cost = Decimal(row['total_cost'])
        score = max(Decimal('0'), (Decimal('1') - gap / cost) * 100)
        scored.append((score, row['id'], row[key]['remaining_gap']))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{'id': sid, 'rank': index, 'score': round(float(score), 2),
             'remaining_gap': gap, 'financial_score': round(float(score), 2),
             'academic_score': None}
            for index, (score, sid, gap) in enumerate(scored, 1)]


def _pareto_frontier(rows: list[dict], key: str) -> list[str]:
    """Keep alternatives not dominated in BOTH declared academic and net gap.

    Smaller gap and higher academic fit are preferred. Equal coordinates
    remain tied on the frontier; no inference about application eligibility.
    """
    frontier = []
    for row in rows:
        fit, gap = Decimal(str(row['academic_fit'])), Decimal(row[key]['remaining_gap'])
        dominated = any(
            (Decimal(str(other['academic_fit'])) >= fit and
             Decimal(other[key]['remaining_gap']) <= gap and
             (Decimal(str(other['academic_fit'])) > fit or Decimal(other[key]['remaining_gap']) < gap))
            for other in rows if other is not row
        )
        if not dominated:
            frontier.append(row['id'])
    return sorted(frontier)


def _sensitivity(rows: list[dict], key: str) -> list[dict]:
    sweep = []
    for step in range(11):
        weight = Decimal(step) / 10
        ordered = _ranking(rows, weight, key)
        # Winner detection must use the exact Decimal score. Rounded display
        # scores can coincide even when one alternative is strictly better.
        best = max(_precise_score(row, weight, key) for row in rows)
        actual_winners = sorted(row['id'] for row in rows
                                if _precise_score(row, weight, key) == best)
        sweep.append({'academic_weight': float(weight), 'financial_weight': round(float(1 - weight), 2),
                      'winner_ids': actual_winners,
                      'ranking': [r['id'] for r in ordered]})
    return sweep


def compare_decision_options(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DecisionComparisonError('Request must be an object')
    options = payload.get('options')
    if not isinstance(options, list) or not 2 <= len(options) <= 20:
        raise DecisionComparisonError('options must contain 2 to 20 alternatives')
    currency = payload.get('currency')
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha():
        raise DecisionComparisonError('currency must be an ISO 3-letter currency code')
    weights = payload.get('weights', {'academic': 0.5})
    if not isinstance(weights, dict) or set(weights) != {'academic'}:
        raise DecisionComparisonError('weights must contain academic only')
    custom_weight = _number(weights['academic'], 'weights.academic', Decimal('0'), Decimal('1'))
    mode = payload.get('ranking_mode', 'mcdm')
    if mode not in ('mcdm', 'financial_only'):
        raise DecisionComparisonError('ranking_mode must be mcdm or financial_only')
    ids: set[str] = set()
    rows = []
    budget = payload.get('personal_budget', 0)
    for index, option in enumerate(options):
        if not isinstance(option, dict):
            raise DecisionComparisonError(f'options[{index}] must be an object')
        oid = option.get('id')
        if not isinstance(oid, str) or not oid.strip() or len(oid) > 100 or oid in ids:
            raise DecisionComparisonError('Each alternative must have a unique nonempty id (max 100 characters)')
        ids.add(oid)
        raw_fit = option.get('academic_fit')
        academic = None if mode == 'financial_only' and raw_fit is None else _number(raw_fit, f'options[{index}].academic_fit', Decimal('0'), Decimal('100'))
        # All alternatives share one time basis, one currency, one personal budget.
        plan = evaluate_financial_plan({
            'currency': currency, 'costs': option.get('costs'),
            'personal_budget': budget, 'funding': option.get('funding', []),
            'stacking_assumption': option.get('stacking_assumption', 'unverified'),
            'unsw_isa_cycle': option.get('unsw_isa_cycle'),
            'griffith_standard_cycle': option.get('griffith_standard_cycle'),
        })
        rows.append({
            'id': oid, 'academic_fit': float(academic) if academic is not None else None,
            'total_cost': plan['total_cost'],
            'omitted_cost_components': plan['omitted_cost_components'],
            'current': plan['current_awards_user_reported'],
            'hypothetical': plan['hypothetical_including_prospective_awards'],
            'stacking_assumption': plan['stacking_assumption'],
            'stacking_not_verified': plan['stacking_not_verified'],
            'reviewed_combination_rule': plan['reviewed_combination_rule'],
            'prospective_award_count': plan['prospective_award_count'],
        })
    presets = {'financial': Decimal('0'), 'balanced': Decimal('0.5'), 'academic': Decimal('1')}
    if mode == 'financial_only':
        rankings = {'financial': _financial_ranking(rows, 'current')}
        hypothetical = {'financial': _financial_ranking(rows, 'hypothetical')}
        sweep, hypothetical_sweep = [], []
    else:
        rankings = {name: _ranking(rows, weight, 'current') for name, weight in presets.items()}
        rankings['custom'] = _ranking(rows, custom_weight, 'current')
        hypothetical = {name: _ranking(rows, weight, 'hypothetical') for name, weight in {**presets, 'custom': custom_weight}.items()}
        sweep = _sensitivity(rows, 'current')
        hypothetical_sweep = _sensitivity(rows, 'hypothetical')
    same_cost_scope = len({tuple(row['omitted_cost_components']) for row in rows}) == 1
    return {
        'scope': 'EXPLORATORY_USER_ENTERED_MCDM_NOT_PROLOG_ELIGIBILITY',
        'currency': currency.upper(), 'time_basis': 'same_study_period_user_declared',
        'ranking_mode': mode,
        'personal_budget': str(budget),
        'financial_score_definition': '100 * (1 - remaining_gap / total_cost), capped at 0..100',
        'academic_score_definition': 'user-provided academic fit from 0 to 100, not measured by ScholarPath',
        'ranking_weights': ({'financial': {'academic': 0, 'financial': 1}} if mode == 'financial_only' else {'financial': {'academic': 0, 'financial': 1},
                            'balanced': {'academic': 0.5, 'financial': 0.5},
                            'academic': {'academic': 1, 'financial': 0},
                            'custom': {'academic': float(custom_weight), 'financial': round(float(1-custom_weight), 4)}}),
        'alternatives': rows,
        'rankings_current_awards': rankings,
        'rankings_hypothetical_prospective': hypothetical,
        'sensitivity_current_awards': sweep,
        'sensitivity_hypothetical_prospective': hypothetical_sweep,
        'sensitivity_hypothetical_winner_changes': len({tuple(s['winner_ids']) for s in hypothetical_sweep}) > 1,
        'same_declared_cost_scope': same_cost_scope,
        'complete_declared_cost_scope': all(not row['omitted_cost_components'] for row in rows),
        'pareto_current_awards': _pareto_frontier(rows, 'current') if mode == 'mcdm' else [],
        'pareto_hypothetical_prospective': _pareto_frontier(rows, 'hypothetical') if mode == 'mcdm' else [],
        'sensitivity_winner_changes': len({tuple(s['winner_ids']) for s in sweep}) > 1,
        'eligible_or_awarded_by_scholarpath': False,
        'warnings': [
            'Omitted cost components are not verified zero; rankings and gaps apply only to declared costs.',
            *(['Alternatives omit different cost components; financial rankings and Pareto comparisons are provisional and not like-for-like.'] if not same_cost_scope else []),
            'This is an exploratory ranking of user-entered alternatives, NOT verified scholarship eligibility or admission.',
            'SWI-Prolog alone evaluates documented eligibility; UNKNOWN or INELIGIBLE alternatives are NOT filtered by this endpoint.',
            ('Academic fit is a subjective user estimate; rankings are sensitive to this choice.' if mode == 'mcdm' else 'Financial-only ranking: academic fit is not assumed; combined rankings and academic-weight sensitivity are unavailable.'),
            'Use the same currency and total study period for all options; no exchange-rate or cost estimates are inferred.',
            'The current ranking counts only user-reported awarded funding. Prospective awards appear separately as what-if.',
            'Award stacking is not verified; hypothetical stacking assumptions must never be treated as official policy.',
        ],
    }
