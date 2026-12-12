"""Source-scoped NUS Research Scholarship Computing PhD route preview.

This checks a *route* relevant to two existing 2026/27 programme records,
NOT NUS Research Scholarship university-wide eligibility or award selection.
SWI-Prolog alone evaluates the programme-route criterion.
"""
from __future__ import annotations
from typing import Any
from .nus_asean_programme_context import VERIFIED_NUS_PHD_PROGRAMMES
from .verified_tree_bridge import evaluate_verified_tree

SCHOLARSHIP_ID = "nus_research_scholarship"
SCHOLARSHIP_SOURCE_ID = "src_nus_research"
SCHOLARSHIP_SOURCE_URL = "https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship"
COMPUTING_SOURCE_ID = "src_nus_computing_phd_research_scholarship_2026"
COMPUTING_SOURCE_URL = "https://www.comp.nus.edu.sg/programmes/pg/phdcs/scholarships/"


def preview_nus_research_computing_route(
    scholarship: dict[str, Any], profile: dict[str, Any],
    programmes: list[dict[str, Any]], sources: list[dict[str, Any]],
) -> dict[str, Any]:
    base = {
        "scope": "NUS_Computing_full_time_PhD_research_scholarship_route_ONLY",
        "status": "unknown", "reasoning_engine": None,
        "overall_scholarship_eligibility": "unknown",
        "overall_admission_eligibility": "unknown",
        "award_selection": "not_evaluated", "award_confirmed": False,
        "eligibility_automation_activated": False,
        "scholarship_id": SCHOLARSHIP_ID,
    }
    if scholarship.get("id") != SCHOLARSHIP_ID:
        return {**base, "reason": "wrong_scholarship"}
    selected = profile.get("selected_verified_programme_id")
    if selected is None:
        return {**base, "reason": "select_programme_after_preliminary_screening"}
    if not isinstance(selected, str) or selected not in VERIFIED_NUS_PHD_PROGRAMMES:
        return {**base, "reason": "unreviewed_programme"}
    source_id, source_url = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    by_id = lambda rows, identifier: [r for r in rows
        if isinstance(r, dict) and r.get("id") == identifier]
    prog = by_id(programmes, selected)
    schsrc = by_id(sources, SCHOLARSHIP_SOURCE_ID)
    comp = by_id(sources, COMPUTING_SOURCE_ID)
    psrc = by_id(sources, source_id)
    if (len(prog) != 1 or len(schsrc) != 1 or len(comp) != 1
            or len(psrc) != 1):
        return {**base, "reason": "missing_or_duplicate_official_evidence"}
    row = prog[0]
    verification = row.get("verification")
    if not isinstance(verification, dict):
        return {**base, "reason": "source_or_programme_scope_untrusted"}
    scholarship_source_ids = scholarship.get("source_ids")
    if (not isinstance(scholarship_source_ids, list)
            or any(not isinstance(item, str) for item in scholarship_source_ids)):
        return {**base, "reason": "source_or_programme_scope_untrusted"}
    trusted_sources = (schsrc[0], comp[0], psrc[0])
    trusted = (
        all(s.get("country") == "Singapore"
                and s.get("source_type") == "official_university_website"
                and s.get("status") == "official_source_reviewed"
                for s in trusted_sources)
        and schsrc[0].get("url") == SCHOLARSHIP_SOURCE_URL
        and comp[0].get("url") == COMPUTING_SOURCE_URL
        and psrc[0].get("url") == source_url
        and SCHOLARSHIP_SOURCE_ID in scholarship_source_ids
        and row.get("university") == "National University of Singapore"
        and row.get("country") == "Singapore"
        and row.get("degree_level") == "phd"
        and row.get("study_mode") == "full_time"
        and verification.get("status") == "official_source_reviewed_partial"
        and verification.get("eligibility_automation_ready") is False
        and verification.get("source_id") == source_id
    )
    if not trusted:
        return {**base, "reason": "source_or_programme_scope_untrusted"}
    # A conflicting applicant claim must not be overwritten by the catalog.
    if ("degree_level" in profile and profile["degree_level"] not in (None, "phd")):
        return {**base, "reason": "profile_programme_degree_conflict"}
    if ("target_degree_level" in profile
            and profile["target_degree_level"] not in (None, "phd")):
        return {**base, "reason": "profile_programme_degree_conflict"}
    # A verified full-time programme entry must not override a conflicting
    # applicant-selected mode. This guards *route evidence*, not eligibility.
    full_time_claim = profile.get("is_full_time_study")
    if full_time_claim is not None and type(full_time_claim) is not bool:
        return {**base, "reason": "invalid_full_time_study_fact"}
    if (profile.get("research_study_mode") not in (None, "full_time")
            or full_time_claim is False):
        return {**base, "reason": "conflicting_full_time_programme_claim"}
    explicit_route = profile.get("is_nus_computing_full_time_phd")
    if explicit_route is not None and explicit_route is not True:
        return {**base, "reason": "conflicting_programme_claim"}
    rule = [{
        "id": "nus_research_computing_verified_full_time_phd_route",
        "kind": "mandatory", "field": "is_nus_computing_full_time_phd",
        "operator": "equals", "expected": True,
        "source_ids": [COMPUTING_SOURCE_ID], "verified": True,
    }]
    result = evaluate_verified_tree(
        rule, {"is_nus_computing_full_time_phd": True},
        lambda facts, item: facts.get(item["field"]),
        {COMPUTING_SOURCE_ID},
    )
    if result.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("SWI-Prolog required for NUS Computing route inference")
    return {
        **base, "status": result["status"], "reasoning_engine": "swi_prolog",
        "reason": "verified_NUS_Computing_PhD_route_evaluated_by_Prolog",
        "selected_programme_id": selected,
        "source_ids": [SCHOLARSHIP_SOURCE_ID, COMPUTING_SOURCE_ID, source_id],
        "conditions": result.get("conditions", []),
        "notice": "Route applicability only. Admissions, full university scholarship "
                  "criteria, selection, and award remain separate and unreleased.",
    }
