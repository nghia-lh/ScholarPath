"""ScholarPath 1C.4c: add source-backed discovery-only scholarships.

Usage from project root:
  python3 scripts/add_scholarships_1c4c.py --dry-run
  python3 scripts/add_scholarships_1c4c.py

Idempotent; preserves existing records; does not alter Prolog.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKED = "2026-12-07"

# (id, title, provider, country, degree levels, cycle,
#  funding type, official primary URL, scope note)
CANDIDATES = [
    ("melbourne_graduate_research_2026_review", "Graduate Research Scholarships", "University of Melbourne", "Australia", ["master", "phd"], "2026 official listing", "university_research_scholarship", "https://scholarships.unimelb.edu.au/awards/graduate-research-scholarships", "Graduate research admission/enrolment and competitive selection; research master's, not coursework master's."),
    ("csc_bilateral_2025_26_research_candidate", "Chinese Government Scholarship — Bilateral (route review)", "China Scholarship Council", "China", ["bachelor", "master", "phd"], "2025/2026 Dominica embassy example", "government_scholarship", "https://dm.china-embassy.gov.cn/eng/zdgx/202412/t20241214_11544360.htm", "HISTORICAL ROUTE EXAMPLE ONLY: Dominica embassy notice does not establish a Vietnamese application route, nationality eligibility or universal CSC rules."),
    ("monash_graduate_scholarship", "Monash Graduate Scholarship (MGS)", "Monash University", "Australia", ["master", "phd"], "2026/2027 official listing", "university_research_scholarship", "https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/monash-graduate-scholarship-mgs", "Research degree stipend; merit selection and graduate research admission separate."),
    ("monash_international_tuition_scholarship", "Monash International Tuition Scholarship (MITS)", "Monash University", "Australia", ["master", "phd"], "2026/2027 official listing", "tuition_scholarship", "https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/international-tuition-scholarship", "International research students; English language and research admission required; tuition and OSHC only."),
    ("monash_rtp_stipend", "Monash Research Training Program (RTP) Stipend", "Monash University", "Australia", ["master", "phd"], "2026/2027 official listing", "government_research_stipend", "https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/research-training-program-scholarship", "Research degree stipend. Do not confuse with RTP fee offset or duplicate MGS award."),
    ("anu_university_research_scholarship", "ANU University Research Scholarship", "Australian National University", "Australia", ["master", "phd"], "2026/2027 official listing", "university_research_scholarship", "https://study.anu.edu.au/scholarships/find-scholarship/anu-university-research-scholarships", "Higher degree by research; admission and competitive research merit."),
    ("anu_chancellors_international_scholarship", "ANU Chancellor's International Scholarship", "Australian National University", "Australia", ["bachelor", "master"], "2026/2027 official listing", "tuition_scholarship", "https://study.anu.edu.au/scholarships/find-scholarship/anu-chancellors-international-scholarship", "Region/category-dependent award and eligible program admission offer; research degrees must be checked separately."),
    ("uq_graduate_research_school_scholarship", "UQ Graduate Research School Scholarships (including RTP)", "University of Queensland", "Australia", ["master", "phd"], "2026/2027 official listing", "university_research_scholarship", "https://scholarships.uq.edu.au/scholarship/graduate-school-scholarships-uqgss-%E2%80%93-includes-rtp", "UQ research selection and admissions. RTP and UQGRSS may be alternative funding channels, not independent awards."),
    ("unsw_rtp_international_scholarship", "UNSW Research Training Program International (RTPI)", "UNSW Sydney", "Australia", ["master", "phd"], "2026/2027 official listing", "government_research_scholarship", "https://www.unsw.edu.au/research/hdr/scholarships", "International higher degree research; consult award-specific rules and round."),
    ("fulbright_vietnamese_student_program", "Fulbright Vietnamese Student Program", "US Mission in Vietnam / Fulbright", "United States", ["master"], "2027/2028 historical application round", "government_scholarship", "https://foreign.fulbrightonline.org/about/foreign-student-program?country=vietnam", "Vietnamese route; historic US Mission announcement also needed for complete work-experience, exclusion and language rules. Do not confuse with Fulbright US Student Program."),
    ("caldwell_international_student_academic", "International Student Academic Scholarship", "Caldwell University", "United States", ["bachelor"], "Historic EducationUSA listing", "university_merit_scholarship", "https://educationusa.state.gov/node/17973", "EducationUSA lists Caldwell award; exact historical cycle, admissions and eligibility details require archival confirmation."),
    ("beijing_government_scholarship", "Beijing Government Scholarship for International Students", "Beijing Municipal Government", "China", ["bachelor", "master", "phd"], "2026 published procedures", "government_scholarship", "https://english.beijing.gov.cn/studyinginbeijing/news/202601/t20260123_4459326.html", "Categories A/B/C, university nomination, language route, prior scholarship restrictions and age/degree conditions must be separated."),
    ("tsinghua_tuition_scholarship", "Tsinghua University Tuition Scholarship", "Tsinghua University", "China", ["master", "phd"], "2026/2027 official listing", "tuition_scholarship", "https://yz.tsinghua.edu.cn/en/Financial_Aid/Financial_Aid_System.htm", "Graduate scholarship; program admission and university selection rules need separate evidence."),
    ("oxford_clarendon_scholarship", "Clarendon Scholarships", "University of Oxford", "United Kingdom", ["master", "phd"], "2026/2027 official listing", "university_scholarship", "https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants", "Graduate course application by scholarship deadline; competitive academic selection is not a guaranteed award."),
    ("bristol_think_big_scholarship", "Think Big Scholarships", "University of Bristol", "United Kingdom", ["bachelor", "master"], "2026/2027 official listing", "tuition_scholarship", "https://www.bristol.ac.uk/students/support/finances/scholarships/think-big-scholarships/", "International fee status and eligible taught courses; distinguish undergraduate and postgraduate offers."),
    ("helsinki_international_masters_scholarship", "University of Helsinki Scholarship Programme", "University of Helsinki", "Finland", ["master"], "2026/2027 official listing", "tuition_scholarship", "https://www.helsinki.fi/en/admissions-and-education/apply-bachelors-and-masters-programmes/tuition-fees-and-scholarship-programme", "International master's and tuition fee liability; admission and selection separate."),
    ("maastricht_nl_high_potential_scholarship", "Maastricht University NL-High Potential Scholarship", "Maastricht University", "Netherlands", ["master"], "2027/2028", "university_scholarship", "https://www.maastrichtuniversity.nl/studeren/toelating-inschrijving/financing-your-studies/scholarships/maastricht-university-nl-high", "Participating master's only, non-EU status, GPA, age, past Netherlands study, immigration conditions and ambassador commitments; full audit before automation."),
]

# The exact source-backed Knight-Hennessy item from the earlier unexecuted draft.
OLD_EXCLUDED_ID = "knight_hennessy_2027"
OLD_EXCLUDED_SOURCE = "src_knight_hennessy_2027_eligibility"


def load_array(path: Path) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        raise ValueError(f"Expected array of objects: {path}")
    ids = [r.get("id") for r in rows]
    if any(not isinstance(i, str) or not i for i in ids) or len(ids) != len(set(ids)):
        raise ValueError(f"Invalid or duplicate IDs: {path}")
    return rows


def additions() -> tuple[list[dict], list[dict]]:
    sources, awards = [], []
    for sid, name, provider, country, degrees, cycle, funding, url, note in CANDIDATES:
        source_id = f"src_{sid}"
        sources.append({"id": source_id, "country": country,
                        "source_type": "official_provider_or_government_listing",
                        "title": f"{provider} — {name}", "url": url,
                        "verified_at": CHECKED, "status": "official_source_reviewed",
                        "notes": f"Discovery source; application cycle: {cycle}. {note}"})
        awards.append({"id": sid, "name": name, "provider": provider,
                       "country": country, "countries": [country],
                       "funding_type": funding, "eligible_degree_levels": degrees,
                       "fields": ["multiple_fields"], "source_ids": [source_id],
                       "application_cycle": cycle, "notes": note,
                       "eligibility_rules": [], "verification": {
                           "status": "program_existence_verified",
                           "requirements_complete": False,
                           "eligibility_automation_ready": False,
                           "automation_blockers": [
                               "Complete mandatory conditions for this application cycle, exceptions, program/route scope and evidence have not been audited."
                           ]}})
    return sources, awards


def merge(old: list[dict], new: list[dict], kind: str) -> tuple[list[dict], int]:
    index = {r["id"]: r for r in old}
    out, added = list(old), 0
    for r in new:
        found = index.get(r["id"])
        if found is None:
            out.append(r)
            index[r["id"]] = r
            added += 1
        elif found != r:
            # Never replace a previously reviewed record (or an old version of this script).
            raise ValueError(f"{kind} ID conflict: {r['id']}; review manually, no changes written")
    return out, added


def plan(root: Path) -> tuple[list[dict], list[dict], int, int, bool]:
    folder = root / "data" / "verified"
    orig_sources = load_array(folder / "sources.json")
    orig_awards = load_array(folder / "scholarships.json")
    excluded = [x for x in orig_awards if x["id"] == OLD_EXCLUDED_ID]
    if excluded and not all(x.get("provider") == "Stanford University" for x in excluded):
        raise ValueError("Knight-Hennessy ID exists with unexpected content; refusing to remove")
    old_awards = [x for x in orig_awards if x["id"] != OLD_EXCLUDED_ID]
    old_sources = orig_sources[:]
    # Delete the old source only when nothing else references it.
    used = {s for a in old_awards for s in a.get("source_ids", [])}
    if OLD_EXCLUDED_SOURCE not in used:
        old_sources = [x for x in old_sources if x["id"] != OLD_EXCLUDED_SOURCE]
    src_new, awards_new = additions()
    # If a previous 1C.4c version added Melbourne and CSC, keep them intact
    # rather than overwriting them. Their old primary sources stay linked.
    old_ids = {x["id"] for x in old_awards}
    src_by_id = {x["id"]: x for x in src_new}
    filtered_awards = [x for x in awards_new if x["id"] not in old_ids]
    filtered_sources = [src_by_id[x["source_ids"][0]] for x in filtered_awards]
    sources, ns = merge(old_sources, filtered_sources, "source")
    awards, na = merge(old_awards, filtered_awards, "scholarship")
    known = {x["id"] for x in sources}
    missing = {s for a in awards for s in a.get("source_ids", []) if s not in known}
    if missing:
        raise ValueError(f"Missing source references: {sorted(missing)}")
    return sources, awards, ns, na, bool(excluded)


def write_with_backup(path: Path, rows: list[dict]) -> None:
    backup = path.with_name(path.name + ".pre_1c4c.bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    content = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    src, awards, ns, na, removed = plan(args.root)
    print(f"1C.4c: +{na} scholarship records, +{ns} sources; Knight-Hennessy removed={removed}")
    print(f"Totals: {len(awards)} scholarships, {len(src)} sources")
    print("New records: requirements_complete=false; eligibility_automation_ready=false")
    if args.dry_run:
        print("Dry run — no files changed")
        return
    folder = args.root / "data" / "verified"
    write_with_backup(folder / "sources.json", src)
    write_with_backup(folder / "scholarships.json", awards)
    print("Catalog updated; *.pre_1c4c.bak preserved")


if __name__ == "__main__":
    main()
