"""NUS ASEAN: source-gated programme facts for existing SWI-Prolog rules.

Never infer scholarship eligibility from the selected programme. We only
resolve the verified *study-at-NUS* fact for an explicitly selected, existing
NUS Computing PhD programme; SWI-Prolog evaluates its mandatory rule.
"""
from __future__ import annotations

from typing import Any

# Exact two 2026/27 programmes already reviewed in the catalog (Batch 223).
# Do not generalise to other NUS schools, master's routes or intake cycles.
VERIFIED_NUS_PHD_PROGRAMMES = {
    "nus_computing_phd_computer_science_2026_27": (
        "src_nus_computing_phd_cs_2026",
        "https://www.comp.nus.edu.sg/programmes/pg/phdcs/",
    ),
    "nus_computing_phd_information_systems_2026_27": (
        "src_nus_computing_phd_is_2026",
        "https://www.comp.nus.edu.sg/programmes/pg/phdis/",
    ),
}


def resolve_nus_asean_programme_fact(
    profile: dict[str, Any],
    programmes: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Add trusted programme identity facts, not a Python eligibility verdict.

    An explicitly conflicting manual claim cannot be silently overwritten.
    Unverified/unknown selections add NO candidate fact: Prolog remains UNKNOWN
    for a missing programme claim (or evaluates the pre-existing explicit fact).
    """
    selected = profile.get("selected_verified_programme_id")
    if selected is None:
        return profile, None
    # An explicit selection takes precedence over a free-form self-report.
    # Unverified selections must not borrow a manual YES for the NUS route.
    guarded = {**profile, "is_nus_asean_research_degree_at_nus": None}
    if not isinstance(selected, str) or not selected.strip():
        return guarded, {"status": "unverified_selection", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    if selected not in VERIFIED_NUS_PHD_PROGRAMMES:
        return guarded, {"status": "unverified_selection", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    matches = [p for p in programmes if isinstance(p, dict) and p.get("id") == selected]
    if len(matches) != 1:
        return guarded, {"status": "unverified_catalogue_programme", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    programme = matches[0]
    verification = programme.get("verification")
    if not isinstance(verification, dict):
        return guarded, {"status": "programme_source_unverified", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    source_id = verification.get("source_id")
    expected_source_id, expected_url = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    matching_sources = [s for s in sources if isinstance(s, dict) and s.get("id") == source_id]
    # Preserve source provenance: only an official programme page in the
    # previously reviewed 2026/27 catalogue can assert this factual property.
    trusted = (
        programme.get("university") == "National University of Singapore"
        and programme.get("country") == "Singapore"
        and programme.get("degree_level") == "phd"
        and programme.get("study_mode") == "full_time"
        and verification.get("status") == "official_source_reviewed_partial"
        and verification.get("eligibility_automation_ready") is False
        and source_id == expected_source_id
        and len(matching_sources) == 1
        and matching_sources[0].get("url") == expected_url
        and matching_sources[0].get("country") == "Singapore"
        and matching_sources[0].get("source_type") == "official_university_website"
        and matching_sources[0].get("status") == "official_source_reviewed"
    )
    if not trusted:
        return guarded, {"status": "programme_source_unverified", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    # A selected Computing PhD programme cannot supply a PhD route fact if
    # the applicant explicitly targets a different degree level. Keep any
    # such conflict out of Prolog facts; it is NOT a scholarship verdict.
    if (profile.get("degree_level") not in (None, "phd")
            or profile.get("target_degree_level") not in (None, "phd")):
        return guarded, {"status": "profile_programme_degree_conflict", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    # Source-verified catalogue mode cannot override a contrary applicant
    # selection. This produces no Prolog fact and is not an eligibility verdict.
    full_time_claim = profile.get("is_full_time_study")
    if full_time_claim is not None and type(full_time_claim) is not bool:
        return guarded, {"status": "invalid_full_time_study_fact", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    if (profile.get("research_study_mode") not in (None, "full_time")
            or full_time_claim is False):
        return guarded, {"status": "conflicting_full_time_programme_claim", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    # The programme-specific fact is not itself admission evidence; the NUS
    # route condition is independently evaluated by SWI-Prolog.
    explicit = profile.get("is_nus_asean_research_degree_at_nus")
    if explicit is not None and explicit is not True:
        return guarded, {"status": "conflicting_profile_claim", "programme_id": selected,
                         "study_at_nus_fact_supplied": False}
    return {**profile, "is_nus_asean_research_degree_at_nus": True}, {
        "status": "verified_programme_fact_for_prolog",
        "programme_id": selected,
        "source_id": source_id,
        "study_at_nus_fact_supplied": True,
        "admission_eligibility": "not_evaluated",
        "overall_scholarship_eligibility": "unknown",
        "award_selection": "not_evaluated",
    }
