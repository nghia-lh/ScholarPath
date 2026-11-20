"""Safe Python reference evaluator used only when SWI-Prolog is not installed.
Production evaluation runs the same fixture rules through SWI-Prolog in prolog/core/engine.pl.
"""
from __future__ import annotations
from typing import Any

ORDER = {'high_school': 0, 'bachelor': 1, 'master': 2, 'phd': 3}


def evaluate(expr: dict, profile: dict) -> dict:
    kind = expr['kind']
    if kind in ('all', 'any', 'at_least'):
        children = [evaluate(x, profile) for x in expr['items']]
        statuses = [c['status'] for c in children]
        yes, unknown = statuses.count('satisfied'), statuses.count('unknown')
        if kind == 'all':
            status = 'violated' if 'violated' in statuses else ('unknown' if unknown else 'satisfied')
        elif kind == 'any':
            status = 'satisfied' if yes else ('unknown' if unknown else 'violated')
        else:
            n = expr['count']
            status = 'satisfied' if yes >= n else ('violated' if yes + unknown < n else 'unknown')
        return {'status':status,'expression':expr,'children':children}
    if kind == 'not':
        child = evaluate(expr['item'], profile)
        status = {'satisfied':'violated','violated':'satisfied','unknown':'unknown'}[child['status']]
        return {'status':status,'expression':expr,'children':[child]}
    if kind == 'degree_at_least':
        value = profile.get('degree_level')
        status = 'unknown' if value is None else ('satisfied' if ORDER[value] >= ORDER[expr['level']] else 'violated')
        return {'status':status,'expression':expr,'actual':value}
    field = expr['field']
    value = profile.get(field)
    if value is None:
        status = 'unknown'
    elif kind == 'min':
        status = 'satisfied' if value >= expr['value'] else 'violated'
    elif kind == 'max':
        status = 'satisfied' if value <= expr['value'] else 'violated'
    elif kind == 'in':
        status = 'satisfied' if value in expr['values'] else 'violated'
    elif kind == 'equals':
        status = 'satisfied' if value == expr['value'] else 'violated'
    else:
        raise ValueError(f'Unsupported requirement kind: {kind}')
    return {'status': status, 'expression':expr, 'actual':value}


def evaluate_set(requirements: list, profile: dict) -> dict:
    checks = [{'id':r['id'], **evaluate(r['expr'], profile)} for r in requirements]
    statuses = [c['status'] for c in checks]
    result = 'ineligible' if 'violated' in statuses else ('unknown' if 'unknown' in statuses else 'eligible')
    return {'status': result, 'checks': checks, 'missing_or_failed':[c['id'] for c in checks if c['status'] != 'satisfied']}


def cost_of(program: dict, scholarship: dict | None = None) -> dict:
    tuition = program['tuition_total_usd']
    living = program['living_total_usd']
    other = program['other_total_usd']
    aid = 0.0
    if scholarship:
        aid = (tuition * scholarship['funding']['tuition_percent'] / 100 + scholarship['funding']['stipend_total_usd'])
    return {'currency':'USD','tuition':tuition,'living':living,'other':other, 'aid':aid,'remaining':max(0,tuition+living+other-aid)}


def ranked_options(programs: list, scholarships: list, profile: dict, weights: dict, eligible_fn=evaluate_set) -> list:
    result = []
    for program in programs:
        if profile.get('target_level') and program['degree_level'] != profile['target_level']:
            continue
        if profile.get('preferred_countries') and program['country'] not in profile['preferred_countries']:
            continue
        admission = eligible_fn(program['requirements'], profile)
        funding_options = [None] + [s for s in scholarships if program['id'] in s['applicable_programs']]
        for scholarship in funding_options:
            funding = eligible_fn(scholarship['requirements'],profile) if scholarship else {'status':'not_applicable','checks':[],'missing_or_failed':[]}
            cost = cost_of(program, scholarship)
            # A scholarship whose eligibility is ineligible/unknown never counts as guaranteed funding.
            confirmed_cost = cost if funding['status'] in ('eligible','not_applicable') else cost_of(program)
            base_cost = program['tuition_total_usd']+program['living_total_usd']+program['other_total_usd']
            finance_score = 100 * (1 - confirmed_cost['remaining']/base_cost) if base_cost else 0
            raw = (weights['financial']*finance_score + weights['subject']*program['subject_score'] + weights['academic_fit']*program['academic_fit_score'])
            total = sum(weights.values()) or 1
            rank_score = round(raw/total, 2)
            result.append({'program_id':program['id'],'program_name':program['name'],'university':program['university'],
                'country':program['country'],'scholarship_id':scholarship['id'] if scholarship else None,
                'scholarship_name':scholarship['name'] if scholarship else 'Self-funded',
                'admission':admission,'scholarship':funding,'estimated_cost_if_awarded':cost,
                'estimated_cost_without_unconfirmed_funding':confirmed_cost,
                'within_budget':profile.get('budget_usd') is not None and confirmed_cost['remaining'] <= profile['budget_usd'],
                'ranking':{'score':rank_score,'subject_score':program['subject_score'],'academic_fit_score':program['academic_fit_score'], 'financial_score':round(finance_score,2)},
                'data_status':'synthetic_demo_not_real'})
    status_order = {'eligible':0,'unknown':1,'ineligible':2}
    return sorted(result,key=lambda x:(status_order[x['admission']['status']],status_order.get(x['scholarship']['status'],0),-x['ranking']['score']))
