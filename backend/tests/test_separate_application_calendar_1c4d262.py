"""Calendar is a separate source-gated axis, not a Prolog verdict."""
from copy import deepcopy
from datetime import date

from backend.app import verified_catalog
from backend.app.scholarship_application_status import application_calendar_status


def award(sid):
    return next(x for x in verified_catalog.get_verified_scholarships() if x['id'] == sid)


def registry():
    return {x['id']: x for x in verified_catalog.get_verified_sources()}


def test_monash_verified_round1_closed_without_claiming_whole_award_closed():
    monash = award('monash_graduate_scholarship')
    before = application_calendar_status(monash, registry(), as_of=date(2027, 2, 28))
    after = application_calendar_status(monash, registry(), as_of=date(2027, 3, 1))
    assert before['status'] == 'unknown'
    assert before['reason'] == 'opening_date_not_verified'
    assert after['status'] == 'unknown'
    assert after['verified_round_status'] == 'closed'
    assert after['verified_round'] == 'international_round_1'
    assert after['closes_on'] == '2027-02-28'
    assert after['separate_from_eligibility'] is True
    assert 'eligibility' not in after


def test_unverified_other_research_and_old_metadata_stay_unknown():
    for sid in ('oxford_clarendon_scholarship','nus_research_scholarship',
                'nus_asean_research_scholarship','melbourne_graduate_research_2026_review'):
        obj = deepcopy(award(sid))
        obj.update(application_deadline='2020-01-01', application_status='closed')
        result = application_calendar_status(obj, registry(), as_of=date(2027,1,1))
        assert result['status'] == 'unknown'


def test_monash_source_tampering_fails_closed():
    obj = deepcopy(award('monash_graduate_scholarship'))
    obj['official_scholarship_url'] = 'https://example.org'
    result = application_calendar_status(obj, registry(), as_of=date(2028,1,1))
    assert result['status'] == 'unknown'
    assert result['reason'] == 'official_calendar_evidence_mismatch'


def test_future_dated_catalog_fields_cannot_create_open_status():
    obj = deepcopy(award('nus_research_scholarship'))
    obj.update(application_cycle='2027', application_deadline='2027-02-28',
               application_opens_on='2027-02-02',
               application_deadline_source_id=obj['official_scholarship_source_id'],
               application_deadline_evidence_verified=True)
    assert application_calendar_status(obj, registry(), as_of=date(2027,2,10))['status'] == 'unknown'


def test_round3_published_not_2027_specific_is_disclosed_without_closing_award():
    obj = award('monash_graduate_scholarship')
    for day in (date(2027, 2, 27), date(2027, 9, 1), date(2028, 9, 1)):
        value = application_calendar_status(obj, registry(), as_of=day)
        assert value['status'] == 'unknown'
        other = value['published_other_round']
        assert other['round'] == 'international_round_3'
        assert other['published_deadline_day_month'] == '08-31'
        assert other['cycle_year_verified'] is False
        assert other['status'] == 'unknown'
        assert other['source_url'] == obj['official_scholarship_url']


def test_tampered_source_cannot_disclose_unsupported_other_round():
    obj = deepcopy(award('monash_graduate_scholarship'))
    obj['official_scholarship_url'] = 'https://example.org'
    result = application_calendar_status(obj, registry(), as_of=date(2027,9,1))
    assert result['published_other_round'] is None
    assert result['reason'] == 'official_calendar_evidence_mismatch'
