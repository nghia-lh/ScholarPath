"""Fail-closed source scope for the five-release Research MVP (Batch 242).

The two NUS and four Oxford selected routes are officially full-time.
Contradictions in applicant mode do not become positive bounded policy claims.
"""
import pytest
from backend.app.nus_bounded_initial_release import evaluate_nus_bounded_initial, POLICIES
from backend.app.oxford_bounded_initial_release import evaluate_oxford_bounded_initial


@pytest.mark.parametrize('sid', list(POLICIES))
@pytest.mark.parametrize('field,value', [
    ('research_study_mode', 'part_time'),
    ('research_study_mode', 'hybrid'),
    ('is_full_time_study', False),
])
def test_nus_part_time_claim_cannot_unlock_full_time_scope(sid, field, value, monkeypatch):
    from backend.app import nus_bounded_initial_release as mod
    # The contradiction must be stopped before any Prolog evaluation.
    monkeypatch.setattr(mod, 'evaluate_verified_tree', lambda *args, **kw: pytest.fail('should not evaluate out-of-scope route'))
    p = {'nationality': 'Vietnam', 'degree_level': 'phd',
         'nus_entry_cycle': '2026/27',
         'selected_verified_programme_id': 'nus_computing_phd_computer_science_2026_27',
         field: value}
    result = evaluate_nus_bounded_initial(sid, p)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'conflicting_full_time_programme_claim'
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['catalog_wide_release'] is False


@pytest.mark.parametrize('field,value', [
    ('research_study_mode', 'part_time'),
    ('research_study_mode', 'hybrid'),
    ('is_full_time_study', False),
])
def test_oxford_part_time_claim_cannot_unlock_four_full_time_routes(field, value, monkeypatch):
    from backend.app import oxford_bounded_initial_release as mod
    monkeypatch.setattr(mod, 'assess_selected_oxford_course', lambda *args: pytest.fail('out of scope must not evaluate'))
    p = {'oxford_entry_cycle': '2027/28', 'preferred_course_code': 'RD_CN1',
         'degree_level': 'phd', field: value}
    result = evaluate_oxford_bounded_initial(p)
    assert result['status'] == 'unknown'
    assert result['evaluation_performed'] is False
    assert result['reason'] == 'conflicting_full_time_course_claim'
    assert result['overall_catalog_scholarship_eligibility'] == 'unknown'
    assert result['catalog_wide_release'] is False


@pytest.mark.parametrize('sid,programme,campus', [
    ('monash_graduate_scholarship', 'monash_it_phd_0190_2027', 'Clayton'),
    ('melbourne_graduate_research_2026_review', 'melbourne_phd_engineering_it_2027', 'Parkville'),
])
def test_australian_full_time_selected_route_cannot_conflict_with_declared_mode(sid, programme, campus, monkeypatch):
    from backend.app import research_it_2027_initial_release as mod
    monkeypatch.setattr(mod, 'evaluate_verified_tree', lambda *args, **kw: pytest.fail('no Prolog for contradicting route'))
    profile = {
        'research_entry_cycle': '2027', 'selected_verified_programme_id': programme,
        'nationality': 'Vietnam', 'degree_level': 'phd',
        'research_study_mode': 'full_time', 'research_campus': campus,
        'is_currently_enrolled_research': False, 'is_deferred_research': False,
        'is_full_time_study': False,
    }
    out = mod.evaluate_research_it_bounded_initial(sid, profile)
    assert out['status'] == 'unknown'
    assert out['evaluation_performed'] is False
    assert out['catalog_wide_release'] is False
    assert out['overall_catalog_scholarship_eligibility'] == 'unknown'
