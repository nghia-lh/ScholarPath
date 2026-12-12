from backend.app.research_official_funding_reference import official_research_application_award_terms
from backend.app.nus_bounded_initial_release import bounded_nus_scope_info
from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info


def test_nus_dated_award_terms_are_exposed_without_promoting_release():
    info = bounded_nus_scope_info('nus_research_scholarship')
    terms = info['official_application_award_terms']
    reference = terms['award_conditions_reference']
    assert reference['document_version'] == '2025-10-30'
    assert reference['international_assistantship_total_hours'] == {'phd': 416, 'two_year_research_master': 156, 'one_year_research_master': 78}
    assert reference['stage'] == 'after_award_only'
    assert reference['eligibility_rule'] is False
    assert reference['additional_stipend_conditional'] is True
    assert info['catalog_wide_release'] is False
    assert terms['award_received'] == 'not_determined'


def test_nus_reference_not_generalized_to_asean():
    assert 'award_conditions_reference' not in official_research_application_award_terms('nus_asean_research_scholarship')


def test_oxford_scheme_modes_are_not_course_verification():
    info = released_oxford_initial_policy_info()
    terms = info['official_application_award_terms']
    assert terms['scheme_scope_reference']['study_modes'] == ['full_time', 'part_time']
    assert terms['scheme_scope_reference']['not_a_verified_course_registry'] is True
    assert terms['admission_offer_conditions_still_apply'] is True
    assert info['catalog_wide_release'] is False
    assert info['course_count'] == 4
