"""Regression checks for source-attributed funding terms; never tests eligibility."""
from copy import deepcopy

from backend.app.knowledge_base_validator import collect_funding_errors, audit_all_scholarship_funding
from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources, source_ids_for_target


def _catalog():
    return {item['id']: item for item in get_verified_scholarships()}


def _check(award):
    known = {source['id'] for source in get_verified_sources()}
    return collect_funding_errors(award, known, award['id'])


def test_funding_is_not_assumed_for_other_scholarships():
    scholarships = _catalog()
    assert len(scholarships) == 54
    # This is a growing catalog: adding verified funding terms must not break
    # a regression test by exceeding the initial seven documented awards.
    initial_verified = {
        'mext_undergraduate',
        'mext_research_students',
        'gks_undergraduate',
        'gks_graduate',
        'nus_research_scholarship',
        'nus_asean_research_scholarship',
        'monash_international_tuition_scholarship',
    }
    assert initial_verified <= {
        sid for sid, award in scholarships.items() if award.get('funding_details')
    }
    assert all(not _check(award) for sid,award in scholarships.items() if sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    # Funding coverage must not release scholarship eligibility.
    assert all(award['verification']['eligibility_automation_ready'] is False
               for sid,award in scholarships.items() if sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_full_tuition_and_full_cost_of_living_are_different():
    scholarships = _catalog()
    for sid in ('nus_research_scholarship', 'nus_asean_research_scholarship',
                'monash_international_tuition_scholarship'):
        details = scholarships[sid]['funding_details']
        assert details['tuition'] == {'coverage': 'full_waiver', 'percent': 100}
        assert details['coverage_class'] != 'fully_funded'
        assert details['review_status'] == 'verified_components_not_full_cost_of_living_guarantee'
    assert 'stipend' not in scholarships['monash_international_tuition_scholarship']['funding_details']


def test_nus_rates_are_scoped_by_degree_and_citizenship():
    details = _catalog()['nus_research_scholarship']['funding_details']
    rates = {(r['degree'], r['citizenship']): r['amount'] for r in details['stipend']['rates']}
    assert rates[('phd', 'international')] == 3000
    assert rates[('research_master', 'international')] == 2900
    assert len(rates) == 6
    assert details['stipend']['currency'] == 'SGD'
    asean = _catalog()['nus_asean_research_scholarship']['funding_details']
    assert asean['additional_stipend']['condition'] == 'after_passing_phd_qualifying_examination'
    assert asean['additional_stipend']['amount'] == 500


def test_source_ids_are_attached_to_scholarship():
    catalog = _catalog()
    known = {source['id'] for source in get_verified_sources()}
    for award in catalog.values():
        details = award.get('funding_details')
        if details:
            assert set(details['source_ids']) <= set(source_ids_for_target(award))
            assert set(details['source_ids']) <= known


def test_rejects_bad_percentage_and_invented_amount():
    award = deepcopy(_catalog()['nus_research_scholarship'])
    award['funding_details']['tuition']['percent'] = 110
    assert any('percent' in issue for issue in _check(award))
    award['funding_details']['tuition']['percent'] = 100
    award['funding_details']['stipend']['rates'][0]['amount'] = -1
    assert any('amount' in issue for issue in _check(award))


def test_rejects_unowned_source_and_duplicate_rate():
    award = deepcopy(_catalog()['nus_research_scholarship'])
    award['funding_details']['source_ids'] = ['src_mext']
    assert any('unowned' in issue for issue in _check(award))
    award['funding_details']['source_ids'] = ['src_nus_research']
    award['funding_details']['stipend']['rates'].append(deepcopy(award['funding_details']['stipend']['rates'][0]))
    assert any('duplicate degree/citizenship' in issue for issue in _check(award))


def test_seven_more_official_funding_records_retain_distinct_tuition_terms():
    awards = _catalog()
    expected = {
        'deakin_international_20_merit': 20,
        'deakin_international_excellence': 25,
        'griffith_international_academic_merit': 20,
        'griffith_vice_chancellor_international': 50,
        'unsw_international_student_award': 20,
    }
    for sid, percent in expected.items():
        details = awards[sid]['funding_details']
        assert details['tuition']['percent'] == percent
        assert details['coverage_class'] == 'partial_tuition'
        assert details['source_ids']
        assert 'stipend' not in details
        assert not _check(awards[sid])
    assert len([x for x in awards.values() if x.get('funding_details')]) >= 14


def test_anu_and_unsw_alternative_offers_are_not_conflated():
    awards = _catalog()
    anu = awards['anu_chancellors_international_scholarship']['funding_details']
    options = {o['option_id']: o for o in anu['award_options']}
    assert {o['tuition']['percent'] for o in options.values()} == {25, 50}
    assert 'tuition' not in anu  # Never assume a single award before category/merit checks.
    unsw = awards['unsw_international_scientia_coursework']['funding_details']
    options = {o['option_id']: o for o in unsw['award_options']}
    assert options['full_tuition']['tuition']['percent'] == 100
    grant = options['annual_20000_aud']['fixed_tuition_contribution']
    assert grant == {'amount': 20000, 'currency': 'AUD', 'frequency': 'annual'}
    assert 'tuition' not in unsw
    assert not _check(awards['anu_chancellors_international_scholarship'])
    assert not _check(awards['unsw_international_scientia_coursework'])


def test_validator_rejects_corrupted_alternative_offers():
    awards = _catalog()
    anu = deepcopy(awards['anu_chancellors_international_scholarship'])
    anu['funding_details']['award_options'][1]['tuition']['percent'] = 150
    assert any('invalid tuition percent' in x for x in _check(anu))
    unsw = deepcopy(awards['unsw_international_scientia_coursework'])
    unsw['funding_details']['award_options'][1]['fixed_tuition_contribution']['amount'] = -20000
    assert any('invalid fixed contribution' in x for x in _check(unsw))
    unsw = deepcopy(awards['unsw_international_scientia_coursework'])
    unsw['funding_details']['tuition'] = {'coverage':'full_waiver','percent':100}
    assert any('cannot coexist' in x for x in _check(unsw))


def test_1c4d42_funding_coverage_accounts_for_all_54_without_fabricated_completion():
    awards = list(_catalog().values())
    coverage = audit_all_scholarship_funding(awards)
    assert coverage['total_scanned'] == 54
    assert len(coverage['status_by_scholarship']) == 54
    assert coverage['documented_components'] >= 18
    assert coverage['unresolved_no_structured_terms'] == 54 - coverage['documented_components']
    assert all(coverage['status_by_scholarship'][sid] == 'documented_components_not_exhaustive'
               for sid in ('jasso_honors', 'oxford_clarendon_scholarship',
                           'oxford_reach_undergraduate', 'uq_international_excellence_coursework'))
    assert coverage['all_terms_verified'] == 0
    assert set(coverage['status_by_scholarship']) == {a['id'] for a in awards}
    assert all('not_exhaustive' in state or state.startswith('unresolved')
               for state in coverage['status_by_scholarship'].values())


def test_1c4d42_four_new_official_funding_terms_and_scope():
    awards = _catalog()
    jasso = awards['jasso_honors']['funding_details']
    assert {x['degree']: x['amount'] for x in jasso['stipend']['rates']} == {
        'graduate_or_undergraduate': 48000, 'japanese_language_institute': 30000}
    assert jasso['award_duration']['months_options'] == [6, 12]
    assert 'tuition' not in jasso  # stipend is not a tuition waiver
    clarendon = awards['oxford_clarendon_scholarship']['funding_details']
    assert clarendon['tuition']['percent'] == 100
    assert 'stipend' not in clarendon  # historic rate not silently carried into 2027
    assert clarendon['award_duration']['continuation_charges'] == 'not_covered'
    reach = awards['oxford_reach_undergraduate']['funding_details']
    assert reach['tuition']['percent'] == 100
    assert reach['other_components'][0]['coverage'] == 'one_return_air_fare_per_year'
    assert 'stipend' not in reach  # no invented living grant amount
    uq = awards['uq_international_excellence_coursework']['funding_details']
    assert uq['tuition']['percent'] == 25
    assert uq['coverage_class'] == 'partial_tuition'
    for sid in ('jasso_honors','oxford_clarendon_scholarship','oxford_reach_undergraduate','uq_international_excellence_coursework'):
        assert not _check(awards[sid])
        assert awards[sid]['verification']['eligibility_automation_ready'] is False


def test_1c4d42_funding_audit_never_converts_unreviewed_award_into_no_funding():
    awards = list(_catalog().values())
    target = next(a for a in awards if a['id'] == 'beijing_government_scholarship')
    assert target.get('funding_details') is None
    coverage = audit_all_scholarship_funding(awards)
    assert coverage['status_by_scholarship']['beijing_government_scholarship'] == 'unresolved_no_structured_terms'


def test_1c4d46_nus_asean_undergraduate_funding_is_subsidised_not_gross_tuition():
    awards = _catalog()
    details = awards['nus_asean_undergraduate']['funding_details']
    assert details['tuition']['percent'] == 100
    assert details['tuition']['base'] == 'subsidised_tuition_after_moe_tuition_grant'
    assert details['stipend']['rates'] == [{'degree': 'bachelor', 'citizenship': 'eligible_asean', 'amount': 5800}]
    components = {x['type']: x['amount'] for x in details['other_components']}
    assert components == {'computer_allowance': 1750, 'accommodation_allowance': 3000}
    assert details['coverage_class'] != 'fully_funded'
    assert any('MOE Tuition Grant' in s for s in details['limitations'])
    assert not _check(awards['nus_asean_undergraduate'])
    assert awards['nus_asean_undergraduate']['verification']['eligibility_automation_ready'] is False


def test_1c4d46_helsinki_salaried_doctoral_position_is_not_tuition_waiver():
    awards = _catalog()
    details = awards['helsinki_funded_doctoral_researcher']['funding_details']
    assert details['employment_support']['type'] == 'paid_doctoral_researcher_employment_contract'
    assert details['employment_support']['salary_amount'] == 'unknown_per_position_contract'
    assert 'tuition' not in details and 'stipend' not in details
    assert not _check(awards['helsinki_funded_doctoral_researcher'])
    assert awards['helsinki_funded_doctoral_researcher']['verification']['eligibility_automation_ready'] is False


def test_1c4d46_funding_audit_scans_all_54_and_ignores_unreviewed_as_zero():
    awards = _catalog()
    assert len(awards) == 54
    audit = audit_all_scholarship_funding(list(awards.values()))
    assert audit['total_scanned'] == 54
    assert audit['documented_components'] >= 25
    assert audit['unresolved_no_structured_terms'] == 54 - audit['documented_components']
    assert audit['all_terms_verified'] == 0
    assert audit['status_by_scholarship']['nus_asean_undergraduate'] == 'documented_components_not_exhaustive'
    assert audit['status_by_scholarship']['helsinki_funded_doctoral_researcher'] == 'documented_components_not_exhaustive'
    assert audit['status_by_scholarship']['daad_stem'] == 'documented_components_not_exhaustive'


def test_1c4d47_daad_three_official_schemes_have_source_scoped_rates():
    awards = _catalog()
    expected = {'daad_master_studies': 'src_daad_master',
                'daad_stem': 'src_daad_stem', 'daad_epos': 'src_daad_epos'}
    for sid, source_id in expected.items():
        award = awards[sid]
        d = award['funding_details']
        assert d['source_ids'] == [source_id]
        assert d['stipend']['currency'] == 'EUR'
        assert d['stipend']['frequency'] == 'monthly'
        assert any(rate['amount'] == 992 and rate['degree'] == 'master' for rate in d['stipend']['rates'])
        assert d['coverage_class'] != 'fully_funded'
        assert d['review_status'] == 'verified_components_not_exhaustive'
        assert award['verification']['eligibility_automation_ready'] is False
        assert not _check(award)
    assert awards['daad_master_studies']['funding_details']['tuition']['coverage'] == 'not_covered_by_daad'
    assert awards['daad_stem']['funding_details']['tuition']['coverage'] == 'not_covered_by_daad'
    assert 'tuition' not in awards['daad_epos']['funding_details']


def test_1c4d47_daad_doctoral_rate_is_scoped_not_added_to_graduate_rate():
    d = _catalog()['daad_epos']['funding_details']
    rates = {r['degree']: r for r in d['stipend']['rates']}
    assert rates['master']['amount'] == 992
    assert rates['phd']['amount'] == 1400
    assert rates['phd']['effective_from'] == '2026-02'
    assert d['award_duration']['maximum_months'] == 42
    assert any('exceptional' in s for s in d['limitations'])


def test_1c4d47_entire_funding_catalog_has_no_false_completion():
    audit = audit_all_scholarship_funding(list(_catalog().values()))
    assert audit['total_scanned'] == 54
    assert len(audit['status_by_scholarship']) == 54
    assert audit['documented_components'] >= 25
    assert audit['unresolved_no_structured_terms'] == 54 - audit['documented_components']
    assert audit['all_terms_verified'] == 0
    assert all(audit['status_by_scholarship'][x] == 'documented_components_not_exhaustive'
               for x in ('daad_master_studies', 'daad_stem', 'daad_epos'))


def test_1c4d49_funding_catalog_expands_without_reclassifying_renewal_as_entry():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    scholarships = json.loads((root/'data/verified/scholarships.json').read_text())
    reviews = json.loads((root/'reports/requirement_reviews.json').read_text())
    assert len(scholarships) == len(reviews) == 54
    assert sum(bool(x.get('funding_details')) for x in scholarships) >= 26
    nus = next(x for x in scholarships if x['id']=='nus_international_undergraduate')
    assert nus['funding_details']['tuition']['base']=='subsidised_tuition_after_moe_tuition_grant'
    assert not any(x.get('field') == 'gpa' for x in reviews[nus['id']]['requirements'])


def test_1c4d50_three_new_funding_awards_are_official_and_cycle_scoped():
    awards = _catalog()
    science = awards['nus_science_technology_undergraduate']['funding_details']
    assert science['tuition']['base'] == 'subsidised_tuition_after_moe_tuition_grant'
    assert science['stipend']['rates'][0]['amount'] == 6000
    assert {c['type'] for c in science['other_components']} == {
        'computer_allowance','settling_in_allowance','accommodation_allowance','travel_allowance'}
    assert any('renewal condition' in x for x in science['limitations'])
    masters = awards['nus_asean_masters_coursework']['funding_details']
    assert masters['tuition']['percent'] == 100
    assert masters['coverage_class'] == 'full_tuition_only'
    assert 'stipend' not in masters
    assert any('Semester 2' in x for x in masters['limitations'])
    research = awards['bristol_think_big_research_masters']['funding_details']
    assert 'September 2027' in research['policy_scope']
    assert {x['fixed_tuition_contribution']['amount'] for x in research['award_options']} == {6500,13000}
    assert 'tuition' not in research and 'stipend' not in research
    assert research['award_duration']['coverage'] == 'first_year_only'
    for sid in ('nus_science_technology_undergraduate','nus_asean_masters_coursework','bristol_think_big_research_masters'):
        assert not _check(awards[sid])
        assert awards[sid]['verification']['eligibility_automation_ready'] is False

def test_1c4d50_funding_audit_scans_all_54_and_still_fails_closed():
    coverage = audit_all_scholarship_funding(list(_catalog().values()))
    assert coverage['total_scanned'] == 54
    assert coverage['documented_components'] >= 29
    assert coverage['all_terms_verified'] == 0
    assert coverage['unresolved_no_structured_terms'] == 54 - coverage['documented_components']


def test_1c4d54_three_research_funding_awards_are_not_misclassified_as_full_package():
    awards = _catalog()
    griffith_stipend = awards['griffith_guprs']['funding_details']
    griffith_fee = awards['griffith_guiprs']['funding_details']
    monash = awards['monash_rtp_stipend']['funding_details']
    assert griffith_stipend['tuition']['coverage'] == 'not_covered_by_this_award'
    assert griffith_stipend['stipend']['currency'] == 'AUD'
    assert griffith_stipend['stipend']['frequency'] == 'annual'
    assert {rate['amount'] for rate in griffith_stipend['stipend']['rates']} == {38500}
    assert {rate['rate_year'] for rate in griffith_stipend['stipend']['rates']} == {2027}
    assert griffith_fee['tuition'] == {'coverage': 'full_waiver', 'percent': 100}
    assert 'stipend' not in griffith_fee
    assert griffith_fee['award_duration']['research_master_years_max'] == 2
    assert griffith_fee['award_duration']['phd_years_max'] == 3
    assert monash['tuition']['coverage'] == 'separate_award_needed_for_international_student'
    assert {rate['amount'] for rate in monash['stipend']['rates']} == {41100}
    assert {rate['rate_year'] for rate in monash['stipend']['rates']} == {2027}
    for sid in ('griffith_guprs', 'griffith_guiprs', 'monash_rtp_stipend'):
        assert not _check(awards[sid])  # no automatically combined full funding
        assert awards[sid]['verification']['eligibility_automation_ready'] is (sid != 'monash_rtp_stipend')
        assert awards[sid]['funding_details']['coverage_class'] != 'fully_funded'
    audit = audit_all_scholarship_funding(list(awards.values()))
    assert audit['total_scanned'] == 54
    assert audit['documented_components'] >= 32
    assert audit['all_terms_verified'] == 0
    assert audit['unresolved_no_structured_terms'] == 54 - audit['documented_components']


def test_1c4d55_monash_merit_fixed_award_preserves_historical_cohort():
    awards = _catalog()
    d = awards['monash_international_merit_undergraduate']['funding_details']
    assert d['coverage_class'] == 'fixed_grant'
    assert d['fixed_award']['amount'] == 15000
    assert d['fixed_award']['awarded_from_year'] == 2026
    assert d['historical_award']['amount'] == 10000
    assert d['historical_award']['awarded_before_year'] == 2026
    assert 'tuition' not in d and 'stipend' not in d
    # Funding must cite its own official award source; general 2027 staff terms
    # may support eligibility but must not be misattributed as funding evidence.
    assert d['source_ids'] == ['src_monash_international_merit_undergraduate']
    assert set(d['source_ids']).issubset(awards['monash_international_merit_undergraduate']['source_ids'])
    assert not _check(awards['monash_international_merit_undergraduate'])
    assert awards['monash_international_merit_undergraduate']['verification']['eligibility_automation_ready'] is True
    audit = audit_all_scholarship_funding(list(awards.values()))
    assert audit['total_scanned'] == 54 and audit['documented_components'] >= 33
    assert audit['all_terms_verified'] == 0


# 1C.4d.56 — five provider-backed funding packages, all 54 audited by existing validator.
def test_1c4d56_research_and_erasmus_funding_packages_are_not_conflated():
    awards = _catalog()
    cases = {
        'monash_graduate_scholarship': (41100, 'AUD', 2027),
        'anu_university_research_scholarship': (40475, 'AUD', 2027),
        'uq_graduate_research_school_scholarship': (39200, 'AUD', 2026),
        'unsw_rtp_international_scholarship': (39991, 'AUD', 2027),
        'erasmus_mundus_joint_masters': (1400, 'EUR', 2026),
    }
    assert len(awards) == 54
    for sid, (amount, currency, year) in cases.items():
        item = awards[sid]
        funding = item['funding_details']
        assert set(funding['source_ids']) == set(item['source_ids'])
        assert not _check(item)
        assert funding['stipend']['currency'] == currency
        assert all(r['amount'] == amount and r['rate_year'] == year
                   for r in funding['stipend']['rates'])
        assert funding['review_status'] == 'verified_components_not_exhaustive'
        assert item['verification']['eligibility_automation_ready'] is False
    assert 'full_waiver' not in str(awards['monash_graduate_scholarship']['funding_details']['tuition'])
    assert 'full_waiver' not in str(awards['anu_university_research_scholarship']['funding_details']['tuition'])
    assert awards['uq_graduate_research_school_scholarship']['funding_details']['tuition']['percent'] == 100
    assert awards['unsw_rtp_international_scholarship']['funding_details']['tuition']['percent'] == 100
    assert awards['erasmus_mundus_joint_masters']['funding_details']['tuition']['coverage'].startswith('no_tuition')
    audit = audit_all_scholarship_funding(list(awards.values()))
    assert audit['total_scanned'] == 54
    assert audit['documented_components'] >= 38
    assert audit['all_terms_verified'] == 0


def test_1c4d56_no_double_counting_erasmus_monthly_stipend_as_extra_allowances():
    details = _catalog()['erasmus_mundus_joint_masters']['funding_details']
    assert details['stipend']['frequency'] == 'monthly'
    assert details['stipend']['rates'][0]['amount'] == 1400
    assert details['award_duration']['eligible_months'] == [12, 18, 24]
    assert details['other_components'][0]['coverage'].startswith('monthly_contribution')
    assert not _check(_catalog()['erasmus_mundus_joint_masters'])


# 1C.4d.57 — independently sourced research funding; no award-level release.
def test_1c4d57_deakin_griffith_melbourne_distinct_funding_benefits():
    awards = _catalog()
    expected = {
        'deakin_rtp_research': 37450, 'deakin_dupr_research': 37450,
        'griffith_rtp_stipend': 38500,
    }
    assert len(awards) == 54
    for sid, amount in expected.items():
        details = awards[sid]['funding_details']
        assert details['stipend']['currency'] == 'AUD'
        assert {r['amount'] for r in details['stipend']['rates']} == {amount}
        assert details['review_status'] == 'verified_components_not_exhaustive'
        assert awards[sid]['verification']['eligibility_automation_ready'] is False
        assert not _check(awards[sid])
    for sid in ('deakin_rtp_research','deakin_dupr_research'):
        d=awards[sid]['funding_details']
        assert d['stipend']['rates'][0]['rate_year']==2026
        assert d['tuition']['percent']==100
        assert d['award_duration']['phd']['stipend_years']==3.5
        assert d['award_duration']['phd']['tuition_offset_years']==4
    assert awards['griffith_rtp_stipend']['funding_details']['tuition']['coverage']=='not_covered_by_this_award'
    offset=awards['griffith_rtp_international_fee_offset']['funding_details']
    assert offset['tuition']['percent']==100
    assert 'stipend' not in offset
    assert offset['award_duration']['phd_initial_years_max']==3
    assert offset['award_duration']['phd_extension_months_max']==6
    assert offset['award_duration']['phd_oshc_months_max']==57
    assert not _check(awards['griffith_rtp_international_fee_offset'])
    melbourne=awards['melbourne_graduate_research_2026_review']['funding_details']
    assert 'stipend' not in melbourne # never automatically claim all recipients have stipend
    assert len(melbourne['award_options'])==2
    assert 'stipend' not in melbourne['award_options'][0]
    assert melbourne['award_options'][1]['stipend']['rates'][0]['amount']==41100
    assert melbourne['award_options'][1]['stipend']['rates'][0]['rate_year']==2027
    assert melbourne['award_duration']['phd']['tuition_years_max']==4
    assert melbourne['award_duration']['phd']['stipend_years_max']==3.5
    assert not _check(awards['melbourne_graduate_research_2026_review'])
    coverage=audit_all_scholarship_funding(list(awards.values()))
    assert coverage['total_scanned']==54
    assert coverage['documented_components']==44
    assert coverage['all_terms_verified']==0


def test_1c4d57_official_link_source_identity_preserved_for_deakin():
    awards=_catalog()
    sources={s['id']:s for s in get_verified_sources()}
    for sid in ('deakin_rtp_research','deakin_dupr_research'):
        award=awards[sid]
        assert award['official_scholarship_url']==sources[award['official_scholarship_source_id']]['url']
        assert 'rtp-and-duprs' in award['official_scholarship_url']
        assert not _check(award)
