"""Currency-preserving, explicitly hypothetical financing calculations.

No scholarship eligibility/award inference lives here. Financial amounts come
only from the caller. Scholarship policy, deadlines, and currency conversion
are never guessed. SWI-Prolog remains the only eligibility reasoner.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any

COMPONENTS = ('tuition', 'living', 'travel', 'insurance', 'other')
# Exact official catalog IDs only: source-reviewed Griffith award terms (2026–27).
# This is financial policy validation, NOT admission or eligibility reasoning.
BRISTOL_THINK_BIG_TUITION_ONLY = frozenset({
    'bristol_think_big_scholarship',
    'bristol_think_big_research_masters',
})

# NUS policy terms for these three exact awards: International/ASEAN require
# university approval for concurrent funding; Science & Technology prohibits it.
# A user-supplied "assume_permitted" flag is NOT evidence of university approval.
NUS_FRESHMEN_SCHOLARSHIPS = frozenset({
    'nus_international_undergraduate',
    'nus_asean_undergraduate',
    'nus_science_technology_undergraduate',
})

# Research scholarship 2026 terms: NUS approval is required before holding
# another scholarship or employment. This is not a Prolog eligibility rule.
NUS_RESEARCH_APPROVAL_REQUIRED = frozenset({
    'nus_research_scholarship',
    'nus_asean_research_scholarship',
})

GRIFFITH_TUITION_ONLY = frozenset({
    'griffith_international_academic_merit',
    'griffith_vice_chancellor_international',
})

# Griffith official award scope: GUPRS pays a living stipend (NOT tuition).
# GUIPRS pays tuition fees plus named ancillary fees/insurance, NOT living.
# The financial calculator accepts one component per offer: model GUIPRS's
# tuition offset in the tuition component. Do not invent an unrestricted award
# by using `all`; ancillary support is disclosed on the scholarship detail.
# Official source: griffith.edu.au/research-study/scholarships/guprs and /guiprs
# Released coursework awards fund tuition, not living or unrestricted cash.
RELEASED_COURSEWORK_TUITION_ONLY = frozenset({'deakin_international_excellence', 'unsw_international_student_award', 'unsw_international_scientia_coursework'})
GRIFFITH_GUPRS_STIPEND = 'griffith_guprs'
GRIFFITH_GUIPRS_FEE_OFFSET = 'griffith_guiprs'
GRIFFITH_STANDARD_PAIR = frozenset({GRIFFITH_GUPRS_STIPEND, GRIFFITH_GUIPRS_FEE_OFFSET})
GRIFFITH_PAIR_SOURCE = 'src_griffith_guiprs'
GRIFFITH_PAIR_URL = 'https://www.griffith.edu.au/research-study/scholarships/guiprs'

# Official provider descriptions distinguish a stipend from fee coverage.
# These constraints govern financial scenario inputs, NOT scholarship eligibility.
MONASH_MGS_LIVING_ONLY = 'monash_graduate_scholarship'
MONASH_MITS_TUITION_ONLY = 'monash_international_tuition_scholarship'
MELBOURNE_GRADUATE_RESEARCH_ALTERNATIVE_PACKAGES = 'melbourne_graduate_research_2026_review'
# Actual programme funding describes these as tuition+stipend packages. Allow
# separate user-provided amounts in ONE offer, not two fictitious scholarships.
# Provider pages and funding_details in verified catalog establish COVERAGE
# TYPES ONLY; cash values remain entirely caller supplied, never inferred.
RESEARCH_COMPOSITE_FUNDING = frozenset({
    'oxford_clarendon_scholarship',
    'nus_research_scholarship',
    'nus_asean_research_scholarship',
    MELBOURNE_GRADUATE_RESEARCH_ALTERNATIVE_PACKAGES,
})

UNSW_ISA = 'unsw_international_student_award'
UNSW_SCIENTIA = 'unsw_international_scientia_coursework'
UNSW_ISA_FAQ = 'src_unsw_isa_funding_faq_2026_310'
UNSW_ISA_FAQ_URL = 'https://www.scholarships.unsw.edu.au/sites/default/files/2026-03/International%20Student%20Award_Frequently%20Asked%20Questions%202026%20Updated.pdf'
MAASTRICHT_PACKAGE = 'maastricht_nl_high_potential_scholarship'
MAX_AMOUNT = Decimal('1000000000000')


def _validate_official_composite_scope(offer_id: str, package_option: str | None) -> None:
    """Require verified catalog coverage metadata, never synthesize an award.

    For alternative Melbourne awards, verify the requested exact award option.
    No amounts or eligibility decisions are derived from the catalog.
    """
    from .verified_catalog import get_verified_scholarships
    matches = [r for r in get_verified_scholarships() if r.get('id') == offer_id]
    if len(matches) != 1:
        raise FinancialPlanError('Research composite requires a unique catalog scholarship')
    record = matches[0]
    details = record.get('funding_details') or {}
    if (record.get('official_scholarship_source_id') not in (details.get('source_ids') or [])
            or not record.get('official_scholarship_url')):
        raise FinancialPlanError('Research package lacks linked official funding evidence')
    if offer_id == MELBOURNE_GRADUATE_RESEARCH_ALTERNATIVE_PACKAGES:
        options = [o for o in details.get('award_options', [])
                   if o.get('option_id') == package_option]
        if (len(options) != 1 or
                options[0].get('tuition', {}).get('coverage') != 'full_waiver' or
                not options[0].get('stipend')):
            raise FinancialPlanError('Selected Melbourne stipend and fee offset package is not verified')
    elif (details.get('tuition', {}).get('coverage') != 'full_waiver'
          or not (details.get('stipend') or details.get('living_support'))):
        raise FinancialPlanError('Tuition and stipend package not verified by catalog funding terms')


class FinancialPlanError(ValueError):
    pass


def currency_code(value: Any) -> str:
    # Three ASCII letters only; this is format validation, not an FX lookup.
    if not isinstance(value, str) or re.fullmatch(r'[A-Za-z]{3}', value) is None:
        raise FinancialPlanError('currency must be a three-letter ASCII currency code')
    return value.upper()


def money(value: Any, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise FinancialPlanError(f'{name} must be a nonnegative monetary amount')
    try:
        raw = Decimal(str(value))
    except InvalidOperation as exc:
        raise FinancialPlanError(f'{name} is not a valid monetary amount') from exc
    if not raw.is_finite() or raw < 0 or raw > MAX_AMOUNT or raw.as_tuple().exponent < -2:
        raise FinancialPlanError(f'{name} must be finite, nonnegative, <= 1e12, with at most 2 decimal places')
    return raw


def fmt(value: Decimal) -> str:
    return str(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _allocations(costs: dict[str, Decimal], budget: Decimal, offers: list[dict]) -> dict:
    remaining = costs.copy()
    used_offers = []
    # Restricted awards first, so the same tuition/living bill cannot be
    # counted twice. Unrestricted awards pay only remaining costs.
    isa_pair = {o['id'] for o in offers} == {UNSW_ISA, UNSW_SCIENTIA} and any(o.get('isa_residual') for o in offers)
    ordered = sorted(offers, key=lambda o: (o['component'] == 'all', isa_pair and o['id'] == UNSW_ISA, o['id']))
    for offer in ordered:
        if isa_pair and offer['id'] == UNSW_ISA:
            # 20% applies to tuition remaining AFTER the other partial scholarship.
            # Work on a copy so baseline and hypothetical scenarios stay independent.
            offer = {**offer, 'amount': (remaining['tuition'] * Decimal('0.20')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}
        assigned = {}
        if offer.get('component_amounts') is not None:
            # Each amount is locked to a single real support component; a
            # tuition excess must NEVER spill into personal living costs.
            remaining_offer = Decimal('0')
            for component, amount in offer['component_amounts'].items():
                paid = min(remaining[component], amount)
                remaining[component] -= paid
                remaining_offer += amount - paid
                if paid:
                    assigned[component] = fmt(paid)
        else:
            amount = offer['amount']
            components = COMPONENTS if offer['component'] == 'all' else (offer['component'],)
            for component in components:
                paid = min(remaining[component], amount)
                amount -= paid
                remaining[component] -= paid
                if paid:
                    assigned[component] = fmt(paid)
            remaining_offer = amount
        used_offers.append({'id': offer['id'], 'requested': fmt(offer['amount']),
                            'applied': fmt(offer['amount'] - remaining_offer),
                            'unused': fmt(remaining_offer), 'component_allocation': assigned})
    outstanding = sum(remaining.values(), Decimal('0'))
    own_used = min(outstanding, budget)
    return {'remaining_after_awards': fmt(outstanding), 'personal_budget_used': fmt(own_used),
            'personal_budget_unused': fmt(budget - own_used),
            'remaining_gap': fmt(outstanding - own_used),
            'cost_remaining_by_component': {k: fmt(v) for k, v in remaining.items()},
            'awards': used_offers}


def _best_single(costs: dict, budget: Decimal, offers: list[dict]) -> dict:
    # With unverified combination rules, only one award is used; choosing
    # the most effective single offer does not assert two awards can stack.
    candidates = [_allocations(costs, budget, [])]
    candidates.extend(_allocations(costs, budget, [offer]) for offer in offers)
    return min(candidates, key=lambda r: (Decimal(r['remaining_gap']),
                                      Decimal(r['remaining_after_awards'])))


def evaluate_financial_plan(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise FinancialPlanError('Request must be a JSON object')
    currency = currency_code(payload.get('currency'))
    costs_input = payload.get('costs')
    if not isinstance(costs_input, dict) or not costs_input or any(k not in COMPONENTS for k in costs_input):
        raise FinancialPlanError('costs must contain tuition/living/travel/insurance/other amounts')
    costs = {k: money(costs_input.get(k, 0), f'costs.{k}') for k in COMPONENTS}
    if not any(costs.values()):
        raise FinancialPlanError('At least one nonzero cost is required')
    budget = money(payload.get('personal_budget', 0), 'personal_budget')
    raw_awards = payload.get('funding', [])
    if not isinstance(raw_awards, list) or len(raw_awards) > 30:
        raise FinancialPlanError('funding must be a list of at most 30 awards')
    offers, ids = [], set()
    bristol_university_tuition_discounts = set()
    bristol_alumni_discount_id = 'bristol_alumni_discount'
    for i, raw in enumerate(raw_awards):
        if not isinstance(raw, dict):
            raise FinancialPlanError(f'funding[{i}] must be an object')
        offer_id = raw.get('id')
        if not isinstance(offer_id, str) or not offer_id.strip() or offer_id != offer_id.strip() or len(offer_id) > 100 or offer_id in ids:
            raise FinancialPlanError('Each funding entry needs a unique nonempty id')
        if 'currency' in raw and currency_code(raw['currency']) != currency:
            raise FinancialPlanError('Funding currency must match the cost currency; no FX is performed')
        ids.add(offer_id)
        # Optional declarations are used only for conservative Bristol
        # financial what-if constraints. They do NOT certify the provider,
        # recipient, scholarship eligibility, or an actual award.
        provider = raw.get('provider')
        award_kind = raw.get('award_kind')
        if provider is not None and provider not in ('university_of_bristol', 'external', 'other'):
            raise FinancialPlanError(f'funding[{i}].provider is not supported')
        if award_kind is not None and award_kind not in ('tuition_discount', 'living_stipend', 'other'):
            raise FinancialPlanError(f'funding[{i}].award_kind is not supported')
        if (provider == 'university_of_bristol' and award_kind == 'tuition_discount'
                and offer_id != bristol_alumni_discount_id):
            bristol_university_tuition_discounts.add(offer_id)
        if offer_id == bristol_alumni_discount_id and (provider != 'university_of_bristol'
                                                        or award_kind != 'tuition_discount'):
            raise FinancialPlanError('Bristol Alumni Discount must be identified as a University of Bristol tuition discount')
        status = raw.get('status')
        if status not in ('awarded', 'prospective'):
            raise FinancialPlanError(f'funding[{i}].status must be awarded or prospective')
        component = raw.get('component', 'all')
        if component not in (*COMPONENTS, 'all'):
            raise FinancialPlanError(f'funding[{i}].component is not supported')
        composite = raw.get('component_amounts')
        package_option = raw.get('package_option')
        if composite is not None:
            if offer_id not in RESEARCH_COMPOSITE_FUNDING and offer_id != MAASTRICHT_PACKAGE:
                raise FinancialPlanError('component_amounts requires a source-reviewed research package ID')
            if 'amount' in raw or 'component' in raw:
                raise FinancialPlanError('Use either component_amounts or amount/component, never both')
            if (not isinstance(composite, dict) or not composite or
                    any(k not in ('tuition', 'living') for k in composite)):
                raise FinancialPlanError('Research composite supports only named tuition and living amounts')
            if offer_id == MELBOURNE_GRADUATE_RESEARCH_ALTERNATIVE_PACKAGES:
                if package_option != 'stipend_and_fee_offset' or set(composite) != {'tuition', 'living'}:
                    raise FinancialPlanError('Melbourne combined support requires verified stipend_and_fee_offset package')
            elif package_option is not None:
                raise FinancialPlanError('Do not assign an unverified package option')
            composite = {k: money(v, f'funding[{i}].component_amounts.{k}')
                         for k, v in composite.items()}
            if not any(composite.values()):
                raise FinancialPlanError('Composite scholarship amounts must include a positive amount')
            if offer_id == 'oxford_clarendon_scholarship' and set(composite) != {'tuition', 'living'}:
                raise FinancialPlanError('Clarendon composite requires tuition plus living support')
            if offer_id in NUS_RESEARCH_APPROVAL_REQUIRED and set(composite) != {'tuition', 'living'}:
                raise FinancialPlanError('NUS research composite requires tuition plus stipend support')
            if offer_id == MAASTRICHT_PACKAGE:
                if set(composite) != {'tuition', 'living'}:
                    raise FinancialPlanError('Maastricht package requires separately declared tuition and living amounts')
                if currency != 'EUR':
                    raise FinancialPlanError('Maastricht package requires EUR, without automatic conversion')
            _validate_official_composite_scope(offer_id, package_option)
        elif offer_id == MAASTRICHT_PACKAGE and component not in ('tuition', 'living'):
            raise FinancialPlanError('Maastricht tuition and living components must be modeled separately; no unrestricted cash')
        elif package_option is not None:
            raise FinancialPlanError('package_option is only supported for reviewed composite funding')
        if offer_id in (GRIFFITH_TUITION_ONLY | BRISTOL_THINK_BIG_TUITION_ONLY | RELEASED_COURSEWORK_TUITION_ONLY) and component != 'tuition':
            raise FinancialPlanError(
                f'{offer_id} is tuition-only under its official scholarship terms; '
                'set component to tuition. Amount remains user-provided.'
            )
        if offer_id == GRIFFITH_GUPRS_STIPEND and component != 'living':
            raise FinancialPlanError(
                'griffith_guprs is a living-cost stipend, not a tuition fee offset; '
                'set component to living. The amount must cover the declared study period.'
            )
        if offer_id == GRIFFITH_GUIPRS_FEE_OFFSET and component != 'tuition':
            raise FinancialPlanError(
                'griffith_guiprs is a tuition fee offset, not a living stipend; '
                'set component to tuition. Ancillary insurance and student fees '
                'are described in scholarship benefits, not inferred as unrestricted cash.'
            )
        if offer_id == MONASH_MGS_LIVING_ONLY and component != 'living':
            raise FinancialPlanError(
                'Monash Graduate Scholarship (MGS) is a living stipend, not an '
                'automatic tuition waiver or unrestricted award. Model any separately '
                'verified tuition scholarship as its own distinct offer.'
            )
        if offer_id == MONASH_MITS_TUITION_ONLY and component != 'tuition':
            raise FinancialPlanError(
                'Monash International Tuition Scholarship (MITS) covers tuition and named single OSHC, not a living stipend. '
                'This single-component calculator models its tuition amount only; do not include OSHC in the tuition amount.'
            )
        if (composite is None and offer_id == MELBOURNE_GRADUATE_RESEARCH_ALTERNATIVE_PACKAGES
                and component not in ('tuition', 'living')):
            raise FinancialPlanError(
                'Melbourne Graduate Research Scholarships have alternative fee-offset-only '
                'and stipend-plus-fee packages. The catalog name alone cannot authorize '
                'an unrestricted all-cost award. Enter a specific verified component and '
                'amount for a financial what-if; this does not verify an actual award.'
            )
        offers.append({'id': offer_id, 'status': status,
                       'component': component, 'component_amounts': composite,
                       'amount': (sum(composite.values(), Decimal('0')) if composite is not None
                                  else money(raw.get('amount'), f'funding[{i}].amount'))})
    mode = payload.get('stacking_assumption', 'unverified')
    if mode not in ('unverified', 'assume_permitted'):
        raise FinancialPlanError('stacking_assumption must be unverified or assume_permitted')
    # NUS Science & Technology disallows concurrent funding; International
    # and ASEAN require prior university approval. This calculator cannot
    # verify an approval, hence must not simulate an officially allowed stack.
    if mode == 'assume_permitted' and len(ids) > 1 and (ids & NUS_FRESHMEN_SCHOLARSHIPS):
        raise FinancialPlanError(
            'NUS freshmen scholarship stacking is not automatically permitted: '
            'Science & Technology prohibits concurrent awards, while NUS '
            'International and ASEAN require prior university approval. '
            'Compare single-award scenarios; a user assumption is not proof '
            'of permission.'
        )
    if mode == 'assume_permitted' and len(ids) > 1 and (ids & NUS_RESEARCH_APPROVAL_REQUIRED):
        raise FinancialPlanError(
            'NUS research scholarships require prior university approval for concurrent '
            'scholarships, fellowships or allowances. A user stacking assumption '
            'is not official NUS permission; compare single-award scenarios.'
        )
    # Official Academic Merit terms explicitly replace the 20% deduction
    # with a higher-valued Griffith scholarship, rather than stacking both.
    # An arbitrary amount cannot be interpreted as a comparable percentage,
    # so reject this ungrounded combined scenario instead of choosing a winner.
    if mode == 'assume_permitted' and GRIFFITH_TUITION_ONLY.issubset(ids):
        raise FinancialPlanError(
            'Griffith Academic Merit cannot be stacked with the higher-value '
            'Griffith Vice Chancellor scholarship. Compare single-award '
            'scenarios separately instead.'
        )
    # These catalog entries are related Think Big offers, not independent
    # unlimited grants. The 2027/28 terms prohibit combining University-funded
    # tuition discounts. Reject even user-assumed stacking of two Think Big IDs.
    if mode == 'assume_permitted' and BRISTOL_THINK_BIG_TUITION_ONLY.issubset(ids):
        raise FinancialPlanError(
            'Bristol Think Big tuition discounts cannot be combined with another '
            'University-funded tuition discount. Compare alternatives separately.'
        )
    # Official Bristol Think Big 2027/28 terms, Awards 10-11:
    # other University-funded tuition discounts cannot be combined with
    # Think Big, except the Alumni Discount. A living stipend is distinct;
    # external fee funding is capped by remaining tuition in _allocations.
    # This check concerns FINANCIAL scenarios only, never Prolog eligibility.
    if (mode == 'assume_permitted' and (ids & BRISTOL_THINK_BIG_TUITION_ONLY)
            and (bristol_university_tuition_discounts - BRISTOL_THINK_BIG_TUITION_ONLY)):
        raise FinancialPlanError(
            'Bristol Think Big cannot be combined with another University of Bristol '
            'tuition discount, except the Alumni Discount. Compare the awards separately.'
        )
    unsw_pair = mode == 'assume_permitted' and {UNSW_ISA, UNSW_SCIENTIA} <= ids
    if unsw_pair:
        from .verified_catalog import get_verified_sources
        refs = [r for r in get_verified_sources() if r.get('id') == UNSW_ISA_FAQ]
        if (len(refs) != 1 or refs[0].get('url') != UNSW_ISA_FAQ_URL or
                refs[0].get('status') != 'official_source_reviewed' or refs[0].get('source_type') != 'official_university_website'):
            raise FinancialPlanError('UNSW residual tuition rule lacks registered official source')
        if ids != {UNSW_ISA, UNSW_SCIENTIA} or currency != 'AUD' or payload.get('unsw_isa_cycle') != '2027':
            raise FinancialPlanError('UNSW combination requires only these two awards, AUD and a declared 2027 commencement matching the reviewed Scientia cohort')
        isa = next(o for o in offers if o['id'] == UNSW_ISA)
        scientia = next(o for o in offers if o['id'] == UNSW_SCIENTIA)
        if scientia['amount'] != Decimal('20000') or scientia['amount'] >= costs['tuition']:
            raise FinancialPlanError('UNSW ISA cannot be combined with full tuition Scientia; only the AUD 20,000 partial annual option with remaining tuition is modeled')
        if isa['amount'] != (costs['tuition'] * Decimal('0.20')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):
            raise FinancialPlanError('Enter ISA as 20% of gross annual tuition; the calculator applies it to residual tuition in the combined scenario')
        isa['isa_residual'] = True
    # Explicit 2027 standard concurrent-award scenario only. This is NOT the
    # separate packaged GUIPRS application requiring independent sponsorship.
    griffith_cycle = payload.get('griffith_standard_cycle')
    griffith_pair = griffith_cycle not in (None, '')
    if griffith_pair:
        from .verified_catalog import get_verified_sources, get_verified_scholarships
        refs = [r for r in get_verified_sources() if r.get('id') == GRIFFITH_PAIR_SOURCE]
        if (len(refs) != 1 or refs[0].get('url') != GRIFFITH_PAIR_URL or refs[0].get('status') != 'official_source_reviewed'
                or refs[0].get('source_type') != 'official_provider_or_government_listing'):
            raise FinancialPlanError('Griffith standard concurrent-award rule lacks registered official source')
        if griffith_cycle != '2027' or mode != 'assume_permitted' or ids != GRIFFITH_STANDARD_PAIR or currency != 'AUD':
            raise FinancialPlanError('Griffith standard concurrent-award scenario requires only GUIPRS and GUPRS, AUD, 2027 and explicit combination choice')
        # The published full-time 2027 stipend is not independent sponsorship.
        # Require the matching catalog rate, and match the entered tuition bill.
        record = next((r for r in get_verified_scholarships() if r.get('id') == GRIFFITH_GUPRS_STIPEND), {})
        rates = (record.get('funding_details') or {}).get('stipend', {}).get('rates', [])
        if not any(r.get('rate_year') == 2027 and r.get('study_load') == 'full_time' and r.get('amount') == 38500 for r in rates):
            raise FinancialPlanError('Griffith 2027 full-time stipend reference unavailable')
        living = next(o for o in offers if o['id'] == GRIFFITH_GUPRS_STIPEND)
        fee = next(o for o in offers if o['id'] == GRIFFITH_GUIPRS_FEE_OFFSET)
        if living['amount'] != Decimal('38500') or 'tuition' not in costs_input or costs['tuition'] <= 0 or fee['amount'] != costs['tuition']:
            raise FinancialPlanError('Enter 2027 full-time stipend AUD 38,500 and the declared annual tuition amount as GUIPRS offset')
    awarded = [o for o in offers if o['status'] == 'awarded']
    all_offers = offers
    solve = (lambda subset: _allocations(costs, budget, subset)) if mode == 'assume_permitted' else (
        lambda subset: _best_single(costs, budget, subset))
    baseline = solve(awarded)
    hypothetical = solve(all_offers)
    return {
        'scope': 'user_supplied_financial_scenarios_NOT_eligibility_or_award_verification',
        'currency': currency,
        'time_basis': 'entire_period_user_entered',
        'total_cost': fmt(sum(costs.values(), Decimal('0'))),
        'omitted_cost_components': [k for k in COMPONENTS if k not in costs_input],
        'cost_scope': 'partial_declared_costs' if any(k not in costs_input for k in COMPONENTS) else 'all_components_user_declared',
        'personal_budget': fmt(budget),
        'stacking_assumption': mode,
        'current_awards_user_reported': baseline,
        'hypothetical_including_prospective_awards': hypothetical,
        'prospective_award_count': len(all_offers) - len(awarded),
        'stacking_not_verified': len(offers) > 1,
        'reviewed_combination_rule': ({'source_id': UNSW_ISA_FAQ, 'source_url': UNSW_ISA_FAQ_URL, 'cycle': payload.get('unsw_isa_cycle'), 'scope': 'ISA 20% of remaining tuition after partial Scientia; award status and all other conditions not verified'} if unsw_pair else {'source_id': GRIFFITH_PAIR_SOURCE, 'source_url': GRIFFITH_PAIR_URL, 'cycle': '2027', 'scope': 'Standard GUIPRS tuition offset plus separate GUPRS living stipend may be held concurrently; hypothetical only, NOT the independent sponsorship packaged application route'} if griffith_pair else None),
        'eligible_or_awarded_by_scholarpath': False,
        'warnings': [
            'All costs and award amounts are user supplied; ScholarPath has not verified offers or award decisions.',
            'Amounts must use one currency and cover the same entire study period; no FX or cost estimation is performed.',
            ('Reviewed standard Griffith concurrent-award scenario; receipt and individual award conditions remain unverified. Not independent sponsorship or automatic package eligibility.'
             if griffith_pair else 'Multiple awards were combined only under a USER ASSUMPTION; official award stacking policy is NOT verified.'
             if mode == 'assume_permitted' else
             'Only the best single award is counted per scenario because award combinations are NOT verified.'),
            'Prospective awards are shown only in a hypothetical scenario, never as guaranteed funding.',
            'SWI-Prolog eligibility and admission are independent of this financial arithmetic.',
            'Composite research packages are user-supplied hypothetical tuition/living allocations; neither the listed package nor its amount certifies an award.',
            *(['Omitted cost components are unknown; total and gap cover declared costs only, not full financial feasibility.']
              if any(k not in costs_input for k in COMPONENTS) else []),
        ],
    }
