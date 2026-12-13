"""Source-scoped GPA references for *every* ScholarPath scholarship.

Only reviewed rules in data/verified/gpa_reference_rules.json are applied.
This is evidence presentation and arithmetic, never eligibility inference.
SWI-Prolog remains the sole eligibility decision engine.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .verified_catalog import get_verified_scholarships, get_verified_sources

router = APIRouter(prefix="/api/grades", tags=["grade-references"])
ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = ROOT / "data" / "verified" / "gpa_reference_rules.json"
GRIFFITH_MERIT_GPA_SOURCE_ID = "src_griffith_merit_gpa_table_2026_2027"
GRIFFITH_MERIT_GPA_URL = "https://www.griffith.edu.au/__data/assets/pdf_file/0032/2189417/International-Academic-Merit-Scholarship-GPA-Conversion.pdf"
GRIFFITH_MERIT_GPA_AWARD = "griffith_international_academic_merit"
GRIFFITH_MERIT_GPA_CYCLE = "2026-2027"



class GpaReferenceRequest(BaseModel):
    scholarship_id: str = Field(min_length=1)
    original_gpa: float = Field(strict=True)
    original_scale: Literal[4, 10, 100]
    minimum_passing_grade: float | None = Field(default=None, strict=True)
    qualification_type: Literal["tertiary", "secondary"] | None = None
    academic_cycle: str | None = None


def _finite_number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Invalid {name}")
    return float(value)


def _load_rules() -> list[dict]:
    if not RULES_PATH.exists():
        return []
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    if not isinstance(rules, list) or any(not isinstance(r, dict) for r in rules):
        raise ValueError("GPA registry must be a JSON array of objects")
    ids = [r.get("rule_id") for r in rules]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("GPA registry has missing or duplicate rule IDs")
    return rules


def _catalog() -> dict[str, dict]:
    items = get_verified_scholarships()
    ids = [s.get("id") for s in items]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Missing or duplicate scholarship IDs")
    return {s["id"]: s for s in items}


def _verified_rules(catalog: dict[str, dict]) -> dict[str, list[dict]]:
    """Validate every registered rule fail-closed, including stale/orphan rules.

    Official URLs are reviewed evidence references, not arbitrary external
    conversions. A cycle, qualification and source must be explicit.
    """
    by_id: dict[str, list[dict]] = {i: [] for i in catalog}
    for r in _load_rules():
        sid = r.get("scholarship_id")
        if sid not in catalog:
            raise ValueError(f"GPA rule references unknown scholarship: {sid}")
        if r.get("verification_status") != "official_rule_reviewed":
            continue  # Draft rules can be stored but must never execute.
        for field in ("academic_cycle", "qualification_type", "source_url", "method"):
            if not isinstance(r.get(field), str) or not r[field].strip():
                raise ValueError(f"Reviewed GPA rule missing {field}: {r['rule_id']}")
        if not r["source_url"].startswith("https://"):
            raise ValueError(f"Reviewed GPA rule lacks HTTPS source: {r['rule_id']}")
        if r["qualification_type"] not in ("tertiary", "secondary"):
            raise ValueError("Unsupported qualification type")
        if r["method"] == "official_threshold_equivalence":
            # The only implemented table is the reviewed 2026–27 Griffith
            # Merit tertiary table. A URL in a JSON rule is not its own evidence.
            # Future tables need independently reviewed award/cycle bindings.
            if (sid != GRIFFITH_MERIT_GPA_AWARD
                    or r.get("source_id") != GRIFFITH_MERIT_GPA_SOURCE_ID
                    or r["source_url"] != GRIFFITH_MERIT_GPA_URL
                    or r["academic_cycle"] != GRIFFITH_MERIT_GPA_CYCLE
                    or r["qualification_type"] != "tertiary"):
                raise ValueError("Reviewed GPA threshold has an unsupported evidence scope")
            sources = [s for s in get_verified_sources() if s.get("id") == r["source_id"]]
            if (len(sources) != 1 or sources[0].get("url") != r["source_url"]
                    or sources[0].get("source_type") != "official_university_website"
                    or sources[0].get("status") != "official_source_reviewed"
                    or sources[0].get("scholarship_id") != sid
                    or sources[0].get("academic_cycle") != r["academic_cycle"]):
                raise ValueError("Reviewed GPA threshold source is absent, ambiguous or untrusted")
            target = _finite_number(r.get("target_minimum_gpa"), "target minimum")
            target_scale = _finite_number(r.get("target_scale"), "target scale")
            if target != 4.5 or target_scale != 7:
                raise ValueError("Reviewed GPA threshold does not match the published 4.5/7 table")
            rows = r.get("equivalent_source_thresholds")
            if not isinstance(rows, list) or not rows:
                raise ValueError("Threshold table must contain reviewed rows")
            seen = set()
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError("Invalid published threshold table row")
                scale = _finite_number(row.get("scale"), "source scale")
                passing = _finite_number(row.get("pass_mark"), "pass mark")
                threshold = _finite_number(row.get("minimum_gpa"), "equivalent minimum")
                if scale not in (4, 10, 100) or not (0 <= passing < scale and 0 <= threshold <= scale):
                    raise ValueError("Invalid published threshold table row")
                key = (scale, passing)
                if key in seen:
                    raise ValueError("Duplicate published threshold row")
                seen.add(key)
        elif r["method"] == "official_formula":
            # Never evaluate arbitrary expressions from JSON.
            # A source-backed formula can be implemented as an explicit,
            # audited strategy in a future change; until then fail closed.
            by_id[sid].append(r)
            continue
        else:
            raise ValueError(f"Unsupported GPA rule method {r['method']}")
        by_id[sid].append(r)
    return by_id


def list_scholarship_references() -> dict:
    catalog = _catalog()
    verified = _verified_rules(catalog)
    return {
        "catalog_count": len(catalog),
        "scholarships": [
            {
                "id": sid,
                "name": item.get("name", sid),
                "country": item.get("country"),
                "has_reviewed_gpa_reference": bool(verified[sid]),
                "reviewed_cycles": sorted({r["academic_cycle"] for r in verified[sid]}),
                "reference_status": "reviewed_reference_available" if verified[sid] else "not_yet_verified",
            }
            for sid, item in catalog.items()
        ],
        "note": "All scholarships are listed. A missing GPA conversion rule is UNKNOWN, not zero or automatically passing.",
    }


def lookup_reference(request: GpaReferenceRequest) -> dict:
    catalog = _catalog()
    if request.scholarship_id not in catalog:
        raise ValueError(f"Unknown scholarship ID: {request.scholarship_id}")
    score = _finite_number(request.original_gpa, "GPA")
    scale = float(request.original_scale)
    if not 0 <= score <= scale:
        raise ValueError("GPA must be within the original grading scale")
    passing = request.minimum_passing_grade
    if passing is not None:
        passing = _finite_number(passing, "passing grade")
        if not 0 <= passing < scale:
            raise ValueError("Passing grade must be within original scale")
    base = {
        "scholarship_id": request.scholarship_id,
        "scholarship_name": catalog[request.scholarship_id].get("name"),
        "original_gpa": score,
        "original_scale": request.original_scale,
        "converted_gpa": None,
        "eligibility_status": None,
        "source_url": None,
        "academic_cycle": request.academic_cycle,
        "note": "Comparison reference only. Only SWI-Prolog can determine scholarship eligibility.",
    }
    registered = _verified_rules(catalog)[request.scholarship_id]
    if request.qualification_type is None:
        # A reference table may be displayed without asserting the applicant's
        # qualification. Never return an applicable threshold in this branch.
        candidates = [r for r in registered
                      if r["method"] == "official_threshold_equivalence"
                      and (not request.academic_cycle or r["academic_cycle"] == request.academic_cycle)]
        previews = [{"academic_cycle": r["academic_cycle"], "qualification_type": r["qualification_type"],
                     "source_url": r["source_url"], "target_minimum_gpa": r["target_minimum_gpa"],
                     "target_gpa_scale": r["target_scale"],
                     "rows": [row for row in r["equivalent_source_thresholds"] if row["scale"] == scale]}
                    for r in candidates]
        return {**base, "status": "qualification_required" if previews else "no_verified_reference",
                "reference_previews": previews,
                "note": "Select the actual qualification before applying a threshold. Tables shown here are conditional references, not applicant equivalences." if previews else "No reviewed matching reference table is registered."}
    applicable = [r for r in registered
                  if r["qualification_type"] == request.qualification_type]
    if request.academic_cycle:
        applicable = [r for r in applicable if r["academic_cycle"] == request.academic_cycle]
    else:
        cycles = {r["academic_cycle"] for r in applicable}
        if len(cycles) > 1:
            return {**base, "status": "academic_cycle_required", "available_cycles": sorted(cycles),
                    "note": "Multiple official cycles exist: select a cycle before comparing."}
    if not applicable:
        return {**base, "status": "no_verified_reference", "note":
                "No reviewed, cycle- and qualification-specific GPA conversion or threshold equivalence is registered for this scholarship. Consult its official admission requirements."}
    if len(applicable) > 1:
        return {**base, "status": "ambiguous_reference", "note":
                "Multiple applicable GPA rules exist; select the relevant program/route before comparing."}
    r = applicable[0]
    base.update({"academic_cycle": r["academic_cycle"], "source_url": r["source_url"],
                 "source_id": r.get("source_id"), "method": r["method"], "rule_id": r["rule_id"]})
    if r["method"] == "official_formula":
        return {**base, "status": "formula_not_implemented", "note":
                "Official formula metadata exists, but the audited arithmetic implementation is not installed; no conversion was performed."}
    base.update({"target_gpa_scale": r["target_scale"],
                 "target_minimum_gpa": r["target_minimum_gpa"]})
    if passing is None:
        available = sorted({row["pass_mark"] for row in r["equivalent_source_thresholds"]
                            if row["scale"] == scale})
        return {**base, "status": "pass_mark_required", "available_pass_marks": available,
                "reference_previews": [{"academic_cycle": r["academic_cycle"], "qualification_type": r["qualification_type"],
                    "source_url": r["source_url"], "target_minimum_gpa": r["target_minimum_gpa"],
                    "target_gpa_scale": r["target_scale"],
                    "rows": [row for row in r["equivalent_source_thresholds"] if row["scale"] == scale]}],
                "note": "Provide the official passing grade of your issuing institution. It affects which published threshold applies."}
    matches = [row for row in r["equivalent_source_thresholds"]
               if row["scale"] == scale and row["pass_mark"] == passing]
    if not matches:
        return {**base, "status": "no_matching_official_table_row", "note":
                "No row matches the original GPA scale and pass mark. No interpolation, proportional conversion or inferred pass mark is allowed."}
    return {**base, "status": "official_threshold_available",
            "original_scale_threshold": matches[0]["minimum_gpa"],
            "note": "Published equivalent MINIMUM on the student's original scale, not an exact GPA conversion. The table applies to a completed recognised Bachelor or higher degree, or at least one full-time year of recognised graded tertiary study. This is not an eligibility decision."}


@router.get("/scholarships")
def scholarship_gpa_catalog() -> dict:
    try:
        return list_scholarship_references()
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/scholarship-reference")
def scholarship_gpa_reference(payload: GpaReferenceRequest) -> dict:
    try:
        return lookup_reference(payload)
    except ValueError as exc:
        message = str(exc)
        code = 422 if message.startswith(("Invalid", "GPA", "Passing", "Unknown scholarship")) else 500
        raise HTTPException(status_code=code, detail=message) from exc
