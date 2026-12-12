"""Contract tests for source-scoped 54-scholarship GPA audit."""
import importlib.util
from pathlib import Path
import json
import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('gpa_audit', ROOT / 'scripts/audit_scholarship_gpa_coverage_1c4d7.py')
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def test_all_catalog_ids_in_report():
    report = mod.build_report(ROOT, audit_date='2026-12-07')
    ids = {x['id'] for x in json.loads((ROOT / 'data/verified/scholarships.json').read_text())}
    assert report['catalog_count'] == len(ids)
    assert {x['scholarship_id'] for x in report['scholarships']} == ids
    assert sum(report['counts_by_status'].values()) == len(ids)


def test_never_activates_eligibility():
    report = mod.build_report(ROOT)
    assert report['report_type'] == 'gpa_evidence_coverage_not_eligibility'
    assert all(not r['eligibility_automation_ready'] for r in report['scholarships'] if r['scholarship_id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert not any('converted_gpa' in r or 'eligibility_status' in r for r in report['scholarships'] if r['scholarship_id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


def test_deakin_not_turned_into_four_point_cutoff():
    rows = {r['scholarship_id']: r for r in mod.build_report(ROOT)['scholarships']}
    deakin = rows['deakin_international_20_merit']
    assert deakin['evidence_kind'] == 'percentage_or_equivalent'
    assert deakin['reviewed_rule_ids'] == []
    assert deakin['gpa_reference_status'] == 'evidence_lead_no_executable_conversion'


def test_monash_no_invented_numeric_cutoff():
    rows = {r['scholarship_id']: r for r in mod.build_report(ROOT)['scholarships']}
    assert rows['monash_international_merit_undergraduate']['conversion_policy'] == 'do_not_invent_numeric_cutoff'


def test_griffith_existing_threshold_retained():
    rows = {r['scholarship_id']: r for r in mod.build_report(ROOT)['scholarships']}
    assert rows['griffith_international_academic_merit']['gpa_reference_status'] == 'reviewed_gpa_reference_registered'
    assert rows['griffith_international_academic_merit']['reviewed_rule_ids']


def test_orphan_finding_fails_closed(tmp_path):
    findings = json.loads((ROOT / mod.FINDINGS).read_text())
    findings[0]['scholarship_id'] = 'fake_scholarship'
    path = tmp_path / 'findings.json'
    path.write_text(json.dumps(findings))
    with pytest.raises(ValueError, match='orphan'):
        mod.build_report(ROOT, findings_path=path)


def test_csv_and_json_generated(tmp_path):
    report = mod.build_report(ROOT, audit_date='2026-12-07')
    out_json, out_csv = tmp_path / 'audit.json', tmp_path / 'audit.csv'
    mod.write_reports(report, out_json, out_csv)
    assert json.loads(out_json.read_text())['catalog_count'] == len(report['scholarships'])
    assert len(out_csv.read_text().splitlines()) == len(report['scholarships']) + 1
