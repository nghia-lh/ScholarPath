#!/usr/bin/env python3
"""Audit GPA evidence coverage of the *whole* verified scholarship catalog.

This script is read-only with respect to Knowledge Base, review and registry files.
It never converts GPA, evaluates eligibility, or changes activation flags.
All unknown scholarships remain evidence gaps; there is no assumed grading rule.

Run from the project root (or pass --root). Reports are written to reports/.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import date
from pathlib import Path

FINDINGS = Path('data/review/gpa_evidence_findings.json')
ALLOWED_KINDS = {
    'official_threshold_table', 'official_formula',
    'percentage_or_equivalent', 'competitive_academic_merit_no_published_numeric_cutoff',
    'admission_conditions_not_numeric_scholarship_cutoff'
}


def load_array(path: Path, label: str) -> list[dict]:
    obj = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(obj, list) or any(not isinstance(x, dict) for x in obj):
        raise ValueError(f'{label} must contain JSON array of objects: {path}')
    return obj


def checked_unique(values: list[dict], field: str, label: str) -> dict[str, dict]:
    result = {}
    for entry in values:
        key = entry.get(field)
        if not isinstance(key, str) or not key.strip():
            raise ValueError(f'{label} missing {field}')
        if key in result:
            raise ValueError(f'{label} duplicate {field}: {key}')
        result[key] = entry
    return result


def build_report(root: Path, findings_path: Path | None = None, audit_date: str | None = None) -> dict:
    catalog = checked_unique(load_array(root / 'data/verified/scholarships.json', 'scholarships'), 'id', 'scholarships')
    sources = checked_unique(load_array(root / 'data/verified/sources.json', 'sources'), 'id', 'sources')
    rules_path = root / 'data/verified/gpa_reference_rules.json'
    rules = load_array(rules_path, 'gpa rules') if rules_path.exists() else []
    checked_unique(rules, 'rule_id', 'gpa rules')
    evidence = checked_unique(load_array(findings_path or root / FINDINGS, 'findings'), 'scholarship_id', 'findings')
    for sid, finding in evidence.items():
        if sid not in catalog:
            raise ValueError(f'Finding references orphan scholarship: {sid}')
        if finding.get('evidence_kind') not in ALLOWED_KINDS:
            raise ValueError(f'Unsupported evidence_kind for {sid}')
        if finding.get('review_stage') != 'evidence_lead_verified':
            raise ValueError(f'Unsupported review stage for {sid}')
        url = finding.get('source_url')
        if not isinstance(url, str) or not url.startswith('https://'):
            raise ValueError(f'Finding lacks HTTPS official source: {sid}')
        if not finding.get('finding') or not finding.get('conversion_policy'):
            raise ValueError(f'Finding incomplete: {sid}')
    by_scholarship = {sid: [] for sid in catalog}
    for r in rules:
        sid = r.get('scholarship_id')
        if sid not in catalog:
            raise ValueError(f'GPA registry references orphan scholarship: {sid}')
        if r.get('verification_status') == 'official_rule_reviewed':
            by_scholarship[sid].append(r)

    records = []
    for sid, entry in catalog.items():
        source_urls = []
        for source_id in entry.get('source_ids', []):
            if source_id not in sources:
                raise ValueError(f'{sid}: missing source ID {source_id}')
            source_urls.append(sources[source_id].get('url'))
        candidate_rules = by_scholarship[sid]
        finding = evidence.get(sid)
        if candidate_rules:
            reference_status = 'reviewed_gpa_reference_registered'
        elif finding:
            reference_status = 'evidence_lead_no_executable_conversion'
        else:
            reference_status = 'needs_gpa_requirement_review'
        records.append({
            'scholarship_id': sid,
            'name': entry.get('name', sid),
            'degree_levels': entry.get('eligible_degree_levels', []),
            'country': entry.get('country'),
            'source_urls': source_urls,
            'gpa_reference_status': reference_status,
            'reviewed_rule_ids': [r['rule_id'] for r in candidate_rules],
            'evidence_kind': finding['evidence_kind'] if finding else None,
            'evidence_finding': finding['finding'] if finding else None,
            'evidence_url': finding['source_url'] if finding else None,
            'evidence_cycle': finding['cycle'] if finding else None,
            'conversion_policy': finding['conversion_policy'] if finding else 'review_official_scholarship_and_program_requirements',
            'requirements_complete': bool(entry.get('verification', {}).get('requirements_complete', False)),
            'eligibility_automation_ready': bool(entry.get('verification', {}).get('eligibility_automation_ready', False)),
            'next_action': (
                'Audit exact source-grade equivalence, program/qualification restrictions and full scholarship requirements'
                if candidate_rules else
                'Verify whether a numeric GPA requirement exists; if yes obtain institution-approved equivalence for 4/10; otherwise record no numeric threshold with source'
            ),
        })
    counts = Counter(r['gpa_reference_status'] for r in records)
    return {
        'report_type': 'gpa_evidence_coverage_not_eligibility',
        'audit_date': audit_date or str(date.today()),
        'catalog_count': len(records),
        'registered_reviewed_reference_count': counts['reviewed_gpa_reference_registered'],
        'evidence_lead_without_conversion_count': counts['evidence_lead_no_executable_conversion'],
        'unreviewed_count': counts['needs_gpa_requirement_review'],
        'counts_by_status': dict(sorted(counts.items())),
        'scholarships': records,
        'warnings': [
            'A registry entry is not full eligibility automation readiness.',
            'Evidence leads alone do not authorize GPA conversion or hard eligibility rules.',
            'GPA 4 and 10 are input scales only: no proportional GPA conversions are permitted.',
            'A numerical comparison may be inappropriate for competitive merit, research ranking, or program-admission-dependent scholarships.',
            'SWI-Prolog remains the sole eligibility inference engine.'
        ]
    }


def write_reports(report: dict, json_output: Path, csv_output: Path) -> None:
    for p in (json_output, csv_output):
        p.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    columns = ['scholarship_id', 'name', 'country', 'degree_levels', 'gpa_reference_status',
               'evidence_kind', 'evidence_cycle', 'evidence_url', 'conversion_policy',
               'reviewed_rule_ids', 'source_urls', 'next_action']
    with csv_output.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in report['scholarships']:
            writer.writerow({k: '; '.join(str(v) for v in row[k]) if isinstance(row.get(k), list)
                             else row.get(k) for k in columns})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path.cwd())
    ap.add_argument('--findings', type=Path, default=None)
    ap.add_argument('--output', type=Path, default=Path('reports/gpa_coverage_1c4d7.json'))
    ap.add_argument('--csv', type=Path, default=Path('reports/gpa_coverage_1c4d7.csv'))
    ap.add_argument('--overwrite', action='store_true')
    args = ap.parse_args()
    root = args.root.resolve()
    def out_path(p: Path) -> Path:
        return p if p.is_absolute() else root / p
    json_path, csv_path = out_path(args.output), out_path(args.csv)
    for p in (json_path, csv_path):
        if p.exists() and not args.overwrite:
            ap.error(f'Output exists: {p}. Pass --overwrite or select another path.')
    report = build_report(root, out_path(args.findings) if args.findings else None)
    write_reports(report, json_path, csv_path)
    print(f'Catalog: {report["catalog_count"]}; reviewed GPA references: {report["registered_reviewed_reference_count"]}; '
          f'additional evidence leads: {report["evidence_lead_without_conversion_count"]}; '
          f'needs review: {report["unreviewed_count"]}')
    print(f'Reports: {json_path} | {csv_path}')
    print('No KB files, GPA rules, eligibility flags or Prolog rules were changed.')


if __name__ == '__main__':
    main()
