"""Build a source-linked, explicitly UNVERIFIED requirement workbook for every scholarship.

Run from ScholarPath project root:
    python3 scripts/build_requirement_workbook_1c4d.py
    python3 scripts/build_requirement_workbook_1c4d.py --out reports/my_review.json

No catalog mutation. No eligibility rules or automation-ready flags are created.
Existing output is not overwritten unless --overwrite is supplied.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = [
    "nationality_or_residency", "degree_and_study_mode", "academic_grade",
    "language_qualification", "age_or_graduation_date", "research_qualification",
    "experience", "admission_or_offer", "prior_funding_or_enrolment",
    "eligible_programme_or_route", "documents", "exceptions",
    "application_cycle", "funding_components", "other_mandatory",
]

# Grounded *partial* findings; these are research notes, NOT executable rules.
# Never infer a verified GPA conversion or waive a programme-specific condition.
SEED_NOTES = {
    "griffith_international_academic_merit": [
        {
            "family": "academic_grade",
            "finding": "Published minimum previous-study GPA of 4.5 on the 7-point scale or officially accepted equivalent; conversion requires official rules.",
            "url": "https://www.griffith.edu.au/international/scholarships-finance/scholarships/international-academic-merit-scholarship",
        },
        {
            "family": "eligible_programme_or_route",
            "finding": "Undergraduate/postgraduate coursework; full-time; excludes HDR and specifically listed courses and delivery arrangements. Review full exclusion list for the selected 2026/2027 intake.",
            "url": "https://www.griffith.edu.au/international/scholarships-finance/scholarships/international-academic-merit-scholarship",
        },
    ],
    "deakin_international_20_merit": [
        {
            "family": "academic_grade",
            "finding": "Published undergraduate prior-study average at least 65% or equivalent; verify other degree-level rules and country exceptions separately.",
            "url": "https://www.deakin.edu.au/study/fees-and-scholarships/scholarships/find-a-scholarship/deakin-international-20-merit-scholarship",
        },
        {
            "family": "eligible_programme_or_route",
            "finding": "New international students applying for an eligible Deakin degree; exclusions and programme English/admission requirements still require review.",
            "url": "https://www.deakin.edu.au/study/fees-and-scholarships/scholarships/find-a-scholarship/deakin-international-20-merit-scholarship",
        },
    ],
    "helsinki_international_masters_scholarship": [
        {
            "family": "admission_or_offer",
            "finding": "Scholarship application accompanies application to an eligible international Master's programme; separate admission criteria still apply.",
            "url": "https://www.helsinki.fi/en/admissions-and-education/apply-bachelors-and-masters-programmes/tuition-fees-and-scholarship-programme",
        },
        {
            "family": "nationality_or_residency",
            "finding": "Tuition-fee liability is central to the waiver; do not equate it automatically with nationality alone.",
            "url": "https://www.helsinki.fi/en/admissions-and-education/apply-bachelors-and-masters-programmes/tuition-fees-and-scholarship-programme",
        },
    ],
}


def read_catalog(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    base = root / "data" / "verified"
    scholarships = json.loads((base / "scholarships.json").read_text(encoding="utf-8"))
    sources = json.loads((base / "sources.json").read_text(encoding="utf-8"))
    if not isinstance(scholarships, list) or not isinstance(sources, list):
        raise ValueError("Expected JSON arrays for scholarships and sources")
    if not all(isinstance(x, dict) for x in scholarships + sources):
        raise ValueError("Catalog entries must be objects")
    return scholarships, sources


def build_workbook(scholarships: list[dict[str, Any]], sources: list[dict[str, Any]]) -> dict[str, Any]:
    ids = [x.get("id") for x in scholarships]
    if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("Scholarship IDs must be unique non-empty strings")
    source_index = {s.get("id"): s for s in sources}
    if len(source_index) != len(sources):
        raise ValueError("Duplicate source IDs")

    entries = []
    for item in scholarships:
        sid = item["id"]
        source_ids = item.get("source_ids", [])
        if not isinstance(source_ids, list):
            raise ValueError(f"Invalid source_ids: {sid}")
        linked = [
            {"id": src, "url": source_index[src].get("url"), "title": source_index[src].get("title")}
            for src in source_ids if src in source_index
        ]
        missing = [src for src in source_ids if src not in source_index]
        seeds = SEED_NOTES.get(sid, [])
        # This records what reviewers should investigate, not invented conditions.
        entries.append({
            "scholarship_id": sid,
            "name": item.get("name"),
            "provider": item.get("provider"),
            "country": item.get("country"),
            "catalogue_degree_levels": item.get("eligible_degree_levels", []),
            "cycle_to_verify": None,
            "application_deadline_status": "not_used_to_filter",
            "source_registry_links": linked,
            "broken_source_ids": missing,
            "research_notes_partial_not_rules": seeds,
            "criterion_family_checklist": {f: "not_fully_reviewed" for f in FAMILIES},
            "unhandled_criterion_families": None,
            "all_mandatory_requirements_enumerated": False,
            "programme_and_route_exceptions_reviewed": False,
            "each_mandatory_requirement_has_primary_evidence": False,
            "manual_review_limitations": [],
            "status": "needs_full_source_audit",
            "prolog_activation_allowed": False,
        })
    return {
        "purpose": "source_research_workbook_not_eligibility_evaluation",
        "generated_on": date.today().isoformat(),
        "catalog_count": len(scholarships),
        "family_vocabulary": FAMILIES,
        "preliminary_source_note_count": sum(len(e["research_notes_partial_not_rules"]) for e in entries),
        "verified_eligibility_rule_count_added": 0,
        "scholarships": entries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=Path("reports/scholarship_requirement_workbook.json"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    scholarships, sources = read_catalog(args.root)
    report = build_workbook(scholarships, sources)
    target = args.out if args.out.is_absolute() else args.root / args.out
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not args.overwrite:
        raise SystemExit(f"Refusing to overwrite review work: {target}. Use --out or --overwrite deliberately.")
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Requirement workbook: {target}")
    print(f"Scholarships: {report['catalog_count']}")
    print(f"Grounded preliminary findings: {report['preliminary_source_note_count']}")
    print("Verified rules activated: 0 (by design)")
    print("All cycles/deadlines retained; source review is required before Prolog eligibility decisions.")


if __name__ == "__main__":
    main()
