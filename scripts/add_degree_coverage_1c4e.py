"""ScholarPath 1C.4e: add official-source discovery records for omitted study levels.

Usage from project root:
  python3 scripts/add_degree_coverage_1c4e.py --dry-run
  python3 scripts/add_degree_coverage_1c4e.py

No eligibility automation is enabled. Exact eligibility criteria must be audited
for the identified cycle before SWI-Prolog evaluates these opportunities.
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'verified'
CHECKED = '2026-12-07'

# (id, name, institution, country, degree levels, source, funding category, notes)
CANDIDATES = [
 ('deakin_international_20_merit','Deakin International 20% Merit Scholarship','Deakin University','Australia',['bachelor','master'],'https://www.deakin.edu.au/study/fees-and-scholarships/scholarships/find-a-scholarship/deakin-international-20-merit-scholarship','tuition_scholarship','Coursework programs; program exclusions and academic thresholds require cycle-specific review.'),
 ('deakin_international_excellence','Deakin International Scholarship for Excellence','Deakin University','Australia',['bachelor','master'],'https://www.deakin.edu.au/study/fees-and-scholarships/scholarships/find-a-scholarship/deakin-international-scholarship-for-excellence','tuition_scholarship','Undergraduate and postgraduate coursework; degree-specific grades and country exceptions.'),
 ('deakin_rtp_research','Deakin Australian Government RTP Scholarship','Deakin University','Australia',['master','phd'],'https://www.deakin.edu.au/research/research-degrees/scholarships-and-fees','university_research_scholarship','Research Master or PhD only; stipend/tuition/insurance components must be verified separately.'),
 ('deakin_dupr_research','Deakin University Postgraduate Research Scholarship (DUPR)','Deakin University','Australia',['master','phd'],'https://www.deakin.edu.au/research/research-degrees/scholarships-and-fees','university_research_scholarship','Research Master or PhD only; no automatic funding-combination assumptions.'),
 ('griffith_international_academic_merit','Griffith International Academic Merit Scholarship','Griffith University','Australia',['bachelor','master'],'https://www.griffith.edu.au/international/scholarships-finance/scholarships/international-academic-merit-scholarship','tuition_scholarship','Undergraduate and postgraduate coursework, not HDR; explicit excluded programs.'),
 ('griffith_vice_chancellor_international','Griffith Vice Chancellor’s International Scholarship','Griffith University','Australia',['bachelor','master'],'https://www.griffith.edu.au/international/scholarships-finance/scholarships/vice-chancellors-international-scholarship','tuition_scholarship','Undergraduate and postgraduate coursework; competitive selection and maintenance obligations separate.'),
 ('griffith_guprs','Griffith University Postgraduate Research Scholarship (GUPRS)','Griffith University','Australia',['master','phd'],'https://www.griffith.edu.au/research-study/scholarships/guprs','research_stipend','HDR research master/PhD stipend, not standalone fully funded package.'),
 ('griffith_guiprs','Griffith University International Postgraduate Research Scholarship (GUIPRS)','Griffith University','Australia',['master','phd'],'https://www.griffith.edu.au/research-study/scholarships/guiprs','research_tuition_offset','International HDR tuition offset; possible pairing with stipend requires independent checks.'),
 ('griffith_rtp_stipend','Griffith Australian Government RTP Stipend','Griffith University','Australia',['master','phd'],'https://www.griffith.edu.au/research-study/scholarships/au-gov-research-training-program','research_stipend','HDR stipend; do not conflate RTP funding route with separate fee offsets.'),
 ('griffith_rtp_international_fee_offset','Griffith RTP International Fee Offset','Griffith University','Australia',['master','phd'],'https://www.griffith.edu.au/research-study/scholarships/rtp-international-fee-offset','research_tuition_offset','International HDR fee offset, may be combined with appropriate stipend subject to award rules.'),
 ('melbourne_international_excellence_undergraduate','Melbourne International Excellence Scholarship (Undergraduate)','University of Melbourne','Australia',['bachelor'],'https://scholarships.unimelb.edu.au/awards/melbourne-international-excellence-scholarship-undergraduate','tuition_scholarship','Undergraduate only; award selection based on course-entry scores.'),
 ('melbourne_international_graduate_coursework','Melbourne International Graduate Scholarship','University of Melbourne','Australia',['master'],'https://scholarships.unimelb.edu.au/awards/melbourne-international-graduate-scholarship','tuition_scholarship','Masters coursework; must not be merged with Graduate Research Scholarships.'),
 ('monash_international_merit_undergraduate','Monash International Merit Scholarship','Monash University','Australia',['bachelor'],'https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/international-merit-5770?international=true','tuition_scholarship','Undergraduate course-offer scholarship; do not infer Masters coverage.'),
 ('monash_international_student_excellence_vietnam','Monash International Student Excellence Award (Vietnam)','Monash University','Australia',['bachelor','master'],'https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/monash-international-student-excellence-award-6312-PG','tuition_scholarship','Vietnam-targeted undergraduate and postgraduate coursework; not HDR.'),
 ('anu_phd_scholarship','ANU PhD Scholarship','Australian National University','Australia',['phd'],'https://study.anu.edu.au/scholarships/find-scholarship/anu-phd-scholarship','research_stipend','PhD/HDR stipend; may require separate fee offset for full tuition.'),
 ('uq_international_excellence_coursework','UQ International Excellence Scholarship','University of Queensland','Australia',['bachelor','master'],'https://scholarships.uq.edu.au/scholarship/uq-international-excellence-scholarship','tuition_scholarship','Undergraduate/postgraduate coursework; excludes research postgraduate.'),
 ('unsw_international_student_award','UNSW International Student Award','UNSW Sydney','Australia',['bachelor','master'],'https://www.scholarships.unsw.edu.au/international-student-award','tuition_scholarship','Undergraduate/postgraduate coursework, eligibility by country and exclusions; not HDR.'),
 ('unsw_international_scientia_coursework','UNSW International Scientia Coursework Scholarship','UNSW Sydney','Australia',['bachelor','master'],'https://www.scholarships.unsw.edu.au/scholarships/id/1923','tuition_scholarship','Undergraduate/postgraduate coursework only; highly competitive selection factors.'),
 ('nus_international_undergraduate','NUS International Undergraduate Scholarship','National University of Singapore','Singapore',['bachelor'],'https://www.nus.edu.sg/oam/scholarships/scholarships-for-freshmen-international-students/nus-international-undergraduate-scholarship','undergraduate_scholarship','NUS international Bachelor, MOE Tuition Grant/service obligation considerations.'),
 ('nus_asean_undergraduate','NUS ASEAN Undergraduate Scholarship','National University of Singapore','Singapore',['bachelor'],'https://www.nus.edu.sg/oam/scholarships/scholarships-for-freshmen-international-students/asean-undergraduate-scholarship','undergraduate_scholarship','ASEAN Bachelor; MOE Tuition Grant may carry service obligation.'),
 ('nus_science_technology_undergraduate','NUS Science & Technology Undergraduate Scholarship','National University of Singapore','Singapore',['bachelor'],'https://www.nus.edu.sg/oam/scholarships/scholarships-for-freshmen-international-students/science-technology-undergraduate-scholarship','undergraduate_scholarship','Computing/Engineering/Science undergraduate; exact subject exclusions.'),
 ('nus_asean_masters_coursework','NUS ASEAN Master’s Scholarship','National University of Singapore','Singapore',['master'],'https://masters.nus.edu.sg/scholarships-financial-assistance/detail/nus-asean-master-s-scholarship','tuition_scholarship','Selected Masters programs; verify prior DiscoverNUS study participation and program-specific restrictions.'),
 ('bristol_think_big_research_masters','Bristol Think Big about Research 2026','University of Bristol','United Kingdom',['master'],'https://www.bristol.ac.uk/international/fees-finance/scholarships/think-big-for-researchers/','tuition_scholarship','2026 closed round for 1-year full-time Masters by research; NOT PhD.'),
 ('helsinki_funded_doctoral_researcher','University of Helsinki Funded Doctoral Researcher Positions','University of Helsinki','Finland',['phd'],'https://www.helsinki.fi/en/research/doctoral-school/university-funded-doctoral-researcher-positions','doctoral_employment','Salaried PhD researcher employment, not a tuition scholarship; job selection and doctoral rights separate.'),
 ('maastricht_global_studies_bachelor','UM NL Global Studies Scholarship','Maastricht University','Netherlands',['bachelor'],'https://www.maastrichtuniversity.nl/support/your-studies-begin/coming-maastricht-university-abroad/scholarships/um-nl-global-studies','tuition_scholarship','Bachelor of Global Studies only, outside core CS/IT/AI; retained as discovery, not priority for automated evaluation.'),
 ('oxford_reach_undergraduate','Reach Oxford Scholarship','University of Oxford','United Kingdom',['bachelor'],'https://www.ox.ac.uk/admissions/undergraduate/fees-and-funding/oxford-bursaries-and-scholarships/reach-oxford','undergraduate_scholarship','Countries/courses limited; evidence of low-income country plus financial/political or educational access; may be outside automation scope.'),
]


def read_json(path):
    items=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(items,list) or any(not isinstance(x,dict) for x in items):
        raise ValueError(f'Expected list of objects: {path}')
    return items


def build(existing_scholarships,existing_sources):
    scholarship_ids={r['id'] for r in existing_scholarships}
    source_ids={r['id'] for r in existing_sources}
    new_scholarships=copy.deepcopy(existing_scholarships)
    new_sources=copy.deepcopy(existing_sources)
    added=[]
    for sid,name,provider,country,levels,url,kind,notes in CANDIDATES:
        source_id=f'src_{sid}'
        expected={
          'id':sid,'name':name,'provider':provider,'country':country,
          'countries':[country], 'funding_type':kind,
          'eligible_degree_levels':levels,'fields':['multiple_fields'],
          'source_ids':[source_id], 'application_cycle':'Official source reviewed 2026-12-07; confirm precise cycle before automation',
          'notes':notes,'eligibility_rules':[],
          'verification':{
           'status':'program_existence_verified',
           'requirements_complete':False,
           'eligibility_automation_ready':False,
           'automation_blockers':['Full mandatory requirements, exceptions, programme scope and date-specific criteria not yet audited.']
          },
        }
        source={
          'id':source_id,'country':country,'source_type':'official_provider_or_government_listing',
          'title':f'{provider} — {name}','url':url, 'verified_at':CHECKED,
          'status':'official_source_reviewed',
          'notes':f'Discovery source only. {notes}'
        }
        if sid in scholarship_ids:
            current=next(r for r in existing_scholarships if r['id']==sid)
            if current!=expected:
                raise ValueError(f'Conflicting existing scholarship ID: {sid}')
        else:
            new_scholarships.append(expected);added.append(sid)
        if source_id in source_ids:
            current=next(r for r in existing_sources if r['id']==source_id)
            if current!=source:
                raise ValueError(f'Conflicting existing source ID: {source_id}')
        else:
            new_sources.append(source)
    return new_scholarships,new_sources,added


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--root',type=Path,default=ROOT)
    args=parser.parse_args()
    data=args.root/'data'/'verified'
    scholar_path=data/'scholarships.json'; source_path=data/'sources.json'
    before_sch=read_json(scholar_path);before_src=read_json(source_path)
    after_sch,after_src,added=build(before_sch,before_src)
    print(f'1C.4e: +{len(after_sch)-len(before_sch)} scholarships, +{len(after_src)-len(before_src)} sources')
    print(f'Totals: {len(after_sch)} scholarships, {len(after_src)} sources')
    print('New records: eligibility automation OFF; historical cycles retained')
    print(f'Dry-run: {args.dry_run}')
    if args.dry_run or (after_sch==before_sch and after_src==before_src):
        return
    # Preflight: ensure backups are not silently overwritten.
    for path in (scholar_path,source_path):
        backup=path.with_name(path.name+'.pre_1c4e.bak')
        if backup.exists():
            raise FileExistsError(f'Backup already exists: {backup}. Inspect before rerun.')
    for path in (scholar_path,source_path):
        shutil.copy2(path,path.with_name(path.name+'.pre_1c4e.bak'))
    # Validate JSON serialization before writing.
    sch_text=json.dumps(after_sch,ensure_ascii=False,indent=2)+'\n'
    src_text=json.dumps(after_src,ensure_ascii=False,indent=2)+'\n'
    scholar_path.write_text(sch_text,encoding='utf-8')
    source_path.write_text(src_text,encoding='utf-8')
    print('Updated catalog with backups (.pre_1c4e.bak).')


if __name__=='__main__': main()
