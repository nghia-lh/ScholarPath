"""Conservative full-catalog review coverage, not full eligibility sign-off.

Reads the actual catalog and source registry. Preserves all existing reviews exactly.
Adds 14 provider-source findings from earlier reviewed batch and five additional
provider-supported entries, and gives EVERY remaining catalog record an explicit
source-review-pending, requirements-not-exhaustive review. Does not edit KB/Prolog.

python3 scripts/populate_all54_requirement_reviews_1c4d9.py --dry-run
python3 scripts/populate_all54_requirement_reviews_1c4d9.py --apply
"""
from __future__ import annotations
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from requirement_evidence_batch14_1c4d9 import EVIDENCE, proposed_review

CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
REPORT = ROOT / 'reports/requirement_coverage_all54_1c4d9.json'
CSV = ROOT / 'reports/requirement_coverage_all54_1c4d9.csv'

# Specific official provider pages verified 2026-12-07. Statements are
# source observations, not full eligibility criteria or an approval to automate.
ADDITIONAL = {
 'nus_asean_undergraduate': {
  'cycle': 'NUS published international freshmen undergraduate guidance; intake must be checked',
  'claims': [
   ('mandatory','Applicant citizenship must fall within the published ASEAN-country scope; Singapore excluded.','Eligibility criteria — ASEAN countries'),
   ('mandatory','Scholarship is offered through NUS undergraduate freshman admission/consideration route.','Scholarships for freshmen — application'),
   ('condition','The scholarship is associated with taking up the MOE Tuition Grant; bonded service conditions must be examined independently.','Eligibility / scholarship terms'),
   ('exception','The NUS–Melbourne veterinary medicine concurrent degree route is excluded.','Eligibility — programme exclusions'),
  ],
  'pending': ['Check exact current nationality, citizenship/PR and school-qualification eligibility.', 'Review actual Tuition Grant bond conditions, programme exclusions, admission and award retention.']},
 'nus_science_technology_undergraduate': {
  'cycle': 'NUS undergraduate scholarships application dates/eligibility listing; review the intended cohort',
  'claims': [
   ('mandatory','NUS scholarship listing targets citizens of Asian countries or regions excluding Singapore.','Scholarship application dates — Science & Technology Undergraduate'),
   ('mandatory','NUS-admissible high-school qualifications and undergraduate admissions application timeline govern initial consideration.','Scholarship application dates — academic qualification and timeline'),
  ],
  'pending': ['Verify eligible science/technology degree programmes and exact citizenship scope.', 'Check scholarship bond, tuition support, competitive selection and exclusions.']},
 'gks_undergraduate': {
  'cycle': '2027 GKS-U Application Guidelines (published 2026-09-09)',
  'claims': [
   ('evidence','The Korea government has released distinct 2027 GKS Undergraduate application guidelines and university information attachments.','Study in Korea — 2027 GKS-U notice'),
  ],
  'pending': ['Download and review every page of 2027 GKS-U guidelines, including nationality, age, grade, exclusions, tracks and documents.', 'Check Vietnam embassy/university quotas and the 2027 route and deadlines.']},
 'gks_graduate': {
  'cycle': '2026 GKS-G application guidelines; later recruitment cycle not verified',
  'claims': [
   ('evidence','Government Study in Korea has published separate 2026 GKS Graduate application guidelines and university lists.','Study in Korea — 2026 GKS-G notice'),
  ],
  'pending': ['Read full GKS-G guideline PDF, including degree eligibility, age, nationality, grades, previous awards and exceptions.', 'Confirm next GKS-G call, quotas, track, institution, department and applicable dates.']},
 'daad_epos': {
  'cycle': 'DAAD EPOS programme database listing; each approved course has an individual application schedule',
  'claims': [
   ('mandatory','Candidates need at least two years of relevant professional experience after their Bachelor degree by application.','Application requirements — professional experience'),
   ('mandatory','DAAD describes an above-average first academic exam result, generally in the top performance third.','Application requirements — academic results'),
   ('mandatory','Language conditions depend on course language; German-taught courses include B1 at application and subsequent DSH 2 or TestDaF 4.','Application requirements — language skills'),
  ],
  'pending': ['Select a concrete EPOS-eligible course and use its own degree, language, employment and deadline requirements.', 'Audit nationality/developing-country eligibility, employer evidence, programme exceptions, funding and documents.']},
}

GENERAL_CHECKS = [
 'Citizenship and residency / international fee classification',
 'Degree route, eligible fields and specific programme exclusions',
 'Admission, academic performance and any published GPA/equivalence rules',
 'Language tests and programme-specific exceptions',
 'Research, work-experience, referee or supervisor conditions if applicable',
 'All exclusions, prior awards, concurrent funding and document requirements',
 'Exact application cycle, deadline, nomination route and continuation rules',
 'Coverage: tuition versus stipend, duration, visa and additional costs',
]

def validate_and_plan(catalog: list, sources: list, current: dict):
    if not isinstance(catalog,list) or not isinstance(sources,list) or not isinstance(current,dict):
        raise ValueError('Unexpected format: catalog/source arrays and review mapping required')
    by_id = {r['id']:r for r in catalog}
    source_by_id = {r['id']:r for r in sources}
    if len(by_id)!=len(catalog) or len(source_by_id)!=len(sources):
        raise ValueError('Duplicate catalog or source IDs')
    if set(current)-set(by_id):
        raise ValueError('Existing reviews contain orphan scholarship IDs; manual reconciliation required')
    merged = dict(current)
    rows = []
    for record in catalog:
        sid=record['id']
        source_ids = record.get('source_ids') or []
        if not source_ids or any(s not in source_by_id for s in source_ids):
            raise ValueError(f'Missing registered sources for {sid}')
        urls=[source_by_id[s].get('url','') for s in source_ids]
        if any(not u.startswith('https://') for u in urls):
            raise ValueError(f'Invalid official-source URL for {sid}')
        if sid in merged:
            state='existing_review_preserved'
        elif sid in EVIDENCE:
            # Existing baseline extraction belongs to the original primary source,
            # kept first in the catalog. Later cycle-specific sources must not
            # invalidate historic extraction or silently replace its provenance.
            merged[sid]=proposed_review(sid,EVIDENCE[sid],source_ids[0]);state='provider_findings_incomplete'
        elif sid in ADDITIONAL:
            spec=ADDITIONAL[sid]
            merged[sid]=proposed_review(sid,spec,source_ids[0]);state='provider_findings_incomplete'
        else:
            merged[sid]={
                'application_cycle': 'Not verified; check scholarship-specific intake',
                'requirements': [],
                'research_findings': [],
                'mandatory_requirements_exhaustive':False,
                'exceptions_reviewed':False,
                'programme_routes_reviewed':False,
                'cycle_evidence_reviewed':False,
                'reviewer_signoff':'NOT REVIEWED: catalog source registration only, no official requirement extraction',
                'unresolved_mandatory_requirements':list(GENERAL_CHECKS),
                'automated_eligibility_allowed':False,
                'source_review_status':'source_review_pending',
                'catalog_scope_context':{
                    'name':record.get('name'), 'country':record.get('country'),
                    'catalog_degree_levels':record.get('eligible_degree_levels',[]),
                    'catalog_fields':record.get('fields',[]),
                    'source_ids':source_ids, 'source_urls':urls,
                    'note':'Discovery metadata only; not validated scholarship eligibility rules',
                },
            }
            state='catalog_source_pending_review'
        rows.append({
            'scholarship_id':sid,'scholarship_name':record.get('name',''),
            'review_state':state,
            'finding_count':len(merged[sid].get('research_findings',[])),
            'unresolved_count':len(merged[sid].get('unresolved_mandatory_requirements',[])),
            'official_source_urls':' | '.join(urls),
            'automation_ready':False,
        })
    return merged, rows

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run',action='store_true');group.add_argument('--apply',action='store_true')
    args=ap.parse_args()
    catalog=json.loads(CATALOG.read_text(encoding='utf-8'))
    sources=json.loads(SOURCES.read_text(encoding='utf-8'))
    current=json.loads(REVIEWS.read_text(encoding='utf-8')) if REVIEWS.exists() else {}
    merged,rows=validate_and_plan(catalog,sources,current)
    added=len(merged)-len(current)
    counts={state:sum(r['review_state']==state for r in rows) for state in sorted({r['review_state'] for r in rows})}
    print(f'Catalog coverage: {len(rows)}/{len(catalog)}; pre-existing preserved: {len(current)}; new review records: {added}')
    print('Review stages:',counts)
    print('IMPORTANT: pending-source entries are NOT verified reviews. Zero eligibility activations.')
    if args.dry_run:
        print('Dry run: no writes');return
    if REVIEWS.exists() and added:
        backup=REVIEWS.with_name(REVIEWS.name+'.pre_1c4d9.bak')
        if backup.exists():raise FileExistsError(f'Backup already exists: {backup}')
        shutil.copy2(REVIEWS,backup)
        print('Review backup:',backup)
    REVIEWS.parent.mkdir(parents=True,exist_ok=True)
    for path,data in [(REVIEWS,merged),(REPORT,{'counts':counts,'total_catalog':len(catalog),'note':'All 54 entries indexed, not all source-reviewed or automatable','rows':rows})]:
        tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        os.replace(tmp,path)
    with CSV.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0].keys()))
        writer.writeheader();writer.writerows(rows)
    print('Saved:',REVIEWS,REPORT,CSV,sep='\n')
    print('No changes to scholarships.json, sources.json, GPA registry, Prolog rules or automation flags')
if __name__=='__main__':main()
