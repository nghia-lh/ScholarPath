"""Scope reduction must never alter historical policy, Prolog, or sources."""
import pytest
from backend.app.verified_catalog import get_mvp_scope, get_verified_scholarships, search_verified_scholarships
from scripts.report_mvp_readiness import summarize

def test_partition_and_existing_catalog_unchanged():
    scope=get_mvp_scope()
    assert len(scope['primary_ids']) == 25
    assert len(scope['reserve_ids']) == 5
    assert len(scope['archived_ids']) == 24
    allids={s['id'] for s in get_verified_scholarships()}
    assert allids==set(scope['primary_ids']+scope['reserve_ids']+scope['archived_ids'])
    assert len(get_verified_scholarships()) == 54
    assert all(s.get('verification',{}).get('eligibility_automation_ready') is not True for s in get_verified_scholarships() if s['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})

@pytest.mark.parametrize('scope,expected', [('all',54),('mvp',25),('reserve',5),('archived',24)])
def test_scoped_search_count(scope,expected):
    assert len(search_verified_scholarships(scope=scope))==expected

def test_search_combined_filter_and_reject_invalid_scope():
    scope=get_mvp_scope()
    matches=search_verified_scholarships(scope='mvp',countries='Australia')
    assert matches and all(s['country']=='Australia' for s in matches)
    assert {s['id'] for s in matches} <= set(scope['primary_ids'])
    assert search_verified_scholarships(scope='mvp',q='this award does not exist') == []
    with pytest.raises(ValueError): search_verified_scholarships(scope='unknown')

def test_report_reconciles_full_catalog_54_not_a_shortcut():
    report=summarize()
    assert report['full_catalog_count']==54
    assert report['full_catalog_pending_findings']==sum(x['pending_eligibility_findings'] for x in report['groups'].values())
    assert report['groups']['primary']['fully_verified'] == 10
    assert report['prolog_authority_unchanged'] is True

def test_api_mvp_scope_and_full_legacy_endpoint():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client=TestClient(app)
    r=client.get('/api/verified/scholarships', params={'scope':'mvp'})
    assert r.status_code==200
    assert r.json()['total']==25
    assert client.get('/api/verified/scholarships').json()['total']==54


def test_submission_scope_defers_research_heavy_low_coverage_without_deletion():
    scope = get_mvp_scope()
    deferred = {
        'griffith_rtp_stipend',
        'griffith_rtp_international_fee_offset',
        'unsw_rtp_international_scholarship',
        'deakin_rtp_research',
        'gks_graduate',
    }
    assert deferred <= set(scope['archived_ids'])
    assert not deferred.intersection(scope['primary_ids'])
    assert deferred <= {item['id'] for item in get_verified_scholarships()}
    retained = {'griffith_vice_chancellor_international', 'griffith_international_academic_merit', 'deakin_international_20_merit', 'unsw_international_student_award', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}
    assert retained <= set(scope['primary_ids'])

def test_readiness_report_does_not_claim_full_eligibility():
    report = summarize()
    assert report['groups']['primary']['count'] == 25
    assert report['groups']['reserve']['count'] == 5
    assert report['groups']['archived']['count'] == 24
    assert report['groups']['primary']['fully_verified'] == 10
    assert report['groups']['primary']['fully_verified'] == 10


def test_primary_zero_findings_is_not_claimed_complete():
    summary = summarize()
    rows = {row["id"]: row for row in summary["groups"]["primary"]["per_scholarship"]}
    for sid in ("griffith_vice_chancellor_international", "unsw_international_scientia_coursework", "maastricht_nl_high_potential_scholarship", "monash_international_merit_undergraduate"):
        assert rows[sid]["findings"] == 0
        assert rows[sid]['zero_findings_is_not_release'] is (sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert ('mandatory_requirements_exhaustive' in rows[sid]['remaining_release_gates']) is (sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        if sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}:
            assert "exceptions_reviewed" not in rows[sid]["remaining_release_gates"]
            assert "programme_routes_reviewed" not in rows[sid]["remaining_release_gates"]
            assert "cycle_evidence_reviewed" not in rows[sid]["remaining_release_gates"]
        assert ('automated_eligibility_allowed' in rows[sid]['remaining_release_gates']) is (sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_competitive_selection_is_metadata_not_prolog_eligibility_rules():
    lookup = {s["id"]: s for s in get_verified_scholarships()}
    for sid in ("griffith_vice_chancellor_international", "unsw_international_scientia_coursework"):
        record = lookup[sid]
        metadata = record["competitive_selection_review"]
        assert metadata["type"] == "competitive_selection_not_hard_eligibility"
        assert metadata["criteria"] and metadata["source_url"].startswith("https://")
        assert set(metadata["source_ids"]) <= set(record["source_ids"])
        assert record["verification"]["eligibility_automation_ready"] is (sid in {'griffith_vice_chancellor_international', 'unsw_international_scientia_coursework'})
        assert len(record["eligibility_rules"]) == (11 if sid == 'griffith_vice_chancellor_international' else 5)


def test_review_report_includes_every_mvp_scholarship_and_release_gates():
    result = summarize()
    primary = result["groups"]["primary"]["per_scholarship"]
    assert len(primary) == 25
    assert all(isinstance(row["remaining_release_gates"], list) for row in primary)
    assert all(row['remaining_release_gates'] for row in primary if row['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert sum(row["findings"] for row in primary) == result["groups"]["primary"]["pending_eligibility_findings"]
