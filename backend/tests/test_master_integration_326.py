"""Calendar evidence and eligibility isolation for the frozen MVP scope."""
from copy import deepcopy
from datetime import date
import pytest
from backend.app import all_scholarships_service as service, verified_catalog
from backend.app.scholarship_application_status import application_calendar_status, WINDOWS


def catalog():
    return {r['id']: r for r in verified_catalog.get_verified_scholarships()}


def sources():
    return {r['id']: r for r in verified_catalog.get_verified_sources()}


@pytest.mark.parametrize('sid,day,status', [
    ('unsw_international_scientia_coursework','2026-07-05','upcoming'),
    ('unsw_international_scientia_coursework','2026-07-06','open'),
    ('unsw_international_scientia_coursework','2026-10-30','open'),
    ('unsw_international_scientia_coursework','2026-10-31','closed'),
    ('bristol_think_big_scholarship','2026-10-26','upcoming'),
    ('bristol_think_big_scholarship','2026-10-27','unknown'),
    ('bristol_think_big_scholarship','2026-10-28','open'),
    ('bristol_think_big_scholarship','2027-03-19','unknown'),
    ('bristol_think_big_scholarship','2027-03-20','closed'),
    ('maastricht_nl_high_potential_scholarship','2026-09-30','upcoming'),
    ('maastricht_nl_high_potential_scholarship','2026-10-01','open'),
    ('maastricht_nl_high_potential_scholarship','2027-02-01','open'),
    ('maastricht_nl_high_potential_scholarship','2027-02-02','closed'),
])
def test_reviewed_calendar_dates(sid,day,status):
    r=application_calendar_status(catalog()[sid],sources(),as_of=date.fromisoformat(day))
    assert r['status']==status and r['separate_from_eligibility'] is True
    assert r['precision']=='calendar_date_only' and r['source_url']==WINDOWS[sid]['url']
    assert r['calendar_timezone']==WINDOWS[sid]['timezone']
    assert 'eligibility' not in r


@pytest.mark.parametrize('sid',list(WINDOWS))
@pytest.mark.parametrize('tamper',['cycle','source_id','url','status','source_type'])
def test_window_cannot_borrow_or_invent_calendar(sid,tamper):
    award=deepcopy(catalog()[sid]); registry=sources(); src=registry[WINDOWS[sid]['source_id']]
    if tamper=='cycle': award['application_cycle']='2028/2029'
    elif tamper=='source_id': award['source_ids']=[]
    elif tamper=='url': src['url']='https://example.org'
    elif tamper=='status': src['status']='unreviewed'
    else: src['source_type']='community_forum'
    r=application_calendar_status(award,registry,as_of=date(2026,12,14))
    assert r['status']=='unknown' and r['source_url'] is None
    assert r['reason']=='official_calendar_evidence_mismatch'


@pytest.mark.parametrize('sid',['griffith_guiprs','griffith_guprs'])
def test_griffith_rounds_not_whole_award_status(sid):
    award=catalog()[sid]
    earlier=application_calendar_status(award,sources(),as_of=date(2026,10,1))
    current=application_calendar_status(award,sources(),as_of=date(2026,12,14))
    after=application_calendar_status(award,sources(),as_of=date(2027,2,6))
    assert all(x['status']=='unknown' for x in (earlier,current,after))
    assert [x['status'] for x in earlier['rounds']]==['unknown','upcoming']
    assert [x['status'] for x in current['rounds']]==['closed','open']
    assert [x['status'] for x in after['rounds']]==['closed','closed']
    assert 'Pathway' in current['rounds'][1]['audience']
    broken=deepcopy(award); broken['application_round_guidance']['source_ids']=[]
    assert 'rounds' not in application_calendar_status(broken,sources(),as_of=date(2026,12,14))


def test_maastricht_earlier_programme_deadline_distinguished():
    r=application_calendar_status(catalog()['maastricht_nl_high_potential_scholarship'],sources(),as_of=date(2026,12,14))
    assert r['status']=='open' and '10 December 2026' in r['note']


def test_closed_calendar_preserves_real_service_verdict(monkeypatch):
    # Orchestration contract test, not a substitute for real engine acceptance.
    sid='unsw_international_scientia_coursework'
    def stub(target, profile, kind, *, sources):
        performed=target['id']==sid
        return {'target_id':target['id'],'status':'satisfied' if performed else 'unknown',
                'evaluation_performed':performed,'reasoning_engine':'swi_prolog' if performed else 'not_evaluated',
                'evidence_audit':{'evidence_status':'ready' if performed else 'incomplete'},'conditions':[]}
    monkeypatch.setattr(service,'evaluate_documented_target',stub)
    import backend.app.scholarship_application_status as cal
    original=cal.application_calendar_status
    monkeypatch.setattr(cal,'application_calendar_status',lambda s,r:original(s,r,as_of=date(2026,12,14)))
    result=service.screen_focused_mvp({})
    row=next(r for r in result['results'] if r['target_id']==sid)
    assert row['status']=='eligible' and row['application_status_detail']['status']=='closed'
    assert row['award_received']=='not_determined'
    assert result['availability_checked'] is False  # no live portal check


@pytest.mark.parametrize('getter',['get_verified_sources','get_verified_scholarships'])
def test_duplicate_registry_fails_before_prolog(monkeypatch,getter):
    records=getattr(verified_catalog,getter)()
    # Keep the legacy scope reader independent of tampered collection for this test.
    scope=verified_catalog.get_mvp_scope()
    monkeypatch.setattr(verified_catalog,'get_mvp_scope',lambda:scope)
    monkeypatch.setattr(verified_catalog,getter,lambda:records+[records[0]])
    monkeypatch.setattr(service,'evaluate_documented_target',lambda *a,**k:pytest.fail('must not evaluate ambiguous registry'))
    with pytest.raises(ValueError,match='duplicate'):
        service.screen_focused_mvp({})


@pytest.mark.parametrize('sid,mode', [
    ('monash_international_merit_undergraduate','automatic_consideration'),
    ('griffith_international_academic_merit','automatic_consideration'),
    ('deakin_international_excellence','automatic_consideration'),
    ('unsw_international_student_award','admission_linked_statement'),
    ('griffith_vice_chancellor_international','separate_application'),
])
def test_process_is_not_open_or_eligibility(sid,mode):
    award=catalog()[sid]; registry=sources()
    r=application_calendar_status(award,registry,as_of=date(2026,12,14))
    assert r['application_mode']==mode and r['status']=='unknown'
    assert r['source_url']==award['official_scholarship_url']
    assert r['separate_from_eligibility'] is True
    registry[award['official_scholarship_source_id']]['status']='unreviewed'
    assert 'application_mode' not in application_calendar_status(award,registry,as_of=date(2026,12,14))


def test_vc_no_invented_opening_or_intake():
    r=application_calendar_status(catalog()['griffith_vice_chancellor_international'],sources(),as_of=date(2026,12,14))
    assert r['status']=='unknown'
    assert [x['status'] for x in r['rounds']]==['closed','closed','unknown','unknown']
    assert all(x['opens_on'] is None for x in r['rounds'])
    assert 'Australian Year 12 only' in r['rounds'][2]['audience']


def test_all_final_ten_have_reviewed_calendar_or_process():
    rows=[application_calendar_status(catalog()[sid],sources(),as_of=date(2026,12,14)) for sid in verified_catalog.final_submission_ids()]
    assert len(rows)==10 and all(r['source_reviewed_on']=='2026-12-14' and r['source_url'] for r in rows)
