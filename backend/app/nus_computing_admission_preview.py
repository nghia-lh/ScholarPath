"""NUS Computing PhD: source-scoped, preliminary ADMISSION rule tree.

This is deliberately independent from research scholarship eligibility/award.
A student picks the programme only after seeing scholarship opportunities.
All non-trivial applicant-condition evaluation happens in SWI-Prolog.
"""
from __future__ import annotations
from typing import Any
from .verified_tree_bridge import evaluate_verified_tree
from .nus_asean_programme_context import (
    VERIFIED_NUS_PHD_PROGRAMMES, resolve_nus_asean_programme_fact,
)
from .profile_evaluator import numeric_score

ADMISSION_SOURCE_ID = "src_nus_computing_phd_admission_2026"
ADMISSION_SOURCE_URL = "https://www.comp.nus.edu.sg/programmes/pg/phdis/admissions/"


def preview_nus_computing_admission(
    profile: dict[str, Any], programmes: list[dict[str, Any]],
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare reviewed initial facts only; never claim admission/award.

    Language condition: international graduate of a non-English-medium
    university needs IELTS >=6.0 OR TOEFL iBT >=90. All predicate operators,
    AND/OR and unknown propagation are evaluated by Prolog, not Python.
    """
    base = {
        "scope": "NUS_Computing_PhD_reviewed_initial_admission_conditions_ONLY",
        "status": "unknown", "reasoning_engine": None,
        "overall_admission_eligibility": "unknown",
        "overall_scholarship_eligibility": "unknown",
        "award_selection": "not_evaluated",
        "admission_automation_activated": False,
    }
    selected = profile.get("selected_verified_programme_id")
    if not isinstance(selected, str) or selected not in VERIFIED_NUS_PHD_PROGRAMMES:
        return {**base, "reason": "no_verified_NUS_Computing_PhD_selected"}
    # Reuse the existing route provenance, not another eligibility engine.
    if profile.get("nus_entry_cycle") not in (None, "2026/27"):
        return {**base, "reason": "outside_reviewed_admission_cycle"}
    # An ASEAN scholarship declaration is not an admission input.
    route_profile = {k: v for k, v in profile.items() if k != "is_nus_asean_research_degree_at_nus"}
    _, context = resolve_nus_asean_programme_fact(route_profile, programmes, sources)
    if not context or context.get("status") != "verified_programme_fact_for_prolog":
        return {**base, "reason": "programme_or_admission_evidence_not_trusted"}
    expected_source_id, expected_url = VERIFIED_NUS_PHD_PROGRAMMES[selected]
    matches = [p for p in programmes if isinstance(p, dict) and p.get("id") == selected]
    matching_programme_sources = [s for s in sources if isinstance(s, dict)
                                  and s.get("id") == expected_source_id]
    matching_admission_sources = [s for s in sources if isinstance(s, dict)
                                  and s.get("id") == ADMISSION_SOURCE_ID]
    if len(matches) != 1 or len(matching_programme_sources) != 1 or len(matching_admission_sources) != 1:
        return {**base, "reason": "programme_or_admission_evidence_missing"}
    row = matches[0]
    verification = row.get("verification")
    if not isinstance(verification, dict):
        return {**base, "reason": "programme_or_admission_evidence_not_trusted"}
    if not (row.get("university") == "National University of Singapore"
            and row.get("country") == "Singapore"
            and row.get("degree_level") == "phd"
            and row.get("study_mode") == "full_time"
            and verification.get("status") == "official_source_reviewed_partial"
            and verification.get("eligibility_automation_ready") is False
            and verification.get("source_id") == expected_source_id
            and matching_programme_sources[0].get("url") == expected_url
            and matching_admission_sources[0].get("url") == ADMISSION_SOURCE_URL
            and matching_admission_sources[0].get("country") == "Singapore"
            and matching_admission_sources[0].get("source_type") == "official_university_website"
            and matching_admission_sources[0].get("status") == "official_source_reviewed"):
        return {**base, "reason": "programme_or_admission_evidence_not_trusted"}

    def leaf(identifier: str, field: str, operator: str, expected: Any):
        return {"id": identifier, "kind": "mandatory", "field": field,
                "operator": operator, "expected": expected,
                "source_ids": [ADMISSION_SOURCE_ID], "verified": True}

    rules = [
        # A relevant first degree is the normal entry route, NOT proof of
        # university evaluation of the qualification as academically good.
        leaf("relevant_prior_degree", "has_relevant_bachelor_or_master_degree", "equals", True),
        {
            "operator": "conditional", "condition": {
                "operator": "all", "rules": [
                    leaf("international_applicant", "is_international_student", "equals", True),
                    leaf("non_english_medium_degree", "prior_degree_english_medium", "equals", False),
                ]},
            "rule": {"operator": "any", "rules": [
                leaf("ielts_academic_6", "ielts_overall", "minimum", 6.0),
                leaf("toefl_ibt_90", "toefl_ibt", "minimum", 90),
            ]},
        },
    ]
    # No score conversions or Python comparisons against admission cutoffs.
    # Preserve only supported, scalar profile facts and let Prolog decide.
    def resolve(facts: dict, rule: dict):
        field = rule["field"]
        # The main profile supplies structured certificates. Do not ask for
        # duplicate scores or infer eligibility in Python.
        if field in {"ielts_overall", "toefl_ibt"}:
            test = "IELTS Academic" if field == "ielts_overall" else "TOEFL iBT"
            def comparable(value):
                score = numeric_score(value)
                if score is None:
                    return None
                if field == "ielts_overall":
                    return score if 0 <= score <= 9 and (score * 2).is_integer() else None
                # Only an unambiguous legacy/comparable 0–120 total is usable.
                # Do not convert a new 1–6 band into a university requirement.
                return score if 0 <= score <= 120 and score.is_integer() and not 1 <= score <= 6 else None

            if "language_certificates" in facts:
                records = facts["language_certificates"]
                if not isinstance(records, list):
                    return None
                scores = [comparable(record.get("score")) for record in records
                          if isinstance(record, dict) and record.get("certificate") == test]
                return max((score for score in scores if score is not None), default=None)
            return comparable(facts.get(field))
        value = facts.get(field)
        return value if type(value) is bool else None

    verdict = evaluate_verified_tree(rules, profile, resolve, {ADMISSION_SOURCE_ID})
    if verdict.get("reasoning_engine") != "swi_prolog":
        raise RuntimeError("NUS admission preview requires SWI-Prolog")
    return {
        **base,
        "status": verdict["status"],
        "reasoning_engine": verdict["reasoning_engine"],
        "conditions": verdict["conditions"],
        "selected_programme_id": selected,
        "source_ids": [ADMISSION_SOURCE_ID, expected_source_id],
        "official_source_url": ADMISSION_SOURCE_URL,
        "reviewed_facts_only": True,
        "unreviewed": [
            "academic_quality_and_equivalence_review",
            "programme_research_suitability_and_interview",
            "faculty_intake_and_application_review",
            "English_test_exemptions_or_special_cases_not_exhaustively_reviewed",
            "test_validity_at_application_date_and_new_TOEFL_scale",
        ],
        "gre_requirement": "optional_for_NUS_Computing_PhD_admission",
        "notice": (
            "SWI-Prolog evaluated a reviewed subset of initial NUS Computing PhD "
            "admission requirements. This is NOT a final admission decision, "
            "nor does it make NUS ASEAN Research Scholarship eligible."
        ),
    }
