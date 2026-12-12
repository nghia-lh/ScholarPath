"""Incremental official-source requirement review for ScholarPath (1C.4d.8).

Adds verified *partial findings*, NOT complete eligibility rules. No live KB mutation.
Run: python3 scripts/populate_requirement_reviews_1c4d8.py --dry-run | --apply
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ROOT / 'reports/requirement_reviews.json'
CATALOG = ROOT / 'data/verified/scholarships.json'
SOURCES = ROOT / 'data/verified/sources.json'

# Each statement was checked against the provider's official listing on 2026-12-07.
# Reference locators are titles/sections, NOT fabricated quotations or numeric cutoffs.
# All unverified criteria remain explicitly unresolved.
EVIDENCE = {
 'oxford_clarendon_scholarship': {
  'cycle': 'Oxford current graduate funding guidance, reviewed 2026-12-07; course deadline varies',
  'claims': [
   ('mandatory', 'A new full-time or part-time Oxford Master\'s or DPhil application is within the scholarship scope.', 'Information for applicants — Who is eligible'),
   ('mandatory', 'The application must reach the relevant December or January course funding deadline for automatic Clarendon consideration.', 'Information for applicants — How to apply'),
   ('funding', 'Clarendon covers course fees and provides a living-cost grant for the period of fee liability.', 'About the Clarendon Fund — scholarship benefits'),
  ], 'pending': ['Identify applicable course deadline, programme eligibility and admission outcome.', 'Review complete selection, exceptions, prior awards and continuation terms.']},
 'bristol_think_big_scholarship': {
  'cycle': 'Bristol Think Big 2027 application guidance, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Applicant must have overseas fee status and apply for an eligible undergraduate or postgraduate programme.', 'Think Big — Eligibility'),
   ('mandatory', 'Scholarship applicants must first apply to Bristol and have an application ID.', 'International scholarships — How to apply'),
   ('funding', 'Think Big funding is towards tuition fees, not automatically a full living stipend.', 'Think Big — Scholarship value'),
  ], 'pending': ['Verify exact eligible programme and level, exclusions and fee status.', 'Check 2027 scholarship deadline, application route and award-specific conditions.']},
 'bristol_think_big_research_masters': {
  'cycle': 'Bristol Think Big 2027 guidance, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Think Big is a tuition-support scheme for eligible overseas-fee Bristol applicants; programme eligibility must be confirmed.', 'International scholarships — Eligibility'),
  ], 'pending': ['Confirm whether each research Master\'s route is actually eligible: generic postgraduate coverage does not prove MRes eligibility.', 'Review funding, exclusions, deadline and route-specific requirements.']},
 'nus_research_scholarship': {
  'cycle': 'NUS Graduate School published research scholarship guidance, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Scholarship supports graduate research leading to a higher degree at NUS, including Research Master and PhD.', 'NUS Research Scholarship — Overview'),
   ('mandatory', 'Singapore citizens, permanent residents and international students are listed as possible applicants.', 'NUS Research Scholarship — Eligibility'),
   ('funding', 'Maximum normal scholarship duration is two years for Master\'s and four years for PhD, subject to school determination.', 'NUS Research Scholarship — Duration'),
  ], 'pending': ['Read applicable terms and conditions for progress, teaching duties, restrictions and extensions.', 'Validate admission route, selection criteria and intake-specific nomination.']},
 'nus_asean_research_scholarship': {
  'cycle': 'NUS Graduate School published ASEAN research scholarship guidance, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Research scholarship targets graduate students from ASEAN countries other than Singapore.', 'NUS ASEAN Research Scholarship — Overview'),
   ('mandatory', 'Award funds NUS research leading to a higher degree, including Research Master and PhD pathways.', 'NUS ASEAN Research Scholarship — Overview'),
   ('funding', 'Page describes a full tuition-fee waiver; other stipend/conditions require separate review.', 'NUS ASEAN Research Scholarship — Coverage'),
  ], 'pending': ['Confirm nationality/residency documentation, nomination and admission conditions.', 'Review restrictions, academic selection, cycle and maintenance requirements.']},
 'erasmus_mundus_joint_masters': {
  'cycle': 'European Commission programme guidance, reviewed 2026-12-07; each joint programme runs its own cycle',
  'claims': [
   ('mandatory', 'Applicants must hold a first degree (Bachelor\'s) or be in their final Bachelor year under the programme rules.', 'Erasmus Mundus Joint Masters (students) — Who can apply'),
   ('mandatory', 'Each consortium publishes its own admissions criteria, deadlines and scholarship application procedure.', 'Erasmus Mundus Joint Masters (students) — How to apply'),
   ('funding', 'Erasmus Mundus Joint Masters are Master-level joint programmes; the award and programme need separate checks.', 'Erasmus Mundus Joint Masters — Overview'),
  ], 'pending': ['Select actual Erasmus Mundus joint Master programme before deciding eligibility.', 'Verify consortium-specific degree, nationality, language, programme and scholarship restrictions.']},
 'mext_undergraduate': {
  'cycle': 'Study in Japan MEXT general guidance, reviewed 2026-12-07; recruitment year/embassy varies',
  'claims': [
   ('mandatory', 'MEXT scholarships have distinct student categories, including undergraduate students.', 'MEXT scholarships — Scholarship categories'),
   ('mandatory', 'MEXT recruitment may proceed through embassy recommendation or university recommendation depending on the applicable route.', 'MEXT scholarships — How to apply'),
  ], 'pending': ['Obtain country-specific undergraduate 2027 embassy recruitment guidelines including age, citizenship, education, exams and timetable.', 'Check pathway eligibility, eligible fields, documents, exclusions and any Japanese preparatory course.']},
 'mext_research_students': {
  'cycle': 'Study in Japan MEXT general guidance, reviewed 2026-12-07; research 2026 guidelines available separately',
  'claims': [
   ('mandatory', 'Research students are a distinct MEXT category and recruitment route conditions depend on embassy or university recommendation.', 'MEXT scholarships — Research students and application routes'),
   ('mandatory', 'The university-recommended category and embassy-recommended category can have different award duration and eligibility.', 'MEXT scholarships — Recommendation types'),
  ], 'pending': ['Review embassy/university-specific research 2027 age, nationality, degree prerequisites and placement requirements.', 'Check research proposal, language/testing, field, prior awards and exclusions.']},
 'daad_master_studies': {
  'cycle': 'DAAD Master Studies for All Academic Disciplines listing, reviewed 2026-12-07; target intake depends on origin',
  'claims': [
   ('mandatory', 'Programme funds postgraduate study at a German university after an initial university degree.', 'Study Scholarships Master Studies — Objective/Who can apply'),
   ('mandatory', 'Applicant must provide proof of proficiency in the chosen programme language of instruction.', 'Study Scholarships Master Studies — Language skills'),
   ('mandatory', 'Degree application/admission to the chosen German programme is a separate requirement.', 'Study Scholarships Master Studies — Application and admission'),
  ], 'pending': ['Apply exact country-of-origin call, degree recency, deadline and required documents.', 'Check all duration, study-route exceptions, previous award restrictions and source-specific terms.']},
 'monash_graduate_scholarship': {
  'cycle': 'Monash Graduate Scholarship official listing, reviewed 2026-12-07; applicable round varies',
  'claims': [
   ('mandatory', 'MGS supports Research Doctorate and Research Master students based at Monash in Australia.', 'Monash Graduate Scholarship — Eligibility/Overview'),
   ('mandatory', 'Domestic and international students are within applicant scope, subject to graduate research admission.', 'Monash Graduate Scholarship — Eligibility'),
   ('funding', 'MGS is a living-cost stipend; tuition coverage for international students is not implied by MGS alone.', 'Monash Graduate Scholarship — Benefits'),
  ], 'pending': ['Verify selection and full admissions standards, scholarship round, study load, exclusions and stipend terms.', 'Assess tuition scholarship independently from MGS stipend.']},
 'melbourne_graduate_research_2026_review': {
  'cycle': 'Melbourne Graduate Research Scholarships 2026 official listing, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Applicants for a graduate research degree may be automatically considered when applying by the course closing date.', 'Graduate Research Scholarships — Application process'),
   ('mandatory', 'Scholarship population includes research Masters and doctoral degrees.', 'Graduate Research Scholarships — Eligibility/Benefits'),
   ('funding', 'Living allowance and fee offset are distinct components of graduate research funding.', 'Graduate Research Scholarships — Benefits'),
  ], 'pending': ['Review international-applicant distinctions, current-year amounts and award conditions.', 'Check course-specific entry, research merit/selection, exceptions and prior scholarship history.']},
 'anu_chancellors_international_scholarship': {
  'cycle': 'ANU Chancellor\'s International Scholarship official listing, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Award applies to eligible international undergraduate and postgraduate coursework applicants across distinct regional categories.', 'ANU Chancellor\'s International Scholarship — Overview/Eligibility'),
   ('mandatory', 'Applicants cannot have external sponsorship covering all or part of ANU tuition fees under the published conditions.', 'ANU Chancellor\'s International Scholarship — Eligibility item 5'),
   ('funding', 'Available tuition-fee reductions depend on scholarship category; do not assume universal full funding.', 'ANU Chancellor\'s International Scholarship — Value'),
  ], 'pending': ['Confirm citizenship/residency, regional category, programme, offer and fee classification.', 'Review every eligibility bullet, automatic consideration, scholarship conflict, award year and conditions.']},
 'anu_phd_scholarship': {
  'cycle': 'ANU PhD Scholarship current official listing, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'Applicants must have applied to an ANU PhD or Professional Doctorate by Research programme.', 'ANU PhD Scholarship — Eligibility'),
   ('mandatory', 'Complete supporting documents and referee reports are needed for scholarship consideration.', 'ANU PhD Scholarship — Application process'),
   ('exception', 'Part-time scholarship arrangements have special restrictions, including domestic-candidate conditions.', 'ANU PhD Scholarship — Eligibility/Conditions'),
  ], 'pending': ['Verify citizenship, residency, prior qualifications, award overlap and stipend conditions.', 'Confirm research admission and the correct round and deadline.']},
 'griffith_guprs': {
  'cycle': 'Griffith GUPRS official listing, reviewed 2026-12-07',
  'claims': [
   ('mandatory', 'GUPRS is a competitive scholarship for commencing or enrolled Higher Degree Research candidates.', 'GUPRS — Overview'),
   ('mandatory', 'Some recent Australia Award recipients face a restriction unless the responsible government authority grants approval.', 'GUPRS — Eligibility'),
   ('competitive', 'Selection considers academic merit and research record, not a universal hard GPA cutoff.', 'GUPRS — Selection criteria'),
  ], 'pending': ['Review complete GUPRS conditions, prior awards, exclusions and accepted HDR pathways.', 'Check 2026/2027 competition, admission, English, study load and fee components.']},
}


def proposed_review(sid: str, spec: dict, source_id: str) -> dict:
    return {
      'application_cycle': spec['cycle'],
      'requirements': [],  # No Prolog activation until source-complete, independently audited mapping.
      'research_findings': [
          {'kind': kind, 'statement': statement, 'source_ids': [source_id],
           'evidence_locator': locator, 'mapping_status': 'source_observation_not_automated'}
          for kind, statement, locator in spec['claims']
      ],
      'mandatory_requirements_exhaustive': False,
      'exceptions_reviewed': False,
      'programme_routes_reviewed': False,
      'cycle_evidence_reviewed': False,
      'reviewer_signoff': 'Preliminary provider source extraction 2026-12-07; complete review NOT signed off',
      'unresolved_mandatory_requirements': list(spec['pending']),
      'automated_eligibility_allowed': False,
    }


def plan(current: dict, catalog: list[dict], sources: list[dict]):
    if not isinstance(current, dict) or not isinstance(catalog, list) or not isinstance(sources, list):
        raise ValueError('Expected review mapping and catalog/source arrays')
    by_id = {x['id']:x for x in catalog}
    src = {x['id']:x for x in sources}
    if len(by_id)!=len(catalog) or len(src)!=len(sources):
        raise ValueError('Duplicate catalog/source IDs')
    merged = dict(current)
    newly_added = []
    for sid, spec in EVIDENCE.items():
        record = by_id.get(sid)
        if record is None or len(record.get('source_ids',[]))!=1:
            raise ValueError(f'Unexpected or missing scholarship {sid}')
        source_id = record['source_ids'][0]
        if source_id not in src or not src[source_id].get('url','').startswith('https://'):
            raise ValueError(f'Broken source link {sid}: {source_id}')
        review=proposed_review(sid,spec,source_id)
        if sid in merged:
            if merged[sid]!=review:
                raise ValueError(f'Existing review differs for {sid}; manual merge required')
        else:
            merged[sid]=review
            newly_added.append(sid)
    return merged,newly_added


def main():
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument('--dry-run',action='store_true')
    m.add_argument('--apply',action='store_true')
    args=p.parse_args()
    current=json.loads(REVIEWS.read_text()) if REVIEWS.exists() else {}
    catalog=json.loads(CATALOG.read_text())
    sources=json.loads(SOURCES.read_text())
    merged,added=plan(current,catalog,sources)
    print(f'1C.4d.8: {len(added)} new partial source reviews; total={len(merged)}/{len(catalog)}')
    print('New IDs:',', '.join(added) or '(none)')
    print('Missing reviews:',len(catalog)-len(merged))
    print('No Prolog eligibility, verified rule, or catalog field is modified.')
    if args.dry_run:
        print('Dry run: no file changes')
        return
    REVIEWS.parent.mkdir(parents=True,exist_ok=True)
    if not added:
        print('No changes needed')
        return
    backup=REVIEWS.with_name(REVIEWS.name+'.pre_1c4d8.bak')
    if REVIEWS.exists():
        if backup.exists():
            raise FileExistsError(f'Refusing to overwrite existing backup {backup}')
        shutil.copy2(REVIEWS,backup)
        print('Backup:',backup)
    tmp=REVIEWS.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(merged,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(tmp,REVIEWS)
    print('Saved:',REVIEWS)

if __name__=='__main__':main()
