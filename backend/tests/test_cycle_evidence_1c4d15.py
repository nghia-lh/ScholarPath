import copy
import json
from pathlib import Path
import pytest
from scripts.enrich_cycle_evidence_1c4d15 import merge

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    catalog = json.loads((ROOT/'data/verified/scholarships.json').read_text())
    reviews = json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    evidence = json.loads((ROOT/'data/review/cycle_findings_1c4d15.json').read_text())
    return catalog,reviews,evidence


def unsigned_fixture():
    catalog, reviews, evidence = fixture()
    # Legacy migration tests exercise an unsigned snapshot. Current Bristol
    # has a signed-off public-policy gate and must reject legacy enrichment.
    reviews['bristol_think_big_scholarship']['mandatory_requirements_exhaustive'] = False
    reviews['bristol_think_big_scholarship']['automated_eligibility_allowed'] = False
    reviews['bristol_think_big_scholarship']['reviewer_signoff'] = 'Legacy unsigned migration fixture'
    reviews['bristol_think_big_scholarship']['unresolved_mandatory_requirements'] = ['Legacy evidence enrichment pending']
    return catalog, reviews, evidence


def test_coverage_and_three_real_records():
    c,r,e=fixture()
    assert len(c)==54 and len(r)==54
    assert len(e['entries'])==3
    assert {x['scholarship_id'] for x in e['entries']} <= {x['id'] for x in c}


def test_merge_preserves_existing_requirements_and_flags():
    c,r,e=unsigned_fixture()
    before=copy.deepcopy(r)
    out,changed=merge(c,r,e)
    assert len(changed) in (0,3)
    for sid in before:
        assert out[sid].get('requirements')==before[sid].get('requirements')
        for flag in ('automated_eligibility_allowed','mandatory_requirements_exhaustive', 'exceptions_reviewed','programme_routes_reviewed','cycle_evidence_reviewed'):
            assert out[sid].get(flag)==before[sid].get(flag)
    assert r == before


def test_idempotent():
    c,r,e=unsigned_fixture()
    once,_=merge(c,r,e)
    twice,changed=merge(c,once,e)
    assert once==twice and changed==[]


def test_different_cycle_never_silently_replaces():
    c,r,e=unsigned_fixture()
    once,_=merge(c,r,e)
    changed=copy.deepcopy(e)
    changed['entries'][0]['application_cycle']='2028-2029'
    with pytest.raises(ValueError,match='conflicting'):
        merge(c,once,changed)


def test_bad_source_or_orphan_rejected():
    c,r,e=fixture()
    changed=copy.deepcopy(e)
    changed['entries'][0]['source_url']='not-official'
    with pytest.raises(ValueError,match='URL'):
        merge(c,r,changed)
    changed=copy.deepcopy(e)
    changed['entries'][0]['scholarship_id']='not_in_catalog'
    with pytest.raises(ValueError,match='unknown'):
        merge(c,r,changed)


def test_fulbright_not_assumed_related_experience():
    _,_,e=fixture()
    f=next(x for x in e['entries'] if x['scholarship_id']=='fulbright_vietnamese_student_program')
    work=next(x for x in f['claims'] if x['key']=='experience')
    assert 'no blanket related-to-field' in work['text']
    assert f['application_cycle']=='2027-2028'
    assert any('2028-2029' in note for note in f['unresolved'])


def test_bristol_route_and_funding_separated():
    _,_,e=fixture()
    b=next(x for x in e['entries'] if x['scholarship_id']=='bristol_think_big_scholarship')
    assert any(x['key']=='other_funding' for x in b['claims'])
    assert any(x['key']=='undergraduate_route' for x in b['claims'])
    assert b['application_cycle']=='2026-2027'


def test_signed_off_public_policy_cannot_be_overwritten_by_legacy_enrichment():
    c,r,e=fixture()
    assert r['bristol_think_big_scholarship']['mandatory_requirements_exhaustive'] is True
    with pytest.raises(ValueError, match='signed-off review'):
        merge(c,r,e)
