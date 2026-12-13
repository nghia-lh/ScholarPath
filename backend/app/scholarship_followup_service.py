"""Source-gated progressive profile questions for all ScholarPath scholarships.

Questions are UI metadata, NOT eligibility decisions. A scholarship's complete,
reviewed tree must pass the existing Evidence Gate before any specialized input
is requested. SWI-Prolog evaluates the whole tree first; Python only selects
unresolved fields from its explanation and does not compare thresholds.

No scholarship-specific hardcoding, speculative fields, or new eligibility
rules are introduced by this service.
"""
from __future__ import annotations

from typing import Any

from . import verified_catalog
from .academic_background import CreditLowerBound
from .research_profile import RESEARCH_COUNT_FIELDS
from .profile_evaluator import (
    get_actual_value, MONASH_MERIT_FIELDS, MONASH_MERIT_SOURCE, MONASH_MERIT_STAFF_SOURCE,
    DEAKIN_EXCELLENCE_FIELDS, DEAKIN_EXCELLENCE_SOURCE,
    DEAKIN_20_FIELDS, DEAKIN_20_SOURCE, GKS_U_DECLARED_FIELDS,
    GKS_U_SOURCE, JASSO_BOOLEAN_FIELDS, JASSO_AMOUNT_FIELD,
    JASSO_GRADE_FIELD, JASSO_EJU_FIELD, JASSO_JAPANESE_GRADE_FIELDS,
    JASSO_JAPANESE_SOURCE, JASSO_SOURCE, UNSW_DECLARED_FIELD_SOURCES,
    GRIFFITH_RESEARCH_FIELDS, GRIFFITH_RESEARCH_SOURCE, griffith_field_source,
    MAASTRICHT_2027_FIELDS, MAASTRICHT_2027_SOURCE, MAASTRICHT_2027_PROGRAMME_SOURCE,
)
from .source_evidence import audit_target_evidence
from .verified_evaluation_service import evaluate_documented_target

# Fields excluded from the INITIAL profile, but asked only when their own
# source-reviewed requirements and prerequisite screening justify them.
# Add new field types here when the common profile model supports them.
SPECIALIZED_FIELDS = frozenset({
    "is_monash_merit_international_student",
    "has_monash_merit_unconditional_offer",
    "is_monash_merit_australian_campus",
    "is_monash_merit_current_student",
    "is_monash_merit_australian_year12_student",
    "is_monash_merit_md_commencing",
    "is_monash_merit_pathway_programme",
    "is_monash_merit_transfer_applicant",
    "is_monash_merit_full_time_long_term_staff",
    "is_deakin_excellence_new_international_student",
    "meets_deakin_excellence_programme_entry_requirements",
    "is_deakin_excellence_health_quota_programme",
    "is_deakin_excellence_resident_in_home_country",

    "is_deakin_new_international_student",
    "meets_deakin_programme_entry_requirements",
    "is_deakin_excluded_health_programme",
    "has_accepted_deakin_scholarship_terms",
    "is_deakin_resident_in_india",

    "is_maastricht_2027_non_excluded_nationality",
    "has_maastricht_2027_no_excluded_dual_citizenship",
    "is_maastricht_2027_participating_full_time_master",
    "has_maastricht_2027_no_dutch_degree_enrolment",
    "is_maastricht_2027_35_or_younger_on_sept_1",
    "has_maastricht_2027_met_specific_programme_admission_requirements",
    "has_maastricht_2027_ambassador_commitment", "maastricht_2027_programme",
    "is_guiprs_2027_non_domestic_student",
    "has_guiprs_2027_eligible_hdr_enrolment",
    "has_guiprs_2027_honours_2a_or_equivalent",
    "has_guiprs_2027_within_two_applications_five_years",
    "has_guprs_2027_eligible_hdr_entry_or_enrolment",
    "has_guprs_2027_first_class_honours",
    "has_guprs_2027_significant_research_masters",
    "has_guprs_2027_dean_approved_equivalent_research",
    "has_guprs_2027_no_same_or_higher_degree_conflict",
    "has_guprs_2027_prior_candidature_within_limit",
    "has_guprs_2027_no_prior_candidature_credit_request",
    "has_guprs_2027_no_previous_equivalent_award",
    "has_guprs_2027_prior_award_terminated_within_six_months",
    "has_guprs_2027_prior_award_for_lower_degree",
    "has_guprs_2027_prior_award_transfer_application",

    "has_guprs_2027_no_recent_australia_award",
    "has_guprs_2027_dfat_approval",
    "has_guprs_2027_within_two_applications_five_years",

    "is_gks_u_born_after_2002_03_01",
    "has_gks_u_2027_non_korean_applicant_citizenship",
    "has_gks_u_2027_invited_citizenship_for_selected_route",
    "has_gks_u_2027_officially_confirmed_uic_route",

    "has_gks_u_non_korean_parent_citizenship",
    "has_gks_u_eligible_previous_education_by_2026_12_31",
    "has_no_gks_u_prior_bachelors_degree",
    "has_no_gks_u_korean_secondary_or_associate_education",
    "has_no_gks_u_prior_korean_gov_degree_scholarship",
    "jasso_official_prior_year_grade_coefficient",
    "is_jasso_grade_equivalence_officially_confirmed",
    "is_jasso_language_exempt_preparatory_route",
    "has_jasso_jlpt_n2_or_higher",
    "jasso_eju_japanese_language_score",
    "has_jasso_recognized_japanese_level",
    "has_jasso_english_cefr_b2_or_higher",
    "is_jasso_privately_financed",
    "has_jasso_student_residence_status",
    "is_jasso_eligible_enrollment_route",
    "has_no_jasso_incompatible_scholarship",
    "has_no_jasso_exchange_support",
    "jasso_japan_supporter_income_compliant_or_absent",
    "jasso_non_tuition_monthly_allowance_jpy",
    "is_unsw_international_student",
    "is_unsw_isa_eligible_2026_2027_start",
    "is_unsw_isa_new_eligible_study_route",
    "has_unsw_isa_eligible_country_citizenship",
    "is_unsw_isa_not_current_student",
    "has_unsw_isa_completed_undergrad_to_postgrad",
    "has_unsw_isa_tuition_payable_to_unsw",

    "has_unsw_isa_qualifying_admission_offer",
    "has_unsw_isa_personal_statement_within_500_words",
    "is_unsw_scientia_term1_2027_eligible_route",
    "has_unsw_scientia_offer_by_2026_10_30",
    "is_unsw_scientia_pending_year12_or_uac_applicant",
    "subject_gpa", "course_grade", "completed_subject_credits",
    "class_rank_top_percent", "is_transfer_applicant",
    "is_applying_to_nus_undergraduate_admission",
    "is_nus_melbourne_dvm_concurrent_route",
    "nus_undergraduate_school", "is_nus_scitech_excluded_programme",
    "is_nus_scitech_asian_citizen",
    "is_international_fee_paying", "meets_programme_entry_requirements",
    "is_bristol_in_person_programme",
    "has_bristol_external_full_tuition_funding",
    "is_griffith_excluded_programme", "has_griffith_vc_au_nz_citizenship", "has_programme_offer_by_deadline",
    "griffith_commencement_intake", "is_new_commencing_student",
    "has_applied_to_eligible_programme", "has_deferred_graduate_offer",
    "is_continuing_same_degree",
    "has_completed_degree", "professional_experience_years",
    "academic_tests", "language_certificates",
    "research_papers_declared_count", "research_papers_accepted_count",
    "research_papers_published_count",
})



def _supplied_input_for_rule(profile: dict[str, Any], rule: dict[str, Any]) -> bool:
    """Was a value actually supplied in the namespace of THIS reviewed rule?

    UI metadata only. Do not interpret the value or decide a requirement.
    An invalid, contradictory or non-comparable submitted value is still
    *supplied*, so it needs review rather than a duplicate 'missing' prompt.
    Another award's field must never count as the current award's input.
    """
    field = rule.get("field")
    source = rule.get("source_ids")
    if not isinstance(field, str) or not field:
        return False
    if field in RESEARCH_COUNT_FIELDS:
        # A supplied but malformed/duplicated list needs correction, not a
        # request to enter the same publications again.
        return profile.get("research_papers") is not None
    if field in {"language_certificates", "academic_tests"}:
        records = profile.get(field)
        kind = rule.get("certificate")
        name = "certificate" if field == "language_certificates" else "exam"
        return isinstance(kind, str) and isinstance(records, list) and any(
            isinstance(r, dict) and r.get(name) == kind and any(r.get(k) not in (None, "") for k in ("score", "listening", "reading", "writing", "speaking", "test_date", "test_year"))
            for r in records)
    location = None
    allowed = False
    if field in MONASH_MERIT_FIELDS:
        expected_source = MONASH_MERIT_STAFF_SOURCE if field == "is_monash_merit_full_time_long_term_staff" else MONASH_MERIT_SOURCE
        location, allowed = ("monash_merit",), source == [expected_source]
    elif field in DEAKIN_EXCELLENCE_FIELDS:
        location, allowed = ("deakin_excellence",), source == [DEAKIN_EXCELLENCE_SOURCE]
    elif field in DEAKIN_20_FIELDS:
        location, allowed = ("deakin_20_merit",), source == [DEAKIN_20_SOURCE]
    elif field in MAASTRICHT_2027_FIELDS or field == "maastricht_2027_programme":
        expected = MAASTRICHT_2027_PROGRAMME_SOURCE if field == "maastricht_2027_programme" else MAASTRICHT_2027_SOURCE
        location, allowed = ("maastricht_2027",), source == [expected]
    elif field in GKS_U_DECLARED_FIELDS:
        location, allowed = ("gks_u_2027",), source == [GKS_U_SOURCE]
    elif field in JASSO_BOOLEAN_FIELDS | {JASSO_AMOUNT_FIELD, JASSO_GRADE_FIELD, JASSO_EJU_FIELD}:
        expected = JASSO_JAPANESE_SOURCE if field in JASSO_JAPANESE_GRADE_FIELDS else JASSO_SOURCE
        location, allowed = ("jasso",), source == [expected]
    elif field in UNSW_DECLARED_FIELD_SOURCES:
        location, allowed = ("unsw",), source in (
            [UNSW_DECLARED_FIELD_SOURCES[field][0]],
            [UNSW_DECLARED_FIELD_SOURCES[field][-1]],
        )
    elif field in {"has_bristol_offer_by_2027_04_08", "is_bristol_september_2027_entry",
                   "is_bristol_firm_ucas_choice", "is_bristol_in_person_programme",
                   "has_bristol_external_full_tuition_funding", "is_international_fee_paying",
                   "meets_programme_entry_requirements"} and source == ["src_bristol_think_big_2027_terms"]:
        location, allowed = ("bristol",), True
    elif field == "has_applied_to_oxford_new_degree_by_course_funding_deadline":
        location, allowed = ("oxford",), source == ["src_oxford_clarendon_scholarship"]
    elif field == "has_griffith_vc_au_nz_citizenship":
        location, allowed = ("griffith",), source == ["src_griffith_vice_chancellor_international"]
    elif field == "is_griffith_excluded_programme":
        mapping = {
            "src_griffith_international_academic_merit": "griffith_international_academic_merit",
            "src_griffith_vice_chancellor_international": "griffith_vice_chancellor_international",
        }
        if isinstance(source, list) and len(source) == 1 and source[0] in mapping:
            griffith = profile.get("institutional_claims", {}).get("griffith") if isinstance(profile.get("institutional_claims"), dict) else None
            if (isinstance(griffith, dict)
                    and any(griffith.get(key) not in (None, "") for key in (
                        "griffith_vc_programme_code",
                        "griffith_vc_programme_route",
                        "griffith_vc_delivery_mode",
                    ))):
                # An exact programme fact was supplied for this award. If it
                # conflicts with the manual exclusion claim, ask for review,
                # not the same missing input again. Prolog still decides.
                return True
            if isinstance(griffith, dict) and any(award in griffith for award in mapping.values()):
                value = griffith.get(mapping[source[0]])
                return value is not None and value != ""
            # Mirror the evaluator's legacy fallback only when neither award
            # has a dedicated programme-exclusion declaration. Other scoped
            # Griffith fields (e.g. citizenship) do not suppress this input.
            value = profile.get(field)
            return value is not None and value != ""
        return False
    else:
        for award, fields in GRIFFITH_RESEARCH_FIELDS.items():
            if field in fields:
                location, allowed = (award,), source == [griffith_field_source(award, field)]
                break
    if location is not None:
        if not allowed:
            return False
        scoped = profile.get("institutional_claims")
        if not isinstance(scoped, dict):
            return False
        for segment in location:
            scoped = scoped.get(segment) if isinstance(scoped, dict) else None
        if (field == "is_maastricht_2027_35_or_younger_on_sept_1" and isinstance(scoped, dict)
                and scoped.get("date_of_birth") not in (None, "")):
            return True  # supplied date needs review, not another age declaration
        value = scoped.get(field) if isinstance(scoped, dict) else None
    else:
        value = profile.get(field)
        # Legacy flat boolean controls still request correction for a malformed
        # value, rather than treating a string as an answered yes/no question.
        if isinstance(rule.get("expected"), bool) and not isinstance(value, bool):
            return False
    return value is not None and value != ""


def _has_comparable_input(profile, rule, explanation=None):
    # The validated Prolog explanation contains the exact operand already used.
    # Do not run a derived-qualification resolver again when planning questions.
    if isinstance(explanation, dict) and "actual" in explanation:
        return explanation["actual"] is not None and explanation.get("actual_is_lower_bound") is not True
    value = get_actual_value(profile, rule)
    return value is not None and not isinstance(value, CreditLowerBound)


def _followup_identity(leaf):
    # Same field may refer to different credit systems, degrees or report
    # windows. Keep these separate while deduplicating identical questions.
    return (leaf.get("field"), leaf.get("subject_code"), leaf.get("course_id"),
            leaf.get("certificate"), str(leaf.get("scale")), leaf.get("credit_system"),
            leaf.get("degree_level"), leaf.get("test_date_not_before"), leaf.get("test_date_not_after"),
            leaf.get("calculation_method"))


def _explanation_matches(rule: dict, explanation: dict) -> bool:
    """Fail closed if a returned explanation cannot be paired with its rule.

    The planner must not manufacture follow-up questions from a mismatched
    explanation tree. This validates only structure and identity; it does NOT
    calculate eligibility or reinterpret any Prolog status.
    """
    if not isinstance(rule, dict) or not isinstance(explanation, dict):
        return False
    if explanation.get("status") not in {"satisfied", "violated", "unknown"}:
        return False
    operator = rule.get("operator")
    if operator == "conditional":
        children = explanation.get("children")
        return (explanation.get("operator") == "conditional"
                and explanation.get("applicability") in {
                    "applies", "not_applicable", "unknown"}
                and isinstance(children, list) and len(children) == 2
                and _explanation_matches(rule.get("condition"), children[0])
                and _explanation_matches(rule.get("rule"), children[1]))
    if operator == "not":
        children = explanation.get("children")
        return (explanation.get("operator") == "not"
                and isinstance(children, list) and len(children) == 1
                and _explanation_matches(rule.get("rule"), children[0]))
    if operator in {"all", "any", "at_least"}:
        children = explanation.get("children")
        rules = rule.get("rules")
        return (explanation.get("operator") == operator
                and isinstance(rules, list) and isinstance(children, list)
                and len(rules) == len(children)
                and all(_explanation_matches(r, e)
                        for r, e in zip(rules, children)))
    return (isinstance(rule.get("field"), str)
            and explanation.get("field") == rule.get("field")
            and explanation.get("operator", operator) == operator)


def _leaves(rule: dict, explanation: dict):
    """Traverse matching verified rule and Prolog explanation structures."""
    operator = rule.get("operator")
    if operator == "conditional":
        children = explanation.get("children", [])
        if not isinstance(children, list) or len(children) != 2:
            return
        if explanation.get("applicability") == "applies":
            # Only collect facts in the obligation if Prolog has proved that
            # the applicability condition holds.
            yield from _leaves(rule["rule"], children[1])
        elif explanation.get("applicability") == "unknown":
            # Ask for the missing applicability fact first; NEVER prompt for
            # the conditional obligation before its scope is established.
            # The outer planner treats a missing scope as a basic prerequisite.
            yield from _scope_unknowns(rule["condition"], children[0])
        return
    if operator == "not":
        # Negation does not make missing facts irrelevant. Prolog has already
        # established that this NOT is unknown; inspect its single child to
        # collect missing input, without trying to negate status in Python.
        children = explanation.get("children", [])
        if (explanation.get("status") == "unknown"
                and isinstance(children, list) and len(children) == 1
                and isinstance(rule.get("rule"), dict)):
            yield from _leaves(rule["rule"], children[0])
        return
    if operator in ("all", "any", "at_least"):
        # A satisfied group needs no extra input, even when its spare OR
        # branches are unknown. A violated group cannot be repaired merely
        # by collecting more applicant facts.
        if explanation.get("status") != "unknown":
            return
        children = explanation.get("children", [])
        rules = rule.get("rules", [])
        if len(children) != len(rules):
            return
        for child_rule, child_result in zip(rules, children):
            yield from _leaves(child_rule, child_result)
        return
    yield rule, explanation


def _scope_unknowns(rule: dict, explanation: dict):
    """Expose unresolved applicability facts as prerequisites, not questions.

    These are NEVER eligible for specialized prompts until the applicability
    itself is established by SWI-Prolog. The marker keeps the main planner's
    existing basic-profile gate responsible for the UI stage.
    """
    for leaf, result in _leaves(rule, explanation):
        if result.get("status") == "unknown":
            yield {**leaf, "_unresolved_scope": True}, result



def bounded_prolog_unresolved_inputs(
    rules: list[dict[str, Any]], explanations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Expose only unresolved *SWI-Prolog* leaf facts for bounded policies.

    This is follow-up metadata, never an eligibility computation. The caller
    must have evaluated the source-reviewed rule tree with SWI-Prolog first.
    On any structurally mismatched explanation, fail closed: do not build
    questions from an untrusted or partially returned Prolog result.
    """
    if (not isinstance(rules, list) or not isinstance(explanations, list)
            or len(rules) != len(explanations)
            or not all(_explanation_matches(r, e) for r, e in zip(rules, explanations))):
        raise ValueError('Cannot derive bounded follow-ups from mismatched Prolog explanation')
    unresolved: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule, explanation in zip(rules, explanations):
        for leaf, verdict in _leaves(rule, explanation):
            if verdict.get('status') != 'unknown':
                continue
            field = leaf.get('field')
            if not isinstance(field, str) or not field:
                raise ValueError('Malformed unresolved Prolog criterion')
            if field in seen:
                continue
            seen.add(field)
            unresolved.append({
                'field': field,
                'source_ids': list(leaf.get('source_ids') or []),
                'evidence_locator': leaf.get('evidence_locator'),
                'reason': 'prolog_condition_unknown',
            })
    return unresolved


def plan_target_followups(target: dict[str, Any], profile: dict[str, Any],
                          sources: list[dict], *, target_type: str = "scholarship") -> dict:
    """Show only relevant missing information after a Prolog screening.

    `no_questions` is *not* an assertion of eligibility or non-applicability.
    Unreleased catalogs return `evidence_incomplete` with no prompts.
    """
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")
    audit = audit_target_evidence(target, sources)
    base = {"target_id": target.get("id"), "target_type": target_type,
            "questions": [], "documented_requirements_satisfied": False}
    if audit.get("evidence_status") != "ready":
        return {**base, "stage": "evidence_incomplete",
                "reason": "Complete verified requirements have not passed Evidence Gate."}

    decision = evaluate_documented_target(target, profile, target_type, sources=sources)
    if decision.get("evaluation_performed") is not True or decision.get("reasoning_engine") != "swi_prolog":
        return {**base, "stage": "evidence_incomplete"}
    if decision["status"] == "violated":
        return {**base, "stage": "basic_or_other_hard_requirement_failed"}
    if decision["status"] == "satisfied":
        return {**base, "stage": "no_missing_verified_requirements",
                "documented_requirements_satisfied": True}
    if decision["status"] != "unknown":
        raise ValueError("Unexpected Prolog result status")

    rules = target.get("eligibility_rules")
    explanations = decision.get("conditions")
    if not isinstance(rules, list) or not isinstance(explanations, list) or len(rules) != len(explanations):
        return {**base, "stage": "explanation_unavailable",
                "reason": "Prolog explanation could not be matched to verified requirements."}
    if not all(_explanation_matches(rule, explanation)
               for rule, explanation in zip(rules, explanations)):
        return {**base, "stage": "explanation_unavailable",
                "reason": "Prolog explanation structure or field identity did not match the verified tree."}

    unresolved_basic = False
    unresolved_known_fields = []
    known_keys = set()
    missing_basic_fields = []
    basic_keys = set()
    questions = []
    keys = set()
    known_specialized = []
    known_specialized_keys = set()
    for rule, explanation in zip(rules, explanations):
        for leaf, result in _leaves(rule, explanation):
            if result.get("status") != "unknown":
                continue
            field = leaf.get("field")
            if leaf.get("_unresolved_scope") or field not in SPECIALIZED_FIELDS:
                unresolved_basic = True
                # Prolog's unknown verdict is authoritative. This is only UI
                # metadata, and only absent input may be requested. A supplied
                # but inconclusive value must not be reported as missing.
                if isinstance(field, str) and field:
                    basic_key = _followup_identity(leaf)
                    if (not _has_comparable_input(profile, leaf, result)
                            and not _supplied_input_for_rule(profile, leaf)):
                        if basic_key not in basic_keys:
                            basic_keys.add(basic_key)
                            missing_basic_fields.append({
                                "field": field,
                                "source_ids": list(leaf.get("source_ids", [])),
                                "is_applicability_prerequisite": bool(
                                    leaf.get("_unresolved_scope")),
                            })
                    elif basic_key not in known_keys:
                        # A supplied value can still be inconclusive for an
                        # exact scope, scale, certificate date or source rule.
                        # Do not label such a value as missing, and never
                        # guess whether it passes the requirement.
                        known_keys.add(basic_key)
                        unresolved_known_fields.append({
                            "field": field,
                            "source_ids": list(leaf.get("source_ids", [])),
                            "is_applicability_prerequisite": bool(
                                leaf.get("_unresolved_scope")),
                        })
                continue
            key = _followup_identity(leaf)
            # An already-supplied value can still be incomparable (for
            # example a different GPA scale). Never call it missing or
            # silently discard the Prolog unknown result.
            if (_has_comparable_input(profile, leaf, result)
                    or _supplied_input_for_rule(profile, leaf)):
                if key not in known_specialized_keys:
                    known_specialized_keys.add(key)
                    known_specialized.append({
                        "field": field,
                        "subject_code": leaf.get("subject_code"),
                        "course_id": leaf.get("course_id"),
                        "certificate": leaf.get("certificate"),
                        "scale": leaf.get("scale"),
                        "source_ids": list(leaf.get("source_ids", [])),
                    })
                continue
            if key in keys:
                continue
            keys.add(key)
            questions.append({"field": field, "subject_code": leaf.get("subject_code"),
                              "course_id": leaf.get("course_id"),
                              "certificate": leaf.get("certificate"),
                              "scale": leaf.get("scale"),
                              "credit_system": leaf.get("credit_system"),
                              "calculation_method": leaf.get("calculation_method"),
                              "source_ids": list(leaf.get("source_ids", [])),
                              "input_group": ("coursework" if field in {
                                  "subject_gpa", "course_grade", "completed_subject_credits"}
                                  else "date_of_birth" if field == "is_maastricht_2027_35_or_younger_on_sept_1" else field)})
    if unresolved_basic:
        return {**base, "stage": "basic_profile_incomplete",
                "missing_basic_fields": missing_basic_fields,
                "known_but_unresolved_basic_fields": unresolved_known_fields,
                "reason": (
                    "Provide the missing basic fields before scholarship-specific questions."
                    if missing_basic_fields else
                    "Basic profile values were supplied, but Prolog could not resolve the requirements. "
                    "Review the values, scope and verified rule evidence rather than re-entering them."
                )}
    return {
        **base,
        "stage": (
            "specialized_inputs_required" if questions
            else "specialized_values_unresolved" if known_specialized
            else "unknown_other_requirements"
        ),
        "questions": questions,
        "known_but_unresolved_specialized_fields": known_specialized,
    }


def plan_all_scholarship_followups(profile: dict[str, Any]) -> dict:
    """Visit EVERY verified scholarship, including expired/historical entries."""
    if not isinstance(profile, dict):
        raise ValueError("profile must be an object")
    awards = verified_catalog.get_verified_scholarships()
    ids = [award.get("id") for award in awards]
    if any(not isinstance(sid, str) or not sid for sid in ids) or len(ids) != len(set(ids)):
        raise ValueError("Invalid/duplicate scholarship IDs")
    sources = verified_catalog.get_verified_sources()
    results = [plan_target_followups(award, profile, sources) for award in awards]
    return {"catalog_count": len(results), "scholarships": results,
            "note": "No questions for evidence-incomplete targets is not evidence of eligibility or exemption."}
