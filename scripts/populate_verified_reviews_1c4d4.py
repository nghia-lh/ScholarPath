"""Incrementally add source-grounded, explicitly INCOMPLETE scholarship reviews.

Run from ScholarPath root:
  python3 scripts/populate_verified_reviews_1c4d4.py --dry-run
  python3 scripts/populate_verified_reviews_1c4d4.py --apply

No scholarship eligibility is decided here. This script never edits the catalog,
changes automation-ready, fabricates thresholds, or overwrites existing reviews.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
REVIEW_PATH = ROOT / 'reports' / 'requirement_reviews.json'
CATALOG_PATH = ROOT / 'data' / 'verified' / 'scholarships.json'
SOURCES_PATH = ROOT / 'data' / 'verified' / 'sources.json'


def finding(text: str, source_id: str, section: str, kind='mandatory', field_support='unmapped') -> dict:
    return {'kind': kind, 'statement': text, 'source_ids': [source_id],
            'evidence_locator': section, 'mapping_status': field_support}


def make_review(cycle: str, findings: list[dict], outstanding: list[str],
                requirements: list[dict] | None = None) -> dict:
    return {
        'application_cycle': cycle,
        'requirements': requirements or [],
        'research_findings': findings,
        'mandatory_requirements_exhaustive': False,
        'exceptions_reviewed': False,
        'programme_routes_reviewed': False,
        'cycle_evidence_reviewed': False,
        'reviewer_signoff': 'Preliminary source extraction 2026-12-07; full human release review pending',
        'unresolved_mandatory_requirements': outstanding,
        'automated_eligibility_allowed': False,
    }


def proposed_reviews() -> dict[str, dict]:
    gm = 'src_griffith_international_academic_merit'
    dk = 'src_deakin_international_20_merit'
    hl = 'src_helsinki_international_masters_scholarship'
    gu = 'src_griffith_guiprs'
    return {
        'griffith_international_academic_merit': make_review(
            'Trimester 3 2025; 2026 and 2027 intakes',
            [
                finding('Applicant must be a citizen of a country other than Australia or New Zealand.', gm, 'Eligibility bullets 1–2'),
                finding('Previous-study GPA must be at least 4.5 on the 7-point scale or officially equivalent.', gm, 'Eligibility bullet: minimum GPA', field_support='staging_rule_with_exact_scale'),
                finding('Applicant must meet academic and English entry requirements of their chosen coursework programme.', gm, 'Eligibility: entry requirements'),
                finding('Student must enrol full-time in an eligible 2025 T3, 2026 or 2027 intake.', gm, 'Eligibility: start/attendance'),
                finding('HDR and various named programmes are excluded; international fee-paying status is required.', gm, 'Terms and conditions: international fee-paying; exclusions'),
                finding('Continued tuition deduction depends on course progress, load and other award conditions.', gm, 'Receiving scholarship; terms and conditions', kind='retention'),
            ],
            [
                'Programme exclusions and approved programme/route mapping not fully modelled.',
                'International fee-paying status and admission/English prerequisites are not represented by this one GPA rule.',
                'Official equivalence from other GPA scales requires the university conversion policy; never compare 4.0 and 7.0 directly.',
                'Full terms, scholarship interaction and retention rules need review before activation.',
            ],
            [
                {'id':'griffith_merit_gpa_7_point','kind':'mandatory','family':'academic_grade',
                 'field':'gpa','operator':'minimum','expected':4.5,'scale':'7.0',
                 'source_ids':[gm], 'evidence_locator':'Eligibility — minimum GPA 4.5 on 7 point scale or equivalent',
                 'evidence_reviewed':True},
            ],
        ),
        'deakin_international_20_merit': make_review(
            'Official provider listing reviewed 2026-12-07; precise start cycle to be verified',
            [
                finding('Applicant must be a new international student enrolling in a Deakin degree.', dk, 'Eligibility: new international student'),
                finding('Applicant must meet programme admission including English language requirements.', dk, 'Eligibility: programme entry requirements'),
                finding('For undergraduate study, prior average must be at least 65% or equivalent.', dk, 'Eligibility: undergraduate academic requirement'),
                finding('For postgraduate study, prior average is 65%, except eligible Indian citizens residing in India may qualify at 60%.', dk, 'Eligibility: postgraduate academic requirement'),
                finding('Health quota programmes are excluded, and acceptance of terms is required.', dk, 'Conditions of eligibility'),
            ],
            [
                'Bachelor/postgraduate GPA thresholds require degree-specific OR branches and verified grade equivalence.',
                'Indian nationality plus residency exception must be modelled as a conjunction; cannot apply uniform 65% to all.',
                'Confirm application cycle and all eligible/excluded programmes and scholarship terms.',
                'Admission and English requirements depend on the chosen Deakin degree.',
            ],
        ),
        'helsinki_international_masters_scholarship': make_review(
            '2025/2026 scholarship application round (source states this round)',
            [
                finding('Applicants must be eligible for a University of Helsinki Master’s programme.', hl, 'Scholarship programme — Who is eligible'),
                finding('Applicants must be liable for tuition fees; nationality alone does not fully establish fee liability.', hl, 'Scholarship programme — Who is eligible'),
                finding('Applicants must satisfy entry visa and residence permit requirements.', hl, 'Scholarship programme — Who is eligible'),
                finding('Scholarship application is part of the Master’s application form.', hl, 'How to apply for tuition fee waiver'),
                finding('Tuition waiver may be 50% or 100%; no living-cost scholarship is provided by this programme.', hl, 'Scholarship programme — award categories', kind='funding'),
                finding('Academic excellence and motivation affect competitive allocation.', hl, 'Selection process', kind='competitive'),
                finding('Renewal requires appropriate study progress, stated as at least 55 ECTS/year in the source.', hl, 'Scholarship duration and progress', kind='retention'),
            ],
            [
                'Tuition fee liability/residence permit and programme-specific admission requirements are not fully mapped.',
                'Award selection and subsequent annual continuation must remain separate from initial eligibility.',
                'The 2025/26 source round needs cycle-specific exception and programme verification.',
            ],
        ),
        'griffith_guiprs': make_review(
            '2026 Conditions of Award (effective 1 January 2026)',
            [
                finding('GUIPRS is a tuition fee offset for HDR students, rather than a living stipend.', gu, 'Overview; 2026 Conditions of Award', kind='funding'),
                finding('Research Master/MPhil and doctoral award durations differ.', gu, 'Conditions of Award 4.4 Duration', kind='funding'),
                finding('The award normally requires on-campus enrolment and full-time study, subject to approved exceptions.', gu, 'Conditions of Award 4.2–4.3'),
                finding('Selection considers academic merit, research potential and research environment.', gu, 'Selection criteria', kind='competitive'),
                finding('A GUIPRS can be held alongside a separately granted living allowance scholarship; this is not automatic full funding.', gu, 'Related research scholarships', kind='funding'),
            ],
            [
                'Full applicant eligibility and exclusions in 2026 Conditions of Award section 1 not yet audited.',
                'Approved part-time/remote variations and prior scholarship history need precise review.',
                'Tuition offset must not be misreported as stipend or full living-cost funding.',
                'Admission, stipend pairing and supervisor/research fit require independent checks.',
            ],
        ),
    }


def plan(current: dict, scholarships: list[dict], sources: list[dict]) -> tuple[dict, list[str]]:
    if not isinstance(current, dict) or not isinstance(scholarships, list) or not isinstance(sources, list):
        raise ValueError('Expected reviews object and catalog/source arrays')
    by_id = {s['id']:s for s in scholarships}
    src_by_id = {s['id']:s for s in sources}
    if len(by_id)!=len(scholarships) or len(src_by_id)!=len(sources):
        raise ValueError('Duplicate scholarship or source ID')
    additions = proposed_reviews()
    for sid, review in additions.items():
        if sid not in by_id:
            raise ValueError(f'Cannot find scholarship: {sid}')
        for claim in review['requirements'] + review['research_findings']:
            for source_id in claim['source_ids']:
                if source_id not in src_by_id or source_id not in by_id[sid].get('source_ids', []):
                    raise ValueError(f'Broken source link: {sid} / {source_id}')
    merged = dict(current)
    added=[]
    for sid, review in additions.items():
        if sid in current:
            if current[sid] != review:
                raise ValueError(f'Existing review differs for {sid}; refusing to overwrite research')
        else:
            merged[sid]=review
            added.append(sid)
    return merged, added


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args=p.parse_args()
    current = json.loads(REVIEW_PATH.read_text(encoding='utf-8')) if REVIEW_PATH.exists() else {}
    catalog=json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    sources=json.loads(SOURCES_PATH.read_text(encoding='utf-8'))
    merged,added=plan(current,catalog,sources)
    print(f'1C.4d.4: {len(added)} new partial source reviews; total reviews={len(merged)} / scholarships={len(catalog)}')
    print('New IDs:', ', '.join(added) or '(none)')
    print('All reviews remain INCOMPLETE; live automation flags unchanged.')
    if args.dry_run:
        print('Dry run: no files changed')
        return
    REVIEW_PATH.parent.mkdir(parents=True,exist_ok=True)
    if REVIEW_PATH.exists() and added:
        backup = REVIEW_PATH.with_suffix('.json.pre_1c4d4.bak')
        if backup.exists():
            raise FileExistsError(f'Existing backup: {backup}; preserve it before another update')
        shutil.copy2(REVIEW_PATH,backup)
        print('Backup:',backup)
    if added or not REVIEW_PATH.exists():
        temp=REVIEW_PATH.with_suffix('.json.tmp')
        temp.write_text(json.dumps(merged,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        temp.replace(REVIEW_PATH)
    print('Saved:',REVIEW_PATH)


if __name__=='__main__':
    main()
