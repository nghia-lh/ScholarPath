"""Conservative, full-catalog work-experience requirement audit.

Reads the user's own 54 scholarship IDs and reviews; does not assume that an
unreviewed scholarship has no work-experience requirement. May stage the
DAAD EPOS criterion only if it is absent, after official-source validation.
No overall eligibility is activated. Existing professional_experience logic
and SWI-Prolog remain the only normalization/inference mechanisms.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.requirement_normalizer import normalize_review

CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
FINDINGS = ROOT / 'data/review/work_experience_findings_1c4d12.json'
JSON_OUT = ROOT / 'reports/work_experience_coverage_1c4d12.json'
CSV_OUT = ROOT / 'reports/work_experience_coverage_1c4d12.csv'
BACKUP = ROOT / 'reports/requirement_reviews.json.pre_1c4d12.bak'

DAAD_CLAIM = {
  'id': 'daad_epos_post_bachelor_relevant_work_2y',
  'family': 'experience', 'kind': 'mandatory',
  'field': 'professional_experience_years', 'operator': 'minimum',
  'expected': 2, 'source_ids': ['src_daad_epos'],
  'evidence_locator': 'DAAD EPOS official scholarship database > Application requirements: at least two years of related professional experience after first degree (Bachelor) at the time of application',
  'evidence_reviewed': True,
  'evidence_excerpt': 'at least two years of related professional experience after the first degree (bachelor) at the time of application.',
}


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def build_report(catalog, sources, reviews, findings):
    if not isinstance(catalog, list) or not isinstance(sources, list) or not isinstance(reviews, dict):
        raise ValueError('Expected scholarship and source lists, review mapping')
    ids = [s['id'] for s in catalog]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate scholarship IDs')
    if set(reviews) - set(ids):
        raise ValueError('Orphan review IDs')
    source_by_id = {s['id']: s for s in sources}
    if len(source_by_id) != len(sources):
        raise ValueError('Duplicate source IDs')
    leads = {}
    for finding in findings:
        sid = finding['scholarship_id']
        if sid not in ids or sid in leads:
            raise ValueError('Unknown or duplicate finding ID: ' + sid)
        if finding['classification'] not in {'verified_mandatory','historic_mandatory_needs_cycle_check','experience_mentioned_not_numeric_requirement'}:
            raise ValueError('Invalid classification')
        if not finding.get('official_url', '').startswith('https://'):
            raise ValueError('Missing official URL')
        leads[sid] = finding
    out = []
    for s in catalog:
        sid = s['id']
        review = reviews.get(sid, {})
        claims = review.get('requirements', [])
        work_claims = [r for r in claims if isinstance(r,dict) and r.get('family') == 'experience']
        finding = leads.get(sid)
        status = finding['classification'] if finding else 'not_yet_source_audited_for_experience'
        if work_claims and not finding:
            status = 'existing_experience_claim_needs_source_audit'
        if finding and finding['classification'] == 'verified_mandatory':
            if not set(finding['source_ids']).issubset(set(s.get('source_ids', []))):
                raise ValueError('Finding not backed by scholarship source IDs: ' + sid)
            if not all(source_by_id.get(x, {}).get('url', '').startswith('https://') for x in finding['source_ids']):
                raise ValueError('Missing registered source for ' + sid)
        out.append({
            'scholarship_id': sid,
            'name': s.get('name', sid),
            'review_status': review.get('review_stage', 'existing_or_incomplete' if review else 'not_reviewed'),
            'experience_classification': status,
            'existing_atomic_experience_claim_ids': [x.get('id') for x in work_claims],
            'source_url': finding['official_url'] if finding else '',
            'evidence_note': finding['evidence_note'] if finding else 'Check cycle-specific provider rules and programme route; absence of work requirement NOT established',
            'next_action': finding['next_action'] if finding else 'Open official eligibility page and classify mandatory / competitive / not_required with evidence',
            'whole_scholarship_eligibility': 'unknown',
            'eligibility_automation_activated': False,
        })
    return {'catalog_count': len(out), 'items': out, 'source_findings_count': len(leads), 'eligibility_automation_activated': False}


def stage_daad(catalog, sources, reviews):
    byid = {s['id']: s for s in catalog}
    if 'daad_epos' not in byid or 'daad_epos' not in reviews:
        raise ValueError('DAAD EPOS and its review are required')
    src = next((s for s in sources if s.get('id') == 'src_daad_epos'), None)
    if not src or src.get('source_type') != 'official_scholarship_provider' or not src.get('url','').startswith('https://'):
        raise ValueError('DAAD source not verified')
    if 'src_daad_epos' not in byid['daad_epos'].get('source_ids', []):
        raise ValueError('DAAD source not linked to record')
    result = copy.deepcopy(reviews)
    review = result['daad_epos']
    if review.get('automated_eligibility_allowed') is True or review.get('mandatory_requirements_exhaustive') is True:
        raise ValueError('Cannot stage into signed-off review')
    if not review.get('unresolved_mandatory_requirements'):
        raise ValueError('DAAD EPOS still needs explicitly unresolved other requirements')
    claims = review.get('requirements')
    if not isinstance(claims, list):
        raise ValueError('Malformed requirement claims')
    existing = [c for c in claims if isinstance(c, dict) and c.get('id') == DAAD_CLAIM['id']]
    if existing and existing != [DAAD_CLAIM]:
        raise ValueError('Conflicting DAAD claim; reconcile manually')
    changed = not existing
    if changed:
        claims.append(copy.deepcopy(DAAD_CLAIM))
    normalized = normalize_review(byid['daad_epos'], review, sources)
    if normalized['status'] != 'incomplete_review' or normalized['eligibility_automation_activated']:
        raise ValueError('Evidence Gate unexpectedly opened')
    return result, changed


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--apply', action='store_true')
    a = p.parse_args()
    catalog, sources, reviews, findings = [read_json(p) for p in [CATALOG,SOURCES,REVIEWS,FINDINGS]]
    result, changed = stage_daad(catalog, sources, reviews)
    report = build_report(catalog, sources, result, findings)
    counts = {}
    for x in report['items']:
        k = x['experience_classification']; counts[k] = counts.get(k,0) + 1
    print('Work experience audit:', len(report['items']), 'of', len(catalog), 'catalog entries')
    print('Status counts:', counts)
    print('DAAD atomic rule newly staged:', changed)
    print('Fulbright is a historical/source lead; no numeric rule staged without a cycle-matched official review')
    print('Zero whole-scholarship eligibility activations')
    if a.dry_run:
        print('Dry run: no files changed'); return
    if changed:
        if BACKUP.exists():
            raise FileExistsError('Backup exists, refuse overwrite: '+str(BACKUP))
        shutil.copy2(REVIEWS, BACKUP)
        tmp = REVIEWS.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        os.replace(tmp, REVIEWS)
    JSON_OUT.parent.mkdir(parents=True,exist_ok=True)
    JSON_OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    with CSV_OUT.open('w',newline='',encoding='utf-8-sig') as f:
        cols=['scholarship_id','name','review_status','experience_classification','existing_atomic_experience_claim_ids','source_url','evidence_note','next_action','whole_scholarship_eligibility','eligibility_automation_activated']
        writer=csv.DictWriter(f,fieldnames=cols); writer.writeheader()
        for row in report['items']:
            writer.writerow({**row, 'existing_atomic_experience_claim_ids': ','.join(row['existing_atomic_experience_claim_ids'])})
    print('Saved:',JSON_OUT,CSV_OUT)
    if changed: print('Backup:',BACKUP,'\nReview updated:',REVIEWS)

if __name__ == '__main__': main()
