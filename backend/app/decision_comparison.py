"""Transparent multi-criteria exploration, NOT scholarship eligibility reasoning.

Costs, academic-fit judgments and awards are supplied by the user. Financial
arithmetic is delegated to the existing financial engine; SWI-Prolog remains
sole authority for requirement matching. No automatic eligibility filtering.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction
from itertools import combinations
from typing import Any

from .financial_feasibility import FinancialPlanError, evaluate_financial_plan, currency_code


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
    # Bound input precision before constructing exact rational numbers.
    if d == 0:
        return Decimal(0)
    if d.as_tuple().exponent < -18:
        raise DecisionComparisonError(f'{field} supports at most 18 decimal places')
    return d


def _financial_score(row: dict, key: str) -> Fraction:
    # Amounts are exact decimal cents; rational division avoids rounded ties.
    gap = Fraction(row[key]['remaining_gap'])
    cost = Fraction(row['total_cost'])
    return max(Fraction(0), (1 - gap / cost) * 100)


def _academic_score(row: dict) -> Fraction:
    return Fraction(row['academic_fit_exact'])


def _precise_score(row: dict, academic_weight: Decimal | Fraction, key: str) -> Fraction:
    weight = Fraction(academic_weight)
    return weight * _academic_score(row) + (1 - weight) * _financial_score(row, key)


def _rank_scored(scored: list[tuple[Fraction, dict]]) -> list[dict]:
    scored.sort(key=lambda item: (-item[0], item[1]['id']))
    counts: dict[Fraction, int] = {}
    for score, _ in scored:
        counts[score] = counts.get(score, 0) + 1
    output = []
    previous = None
    rank = 0
    for index, (score, item) in enumerate(scored, 1):
        if score != previous:
            rank = index
        output.append({**item, 'rank': rank, 'tied': counts[score] > 1})
        previous = score
    return output


def _ranking(rows: list[dict], academic_weight: Decimal | Fraction, key: str) -> list[dict]:
    sortable = []
    for row in rows:
        financial_score = _financial_score(row, key)
        academic_score = _academic_score(row)
        score = _precise_score(row, academic_weight, key)
        sortable.append((score, {
            'id': row['id'], 'score': round(float(score), 2),
            'academic_score': round(float(academic_score), 2),
            'financial_score': round(float(financial_score), 2),
            'remaining_gap': row[key]['remaining_gap'],
        }))
    return _rank_scored(sortable)


def _financial_ranking(rows: list[dict], key: str) -> list[dict]:
    # Missing academic utility stays null; never invent a value.
    scored = []
    for row in rows:
        score = _financial_score(row, key)
        scored.append((score, {'id': row['id'], 'score': round(float(score), 2),
                              'remaining_gap': row[key]['remaining_gap'],
                              'financial_score': round(float(score), 2), 'academic_score': None}))
    return _rank_scored(scored)


def _pareto_frontier(rows: list[dict], key: str) -> list[str]:
    """Keep alternatives not dominated in BOTH declared academic and net gap.

    Smaller gap and higher academic fit are preferred. Equal coordinates
    remain tied on the frontier; no inference about application eligibility.
    """
    frontier = []
    for row in rows:
        fit, gap = _academic_score(row), Decimal(row[key]['remaining_gap'])
        dominated = any(
            (_academic_score(other) >= fit and
             Decimal(other[key]['remaining_gap']) <= gap and
             (_academic_score(other) > fit or Decimal(other[key]['remaining_gap']) < gap))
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
        # Winner detection must use the exact rational score. Rounded display
        # scores can coincide even when one alternative is strictly better.
        best = max(_precise_score(row, weight, key) for row in rows)
        actual_winners = sorted(row['id'] for row in rows
                                if _precise_score(row, weight, key) == best)
        sweep.append({'academic_weight': float(weight), 'financial_weight': round(float(1 - weight), 2),
                      'winner_ids': actual_winners,
                      'ranking': [r['id'] for r in ordered]})
    return sweep


def _continuous_sensitivity(rows: list[dict], key: str) -> dict:
    """Exact upper envelope of affine utilities on academic weight [0,1].

    Every change in the leader must occur at a pairwise line intersection.
    Keep endpoint ties, open intervals and isolated ties, including ones the
    legacy 0.1 grid misses. Fractions serialize as exact strings.
    """
    lines = [(r['id'], _financial_score(r, key), _academic_score(r) - _financial_score(r, key)) for r in rows]
    boundaries = {Fraction(0), Fraction(1)}
    for (_, f, m), (_, g, n) in combinations(lines, 2):
        if m != n:
            crossing = (g - f) / (m - n)
            if 0 < crossing < 1:
                boundaries.add(crossing)
    points = sorted(boundaries)

    def winners(w: Fraction) -> tuple[str, ...]:
        scores = [(f + w * m, sid) for sid, f, m in lines]
        best = max(score for score, _ in scores)
        return tuple(sorted(sid for score, sid in scores if score == best))

    at = [winners(w) for w in points]
    between = [winners((a + b) / 2) for a, b in zip(points, points[1:])]
    # Intersections below the upper envelope are irrelevant to the decision.
    keep = [0, *(i for i in range(1, len(points) - 1)
                 if not (between[i - 1] == at[i] == between[i])), len(points) - 1]
    events = [{'academic_weight_exact': str(points[i]), 'academic_weight': float(points[i]),
               'winner_ids': list(at[i])} for i in keep]
    intervals = [{'from_weight_exact': str(points[i]), 'to_weight_exact': str(points[j]),
                  'from_weight': float(points[i]), 'to_weight': float(points[j]),
                  'winner_ids': list(between[i])} for i, j in zip(keep, keep[1:])]
    return {'events': events, 'open_intervals': intervals,
            'winner_changes': len(set(at + between)) > 1}


def compare_decision_options(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DecisionComparisonError('Request must be an object')
    options = payload.get('options')
    if not isinstance(options, list) or not 2 <= len(options) <= 20:
        raise DecisionComparisonError('options must contain 2 to 20 alternatives')
    currency = payload.get('currency')
    try:
        currency = currency_code(currency)
    except FinancialPlanError as exc:
        raise DecisionComparisonError(str(exc)) from exc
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
        if 'currency' in option and currency_code(option['currency']) != currency:
            raise DecisionComparisonError('All alternatives must use the comparison currency; no FX is performed')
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
            'academic_fit_exact': str(academic) if academic is not None else None,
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
    continuous = _continuous_sensitivity(rows, 'current') if mode == 'mcdm' else None
    continuous_hypothetical = _continuous_sensitivity(rows, 'hypothetical') if mode == 'mcdm' else None
    same_cost_scope = len({tuple(row['omitted_cost_components']) for row in rows}) == 1
    return {
        'scope': 'EXPLORATORY_USER_ENTERED_MCDM_NOT_PROLOG_ELIGIBILITY',
        'currency': currency.upper(), 'time_basis': 'same_study_period_user_declared',
        'ranking_mode': mode,
        'personal_budget': str(budget),
        'financial_score_definition': '100 * (1 - remaining_gap / total_cost), capped at 0..100',
        'academic_score_definition': 'user-provided academic fit from 0 to 100, not measured by ScholarPath',
        'pareto_definition': 'higher academic utility and lower absolute uncovered cost; distinct from percentage-covered financial utility used for ranking',
        'ranking_weights': ({'financial': {'academic': 0, 'financial': 1}} if mode == 'financial_only' else {'financial': {'academic': 0, 'financial': 1},
                            'balanced': {'academic': 0.5, 'financial': 0.5},
                            'academic': {'academic': 1, 'financial': 0},
                            'custom': {'academic': float(custom_weight), 'financial': round(float(1-custom_weight), 4)}}),
        'alternatives': rows,
        'rankings_current_awards': rankings,
        'rankings_hypothetical_prospective': hypothetical,
        'sensitivity_current_awards': sweep,
        'sensitivity_hypothetical_prospective': hypothetical_sweep,
        'sensitivity_hypothetical_winner_changes': bool(continuous_hypothetical and continuous_hypothetical['winner_changes']),
        'continuous_sensitivity_current_awards': continuous,
        'continuous_sensitivity_hypothetical_prospective': continuous_hypothetical,
        'same_declared_cost_scope': same_cost_scope,
        'complete_declared_cost_scope': all(not row['omitted_cost_components'] for row in rows),
        'pareto_current_awards': _pareto_frontier(rows, 'current') if mode == 'mcdm' else [],
        'pareto_hypothetical_prospective': _pareto_frontier(rows, 'hypothetical') if mode == 'mcdm' else [],
        'sensitivity_winner_changes': bool(continuous and continuous['winner_changes']),
        'eligible_or_awarded_by_scholarpath': False,
        'warnings': [
            'Omitted cost components are not verified zero; rankings and gaps apply only to declared costs.',
            *(['Alternatives omit different cost components; financial rankings and Pareto comparisons are provisional and not like-for-like.'] if not same_cost_scope else []),
            'This is an exploratory ranking of user-entered alternatives, NOT verified scholarship eligibility or admission.',
            'SWI-Prolog alone evaluates documented eligibility; UNKNOWN or INELIGIBLE alternatives are NOT filtered by this endpoint.',
            ('Academic fit is a subjective user estimate; rankings are sensitive to this choice.' if mode == 'mcdm' else 'Financial-only ranking: academic fit is not assumed; combined rankings and academic-weight sensitivity are unavailable.'),
            'Pareto uses absolute remaining gap, while weighted ranking uses percentage of costs covered; these are different financial preferences.',
            'Use the same currency and total study period for all options; no exchange-rate or cost estimates are inferred.',
            'The current ranking counts only user-reported awarded funding. Prospective awards appear separately as what-if.',
            'Award stacking is not verified; hypothetical stacking assumptions must never be treated as official policy.',
        ],
    }
