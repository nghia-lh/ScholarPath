"""Evidence-gated SWI-Prolog *programme field fit*, not eligibility.

Programmes come ONLY from the verified catalogue. Student profiles supply the
requested field, never a programme's research areas or evidence. Missing
research-area review produces UNKNOWN, not a false exclusion or fake match.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .academic_fields import ACADEMIC_FIELDS
from .scholarship_prolog_bridge import prolog_value
from .verified_catalog import get_verified_programs, get_verified_sources, get_verified_scholarships

RULES = Path(__file__).resolve().parents[2] / "prolog/core/programme_fit.pl"
TARGETS = {item["id"] for item in ACADEMIC_FIELDS} - {"other"}
STATES = {"direct_match", "interdisciplinary_match", "not_matched", "unknown"}
REVIEWED = {"official_source_reviewed", "official_source_reviewed_partial"}


def _unique_source_rows(rows):
    """An ambiguous source ID cannot establish provenance."""
    out, duplicates = {}, set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            continue
        sid = row["id"]
        if sid in out:
            duplicates.add(sid)
        out[sid] = row
    return {sid: row for sid, row in out.items() if sid not in duplicates}


class ProgrammeFitInputError(ValueError):
    """A requested programme/field does not exist in the controlled catalogue."""


def _verified_source_ids(programme: dict[str, Any], sources: dict[str, dict[str, Any]]) -> set[str]:
    """Gate Prolog field facts against the *actual* reviewed programme source.

    A matching source ID alone is insufficient: a different scholarship source,
    downgraded/removed university source, or a source for another programme
    cannot justify an academic field match. Sources lacking a program_id may
    still identify the programme through the catalogue's explicit source_id.
    """
    verification = programme.get("verification")
    if not isinstance(verification, dict):
        return set()
    primary = verification.get("source_id")
    source = sources.get(primary) if isinstance(primary, str) else None
    if not (isinstance(source, dict)
            and source.get("source_type") == "official_university_website"
            and str(source.get("status", "")) in REVIEWED
            and str(verification.get("status", "")) in REVIEWED
            and isinstance(source.get("url"), str)
            and source["url"].startswith("https://")
            and source.get("country") == programme.get("country")
            and source.get("program_id", programme.get("id")) == programme.get("id")):
        return set()
    return {primary}


def _verified_interdisciplinary_fields(programme: dict[str, Any], sources: dict[str, dict[str, Any]],
                                       approved_sources: set[str], *, used_sources: set[str] | None = None) -> list[str]:
    """Interdisciplinary matches require source-backed programme-specific review.

    A source from *another* university/degree must not be borrowed as evidence.
    Separate supplementary sources are allowed only with an explicit binding to
    this programme, a reviewed excerpt, and an intact official source record.
    """
    entries = programme.get("verified_interdisciplinary_fields", [])
    if not isinstance(entries, list):
        return []
    fields = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        field = entry.get("field")
        source_id = entry.get("source_id")
        source = sources.get(source_id) if isinstance(source_id, str) else None
        if (isinstance(field, str) and field in TARGETS
                and entry.get("reviewed_for_programme_cycle") is True
                and entry.get("programme_id") == programme.get("id")
                and isinstance(entry.get("evidence_excerpt"), str)
                and bool(entry["evidence_excerpt"].strip())
                and isinstance(source, dict)
                and source.get("source_type") == "official_university_website"
                and str(source.get("status", "")) in REVIEWED
                and source.get("country") == programme.get("country")
                and isinstance(source.get("url"), str)
                and source["url"].startswith("https://")
                and source.get("url") == entry.get("source_url")
                and (source_id in approved_sources
                     or source.get("program_id") == programme.get("id"))):
            fields.append(field)
            if used_sources is not None:
                used_sources.add(source_id)
    return sorted(set(fields))


def _prolog_fit(target: str, direct: list[str], interdisciplinary: list[str], exhaustive: bool) -> str:
    swipl = shutil.which("swipl")
    if not swipl:
        return "unknown"  # No Python rule evaluation or invented conclusion.
    goal = (
        "programme_fit:classify_programme_fit("
        f"{prolog_value(target)},{prolog_value(direct)},"
        f"{prolog_value(interdisciplinary)},{'true' if exhaustive else 'false'},S),"
        "write(S)"
    )
    try:
        completed = subprocess.run(
            [swipl, "-q", "-s", str(RULES), "-g", goal, "-t", "halt"],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (subprocess.TimeoutExpired, OSError, UnicodeError) as exc:
        raise RuntimeError("SWI-Prolog execution unavailable or timed out") from exc
    if completed.returncode or completed.stdout.strip() not in STATES:
        raise RuntimeError("SWI-Prolog programme field fit evaluation failed")
    return completed.stdout.strip()


def assess_programme_field_fit(programme_id: str, target_field: str) -> dict[str, Any]:
    if not isinstance(target_field, str) or target_field not in TARGETS:
        raise ProgrammeFitInputError("Unsupported target academic field")
    if not isinstance(programme_id, str) or not programme_id:
        raise ProgrammeFitInputError("Programme id is required")
    programmes = [p for p in get_verified_programs() if p.get("id") == programme_id]
    if len(programmes) != 1:
        raise ProgrammeFitInputError("Programme not found in verified catalog")
    p = programmes[0]
    source_rows = _unique_source_rows(get_verified_sources())
    approved_sources = _verified_source_ids(p, source_rows)
    direct = []
    cross = []
    exhaustive = False
    used_sources = set(approved_sources)
    if approved_sources:
        fields = p.get("fields")
        proposed = [p.get("field"), *(fields if isinstance(fields, list) else [])]
        direct = sorted({field for field in proposed if isinstance(field, str) and field in TARGETS})
        cross = _verified_interdisciplinary_fields(p, source_rows, approved_sources, used_sources=used_sources)
        # Exhaustiveness is an explicit reviewed claim, NEVER a default.
        scope = p.get("field_scope_review") or {}
        exhaustive = (
            isinstance(scope, dict)
            and scope.get("exhaustive_for_programme_cycle") is True
            and isinstance(scope.get("source_id"), str)
            and scope.get("source_id") in approved_sources
            and (fields is None or isinstance(fields, list) and all(isinstance(f, str) and f in TARGETS for f in fields))
            and isinstance(p.get("field"), str) and p["field"] in TARGETS
        )
    state = _prolog_fit(target_field, direct, cross, exhaustive) if approved_sources else "unknown"
    return {
        "programme_id": programme_id,
        "target_field": target_field,
        "programme_fit": state,
        "reasoning_engine": "swi_prolog" if approved_sources and shutil.which("swipl") else "unavailable",
        "field_source_ids": sorted(used_sources),
        "interdisciplinary_field_source_reviewed": bool(cross),
        "admission_eligibility": "not_evaluated",
        "scholarship_eligibility": "not_evaluated",
        "funding_award": "not_evaluated",
        "notice": "Programme discovery fit only. Field matching does not establish admission or scholarship eligibility.",
    }

# Official study-mode availability is a *catalogue fact*, not a Prolog
# admission/scholarship verdict. Missing review must never hide an opportunity.
STUDY_MODES = {"full_time", "part_time"}


def reviewed_programme_study_mode(programme: dict[str, Any], requested: str | None,
                                  sources: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Report whether a chosen mode is explicitly published on an intact course source.

    An unlisted mode is NOT labelled unavailable: the page may be incomplete,
    old, or a faculty may offer a case-specific arrangement.
    """
    if requested is not None and (not isinstance(requested, str) or requested not in STUDY_MODES):
        raise ProgrammeFitInputError("Unsupported study mode")
    if requested is None:
        return {"requested_study_mode": None, "study_mode_discovery": "not_requested",
                "study_mode_source_url": None}
    evidence = programme.get("study_mode_evidence")
    verification = programme.get("verification") or {}
    if not isinstance(evidence, dict):
        evidence = {}
    source_id = evidence.get("source_id")
    source = sources.get(source_id) if isinstance(source_id, str) else None
    published = programme.get("study_mode_options")
    # Reuse the same primary-source provenance gate as SWI-Prolog field fit.
    # A same-URL source that has been reassigned to a different programme or
    # country must never certify published study-mode availability.
    approved_sources = _verified_source_ids(programme, sources)
    verified = (isinstance(source, dict)
                and source_id in approved_sources
                and source.get("status") == "official_source_reviewed"
                and source.get("url") == evidence.get("source_url")
                and isinstance(evidence.get("evidence_excerpt"), str)
                and bool(evidence["evidence_excerpt"].strip())
                and isinstance(published, list)
                and all(isinstance(x, str) and x in STUDY_MODES for x in published))
    if not verified:
        return {"requested_study_mode": requested, "study_mode_discovery": "unknown",
                "study_mode_source_url": None}
    return {
        "requested_study_mode": requested,
        "study_mode_discovery": "published_option" if requested in published else "not_documented_on_reviewed_page",
        "study_mode_source_url": source["url"],
    }


def _reviewed_candidate_scholarship_links(programme: dict[str, Any],
                                           source_rows: dict[str, dict[str, Any]],
                                           scholarship_ids: set[str]) -> list[dict[str, Any]]:
    """Only display scholarship *discovery* links with intact catalog provenance.

    A linked scholarship is merely a potential route. Never turn a link into
    eligibility, an admission decision, funding compatibility or an award.
    Malformed, unknown or re-assigned records must not be advertised as verified.
    """
    raw = programme.get("verified_scholarship_links", [])
    if not isinstance(raw, list):
        return []
    approved = []
    seen = set()
    for link in raw:
        if not isinstance(link, dict):
            continue
        sid = link.get("scholarship_id")
        source_id = link.get("source_id")
        source = source_rows.get(source_id) if isinstance(source_id, str) else None
        if (not isinstance(sid, str) or sid not in scholarship_ids
                or sid in seen
                or not isinstance(source, dict)
                or source.get("status") != "official_source_reviewed"
                or source.get("source_type") not in ("official_university_website", "official_provider_or_government_listing")
                or source.get("country") != programme.get("country")
                or not isinstance(source.get("url"), str)
                or not source["url"].startswith("https://")
                or link.get("stage") != "potential_consideration_only"
                or link.get("guaranteed") is not False):
            continue
        # A source bound to a different programme or scholarship cannot be reused.
        if (source.get("program_id") not in (None, programme.get("id"))
                or source.get("scholarship_id") not in (None, sid)):
            continue
        seen.add(sid)
        approved.append({"scholarship_id": sid, "source_id": source_id,
                         "stage": "potential_consideration_only", "guaranteed": False})
    return approved


# Batch 223: decision-support shortlist over the real, reviewed programme catalogue.
# Ranking here is presentation of individual SWI-Prolog *fit* verdicts, never a
# scholarship eligibility score or an admission selection prediction.
def assess_programme_field_matches(
    target_field: str | None = None,
    *,
    degree_level: str | None = None,
    only_matches: bool = False,
    study_mode: str | None = None,
) -> dict[str, Any]:
    if target_field is not None and (not isinstance(target_field, str) or target_field not in TARGETS):
        raise ProgrammeFitInputError("Unsupported target academic field")
    allowed_degrees = {"bachelor", "master", "research_master", "phd"}
    if degree_level is not None and degree_level not in allowed_degrees:
        raise ProgrammeFitInputError("Unsupported degree level")
    if study_mode is not None and study_mode not in STUDY_MODES:
        raise ProgrammeFitInputError("Unsupported study mode")
    sources = _unique_source_rows(get_verified_sources())
    programmes = get_verified_programs()
    scholarship_ids = {row.get("id") for row in get_verified_scholarships() if isinstance(row.get("id"), str)}
    results = []
    for p in programmes:
        if degree_level is not None and p.get("degree_level") != degree_level:
            continue
        if not isinstance(p.get("id"), str):
            continue
        assessment = (assess_programme_field_fit(p["id"], target_field) if target_field is not None
                      else {"programme_fit": "unknown", "field_source_ids": [], "reasoning_engine": "not_evaluated"})
        primary_sources = sorted(_verified_source_ids(p, sources))
        primary_id = primary_sources[0] if primary_sources else None
        if only_matches and assessment["programme_fit"] not in {"direct_match", "interdisciplinary_match"}:
            continue
        mode_info = reviewed_programme_study_mode(p, study_mode, sources)
        candidate_links = _reviewed_candidate_scholarship_links(p, sources, scholarship_ids)
        results.append({
            **mode_info,
            "programme_id": p["id"],
            "programme_name": p.get("program_name"),
            "university": p.get("university"),
            "country": p.get("country"),
            "degree_level": p.get("degree_level"),
            "programme_fit": assessment["programme_fit"],
            "field_source_ids": assessment["field_source_ids"],
            "official_programme_source_id": primary_id,
            "official_programme_url": sources[primary_id]["url"] if primary_id else None,
            "reasoning_engine": assessment["reasoning_engine"],
            "admission_eligibility": "not_evaluated",
            "scholarship_eligibility": "not_evaluated",
            "funding_award": "not_evaluated",
            "candidate_scholarship_links": candidate_links,
            # A programme remains a discoverable education pathway independent
            # of any scholarship being available, verified, or awarded. This
            # option is NOT a university fee assessment or an admission verdict.
            "funding_pathways": {
                "self_funded": {
                    "discovery_available": True,
                    "financially_feasible": "not_evaluated",
                    "admission_eligibility": "not_evaluated",
                    "notice": "Self-funded consideration only; tuition, living costs and admission require separate checks.",
                },
                "scholarship_link_count": len(candidate_links),
                "scholarship_award_confirmed": False,
            },
        })
    priority = {"direct_match": 0, "interdisciplinary_match": 1, "unknown": 2, "not_matched": 3}
    results.sort(key=lambda r: (priority[r["programme_fit"]], r["programme_name"] or "", r["programme_id"]))
    return {
        "target_field": target_field,
        "degree_level": degree_level,
        "requested_study_mode": study_mode,
        "total": len(results),
        "programmes": results,
        "reasoning_engine": ("not_evaluated" if target_field is None else
                             "swi_prolog" if shutil.which("swipl") else "unavailable"),
        "notice": "SWI-Prolog field-fit shortlist only. Study-mode discovery reports reviewed course-page options, not admission or scholarship eligibility. Unverified modes never remove programmes; UNKNOWN field fits are retained unless only_matches=true.",
    }
