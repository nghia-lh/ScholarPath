"""Two independently sourced MPhil routes, not catalog-wide promotion."""
import shutil
import pytest
from backend.app import research_it_2027_initial_release as au
from backend.app import verified_catalog
from backend.app.staged_what_if import compare_bounded_what_if
from backend.app.programme_field_fit import assess_programme_field_matches


def profile(sid):
    route = au.MASTER_ROUTES[sid]
    return dict(degree_level='research_master', target_degree_level='research_master',
                research_entry_cycle='2027', selected_verified_programme_id=route['programme_id'],
                research_study_mode='full_time', research_campus=route['course_campus'],
                is_currently_enrolled_research=False, is_deferred_research=False,
                is_international_student=True, is_monash_mgs_research_at_australian_campus=True,
                meets_monash_mgs_english_proficiency=True,
                has_applied_for_melbourne_research_degree=True,
                meets_melbourne_research_course_entry_requirements=True)


@pytest.mark.parametrize('sid', [au.MONASH, au.MELBOURNE])
def test_mphil_verified_scope_and_course_sources(sid):
    route = au.MASTER_ROUTES[sid]
    scope = au.bounded_research_it_scope_info(sid, route['programme_id'])
    assert scope['official_programme_url'] == route['programme_url']
    assert scope['catalog_wide_release'] is False
    assert scope['approved_degree_levels'] == ['phd', 'research_master']
    assert route['programme_id'] in scope['approved_programme_ids']
    row = next(r for r in verified_catalog.get_verified_programs() if r['id'] == route['programme_id'])
    assert row['degree_level'] == 'research_master'
    assert row['eligibility_rules'] == []
    assert not row['funding']['scholarship_award_confirmed']


def test_mphil_shortlist_includes_both_without_admission_or_award():
    result = assess_programme_field_matches('information_technology', degree_level='research_master')
    assert {p['programme_id'] for p in result['programmes']} == {r['programme_id'] for r in au.MASTER_ROUTES.values()}
    assert all(p['admission_eligibility'] == 'not_evaluated' for p in result['programmes'])


@pytest.mark.parametrize('sid', [au.MONASH, au.MELBOURNE])
@pytest.mark.parametrize('change', [{'degree_level':'phd'}, {'research_entry_cycle':'2026'}, {'research_study_mode':'part_time'}, {'is_deferred_research':True}])
def test_wrong_route_never_becomes_a_positive_prolog_result(sid, change, monkeypatch):
    monkeypatch.setattr(au, 'evaluate_verified_tree', lambda *a, **k: pytest.fail('out-of-scope inference'))
    actual = au.evaluate_research_it_bounded_initial(sid, {**profile(sid), **change})
    assert actual['status'] == 'unknown' and actual['evaluation_performed'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('sid,field', [(au.MONASH,'meets_monash_mgs_english_proficiency'), (au.MELBOURNE,'meets_melbourne_research_course_entry_requirements')])
def test_real_mphil_prolog_and_what_if(sid, field):
    p = profile(sid)
    for fact, expected in [(True,'eligible'),(False,'ineligible'),(None,'unknown')]:
        actual = au.evaluate_research_it_bounded_initial(sid, {**p, field:fact})
        assert actual['status'] == expected
        assert actual['reasoning_engine'] == 'swi_prolog'
        assert actual['overall_catalog_scholarship_eligibility'] == 'unknown'
        assert len(actual['conditions']) == 6
    compare = compare_bounded_what_if(p, {**p, field:False}, sid)
    assert compare['baseline']['status'] == 'eligible'
    assert compare['scenario']['status'] == 'ineligible'
    assert compare['catalog_wide_release'] is False


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
def test_monash_mphil_campus_confirmation_not_invented():
    p = profile(au.MONASH)
    p.pop('is_monash_mgs_research_at_australian_campus')
    out = au.evaluate_research_it_bounded_initial(au.MONASH, p)
    assert out['status'] == 'unknown' and out['reasoning_engine'] == 'swi_prolog'
