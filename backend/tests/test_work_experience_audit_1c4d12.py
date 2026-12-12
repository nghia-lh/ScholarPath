import importlib.util
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / 'scripts/audit_work_experience_1c4d12.py'
spec = importlib.util.spec_from_file_location('audit_exp', PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fixtures():
    return [json.loads(p.read_text(encoding='utf-8')) for p in (m.CATALOG,m.SOURCES,m.REVIEWS,m.FINDINGS)]


def test_covers_every_catalog_id():
    c,s,r,f = fixtures(); report=m.build_report(c,s,r,f)
    assert len(report['items'])==len(c)==54
    assert {x['scholarship_id'] for x in report['items']}=={x['id'] for x in c}


def test_pending_not_misclassified_as_no_experience():
    c,s,r,f=fixtures();report=m.build_report(c,s,r,f)
    assert all(x['experience_classification'] != 'not_required' for x in report['items'])


def test_mandatory_vs_historical_vs_documentary():
    c,s,r,f=fixtures(); d={x['scholarship_id']:x for x in m.build_report(c,s,r,f)['items']}
    assert d['daad_epos']['experience_classification']=='verified_mandatory'
    assert d['fulbright_vietnamese_student_program']['experience_classification']=='historic_mandatory_needs_cycle_check'
    assert d['daad_master_studies']['experience_classification']=='experience_mentioned_not_numeric_requirement'


def test_safe_and_idempotent_daad():
    c,s,r,f=fixtures(); a,new=m.stage_daad(c,s,r); b,new2=m.stage_daad(c,s,a)
    assert a==b and not new2
    assert b['daad_epos']['automated_eligibility_allowed'] is False


def test_no_whole_eligibility_decisions():
    c,s,r,f=fixtures(); result=m.build_report(c,s,r,f)
    assert not result['eligibility_automation_activated']
    assert all(x['whole_scholarship_eligibility']=='unknown' for x in result['items'])


def test_orphan_finding_rejected():
    c,s,r,f=fixtures(); bad=f+[dict(f[0],scholarship_id='fake_scholarship')]
    with pytest.raises(ValueError):m.build_report(c,s,r,bad)


def test_invalid_source_linkage_rejected():
    c,s,r,f=fixtures(); bad=[dict(x) for x in f]
    bad[0]['source_ids']=['src_fulbright_vietnamese_student_program']
    with pytest.raises(ValueError):m.build_report(c,s,r,bad)


def test_original_professional_experience_resolver_unchanged():
    from backend.app.professional_experience import resolve_post_bachelor_professional_years
    profile={'bachelor_completion_date':'2021-06-01','application_reference_date':'2025-06-01', 'professional_experiences':[{'start_date':'2022-01-01','end_date':'2024-12-31','employment_type':'professional','relevant_to_target':True}]}
    assert resolve_post_bachelor_professional_years(profile)>2
