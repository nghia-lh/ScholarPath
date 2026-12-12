"""Evidence-aware Work Experience coverage and reusable SWI-Prolog atomic preview.

Does not mutate source catalog, stored reviews, or Prolog rules. Do not infer
"experience not required" from silence in an official scholarship page.

Usage:
  python3 scripts/verified_work_experience_1c4d13.py --audit
  python3 scripts/verified_work_experience_1c4d13.py --profile reports/daad_epos_preview_profile.json --scholarship daad_epos
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from backend.app.verified_tree_bridge import evaluate_verified_tree

CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'
REVIEWS = ROOT / 'reports/requirement_reviews.json'
OLD_FINDINGS = ROOT / 'data/review/work_experience_findings_1c4d12.json'
NEW_FINDINGS = ROOT / 'data/review/work_experience_evidence_1c4d13.json'
OUT_JSON = ROOT / 'reports/work_experience_coverage_1c4d13.json'
OUT_CSV = ROOT / 'reports/work_experience_coverage_1c4d13.csv'
CLASSIFICATIONS = {
    'experience_if_applicable_not_fixed_years',
    'research_experience_competitive_not_fixed_years',
    'programme_specific_route_required',
    'admission_equivalence_experience_not_fixed_years',
    'provider_page_no_numeric_years_route_check',
    'research_potential_selection_not_fixed_years',
}

def load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def build_coverage(catalog: list, reviews: dict, old: list, new: list) -> dict:
    """Report coverage only; not a certificate that all scholarships were audited."""
    if not isinstance(catalog,list) or not isinstance(reviews,dict):
        raise ValueError('Expected catalog list and review mapping')
    catalog_ids = [r['id'] for r in catalog]
    if len(catalog_ids) != len(set(catalog_ids)):
        raise ValueError('Duplicate scholarship IDs')
    if set(reviews) - set(catalog_ids):
        raise ValueError('Orphan review IDs')
    if not isinstance(old,list) or not isinstance(new,list):
        raise ValueError('Expected two evidence lists')
    evidence = {}
    for f in old:
        sid = f['scholarship_id']
        if sid not in catalog_ids or sid in evidence:
            raise ValueError('Bad or duplicate old finding: ' + sid)
        if not str(f.get('official_url','')).startswith('https://'):
            raise ValueError('Missing source URL')
        evidence[sid] = f
    for f in new:
        sid = f.get('scholarship_id')
        if sid not in catalog_ids or sid in evidence:
            raise ValueError('Bad or overlapping finding: ' + str(sid))
        if f.get('classification') not in CLASSIFICATIONS:
            raise ValueError('Bad evidence classification: ' + str(sid))
        if not all(isinstance(f.get(k), str) and f[k].strip() for k in
                   ('official_url','evidence_locator','evidence_note','remaining_uncertainty')):
            raise ValueError('Incomplete finding: ' + str(sid))
        if not f['official_url'].startswith('https://'):
            raise ValueError('Not an HTTPS evidence URL: ' + str(sid))
        evidence[sid] = f
    results = []
    for record in catalog:
        sid = record['id']
        claims = reviews.get(sid, {}).get('requirements', [])
        if not isinstance(claims,list):
            raise ValueError('Malformed review claims for '+sid)
        existing = [c.get('id') for c in claims if isinstance(c,dict) and c.get('family') == 'experience']
        finding = evidence.get(sid)
        classification = (finding['classification'] if finding else
                          'existing_experience_claim_needs_source_audit' if existing else
                          'not_yet_source_audited_for_experience')
        results.append({
            'scholarship_id':sid,'scholarship_name':record.get('name',sid),
            'classification':classification,
            'atomic_experience_rule_ids':existing,
            'official_url':finding.get('official_url','') if finding else '',
            'evidence_locator':finding.get('evidence_locator','') if finding else '',
            'evidence_note':(finding.get('evidence_note','') if finding else ''),
            'remaining_uncertainty':(finding.get('remaining_uncertainty',finding.get('next_action','')) if finding else
                'Provider- and cycle-specific source review pending; do not claim experience is not required'),
            'source_reviewed_for_experience':bool(finding),
            'overall_eligibility':'unknown',
            'eligibility_automation_activated':False,
        })
    return {'catalog_count':len(results),'sourced_findings':len(evidence),
            'counts':dict(Counter(x['classification'] for x in results)),
            'items':results,'eligibility_automation_activated':False}


def preview_atomic_experience(catalog: list, sources: list, reviews: dict,
                              scholarship_id: str, profile: dict) -> dict:
    """Only source-reviewed mandatory experience leaves. SWI-Prolog compares values."""
    records = {r['id']:r for r in catalog}
    if len(records) != len(catalog) or scholarship_id not in records:
        raise ValueError('Unknown or duplicated scholarship ID')
    if not isinstance(profile,dict):
        raise ValueError('Profile must be a JSON object')
    if scholarship_id not in reviews:
        raise ValueError('No requirement review for scholarship')
    review = reviews[scholarship_id]
    normalized = normalize_review(records[scholarship_id],review,sources)
    if normalized['status'] != 'incomplete_review' or normalized['eligibility_automation_activated']:
        raise ValueError('Atomic preview is restricted to incomplete reviews')
    experience_claims = [claim for claim in review.get('requirements',[])
                         if isinstance(claim,dict) and claim.get('family') == 'experience']
    if not experience_claims:
        return {'scholarship_id':scholarship_id,'scope':'atomic_experience_only',
                'status':'no_staged_verified_experience_rule',
                'atomic_results':[],'overall_scholarship_eligibility':'unknown',
                'eligibility_automation_activated':False}
    # Only already-normalized mandatory, verified leaves are allowed.
    trace = normalized['source_trace']
    rules = normalized['proposed_eligibility_rules']
    results = []
    for claim in experience_claims:
        rid = claim.get('id')
        matches = [i for i,item in enumerate(trace) if item['id'] == rid and item['family']=='experience']
        if len(matches) != 1:
            raise ValueError('Expected exactly one verified mandatory experience leaf: '+str(rid))
        # Extract atomic leaf via its ID, not the index of a possibly nested group.
        leaves=[]
        def walk(node):
            if node.get('operator') in ('all','any','at_least'):
                for r in node['rules']: walk(r)
            elif node.get('operator')=='not': walk(node['rule'])
            else: leaves.append(node)
        for rule in rules:walk(rule)
        idx=matches[0]
        if idx>=len(leaves):
            raise ValueError('Missing normalized experience leaf')
        leaf=leaves[idx]
        if leaf.get('field') != 'professional_experience_years':
            # Reuse existing normalizer for other experience fields only if
            # evaluator supports them, but explicit field guard avoids silently
            # conflating professional years with research work or internships.
            raise ValueError('Unsupported work-experience field: '+str(leaf.get('field')))
        out=evaluate_verified_tree([leaf],profile,get_actual_value,set(records[scholarship_id].get('source_ids',[])))
        results.append({'claim_id':rid,'atomic_result':out})
    return {
        'scholarship_id':scholarship_id,'scope':'verified_atomic_experience_only',
        'status':'atomic_preview_only','atomic_results':results,
        'overall_scholarship_eligibility':'unknown',
        'unresolved_mandatory_requirements':normalized['unresolved_mandatory_requirements'],
        'eligibility_automation_activated':False,
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--profile',type=Path)
    parser.add_argument('--scholarship',type=str)
    args=parser.parse_args()
    catalog,sources,reviews=map(load,(CATALOG,SOURCES,REVIEWS))
    if args.audit:
        report=build_coverage(catalog,reviews,load(OLD_FINDINGS),load(NEW_FINDINGS))
        OUT_JSON.parent.mkdir(parents=True,exist_ok=True)
        OUT_JSON.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        fields=('scholarship_id','scholarship_name','classification','atomic_experience_rule_ids',
                'official_url','evidence_locator','evidence_note','remaining_uncertainty',
                'source_reviewed_for_experience','overall_eligibility','eligibility_automation_activated')
        with OUT_CSV.open('w',newline='',encoding='utf-8-sig') as fd:
            w=csv.DictWriter(fd,fieldnames=fields);w.writeheader()
            for row in report['items']:
                w.writerow({**row,'atomic_experience_rule_ids':';'.join(str(s) for s in row['atomic_experience_rule_ids'])})
        print('Catalog:',report['catalog_count'],'| Source findings:',report['sourced_findings'])
        print('Counts:',report['counts'])
        print('Saved:',OUT_JSON,OUT_CSV)
        print('No review, Prolog rules, GPA registry, or eligibility flags changed.')
    else:
        if not args.scholarship:
            parser.error('--profile requires --scholarship ID')
        path=args.profile if args.profile.is_absolute() else ROOT/args.profile
        result=preview_atomic_experience(catalog,sources,reviews,args.scholarship,load(path))
        print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
