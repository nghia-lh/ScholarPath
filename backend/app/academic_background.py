
"""Normalize self-reported academic history for verified scholarship rules.

This module performs data extraction and comparability checks only.
It does not decide admission or scholarship eligibility, authenticate
transcripts, or infer degree/credit equivalence.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from .fact_identity import same_json_fact
from typing import Any


ACADEMIC_FIELDS = frozenset({
    "has_completed_degree",
    "completed_subject_credits",
    "subject_gpa",
    "course_grade",
})


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def resolve_completed_degree(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> bool | None:
    """Return True for an explicitly completed matching degree; else unknown.

    academic_history is a list of {degree_level, status, field?, ...}.
    The rule must specify the EXACT degree_level. In-progress records
    are not proof of completion. Missing matches are not proof of absence.
    """

    required = rule.get("degree_level")
    history = profile.get("academic_history")

    if not _nonempty(required) or not isinstance(history, list):
        return None

    for item in history:
        if not isinstance(item, dict):
            return None

        if (
            not _nonempty(item.get("degree_level"))
            or not _nonempty(item.get("status"))
        ):
            return None

    return True if any(
        item["degree_level"] == required
        and item["status"] == "completed"
        for item in history
    ) else None


@dataclass(frozen=True)
class CreditLowerBound:
    """Observed subtotal from a non-exhaustive list, not an exact total."""
    value: float


def resolve_subject_credits(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> float | CreditLowerBound | None:
    """Sum completed credits for an exact subject code and credit system.

    Expected coursework items: {course_id, subject_code, credits,
    credit_system, status}. Distinct course_id avoids double counting.
    coursework_complete=True attests the list is exhaustive; only then
    may an absence of matching courses be treated as zero.
    No ECTS/US/other conversion is attempted.
    """

    subject = rule.get("subject_code")
    system = rule.get("credit_system")
    records = profile.get("coursework")

    if (
        not _nonempty(subject)
        or not _nonempty(system)
        or not isinstance(records, list)
    ):
        return None

    seen: set[str] = set()
    total = 0.0
    matched = False

    for record in records:
        if not isinstance(record, dict):
            return None

        course_id = record.get("course_id")

        if not _nonempty(course_id) or course_id in seen:
            return None

        seen.add(course_id)

        if (
            not _nonempty(record.get("subject_code"))
            or not _nonempty(record.get("status"))
        ):
            return None

        if record["subject_code"] != subject:
            continue

        if record.get("credit_system") != system:
            return None

        if record["status"] != "completed":
            return None

        credits = record.get("credits")

        if (
            isinstance(credits, bool)
            or not isinstance(credits, (int, float))
            or not math.isfinite(credits)
            or credits < 0
        ):
            return None

        total += float(credits)
        if not math.isfinite(total):
            return None
        matched = True

    # With an exhaustive transcript the sum is an exact known value,
    # including zero if no matching completed courses were found.
    if profile.get("coursework_complete") is True:
        return total

    # Without exhaustive records, this sum is only a lower bound.
    if not matched:
        return None

    # Preserve the observed subtotal independently of the policy threshold.
    # SWI-Prolog alone decides what a lower bound can establish.
    return CreditLowerBound(total)


def _valid_scale(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        scale = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return scale if math.isfinite(scale) and scale > 0 else None


def resolve_course_grade(profile: dict[str, Any], rule: dict[str, Any]) -> float | None:
    """Return a grade for one exact reviewed course identifier, no conversion.

    This does not match courses by fuzzy names or infer equivalence. The rule
    must specify the course_id and grading scale from its verified source.
    An incomplete transcript may prove a recorded mark, but cannot prove that
    a missing course was not taken.
    """
    course_id = rule.get("course_id")
    scale = _valid_scale(rule.get("scale"))
    records = profile.get("coursework")
    if not _nonempty(course_id) or scale is None or not isinstance(records, list):
        return None
    seen = set()
    match = None
    for record in records:
        if not isinstance(record, dict) or not _nonempty(record.get("course_id")):
            return None
        cid = record["course_id"]
        if cid in seen:
            return None
        seen.add(cid)
        if cid != course_id:
            continue
        grade = record.get("grade")
        if (record.get("status") != "completed"
                or _valid_scale(record.get("grade_scale")) != scale
                or isinstance(grade, bool) or not isinstance(grade, (int, float))
                or not math.isfinite(grade) or not 0 <= grade <= scale):
            return None
        match = float(grade)
    return match


def resolve_subject_gpa(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> float | None:
    """Credit-weighted GPA for ONE explicitly named subject, without conversion.

    This is arithmetic on self-reported transcript entries, not eligibility
    reasoning. The complete-coursework attestation is required because a
    missing course could change the average in either direction. SWI-Prolog
    alone compares the resulting number with the verified requirement.

    Each selected course must be completed and contain course_id,
    subject_code, credit_system, credits, grade, grade_scale. Neither a
    programme-wide GPA nor a cross-scale conversion is inferred.
    """
    subject = rule.get("subject_code")
    credit_system = rule.get("credit_system")
    scale = rule.get("scale")
    records = profile.get("coursework")
    if (
        not _nonempty(subject)
        or not _nonempty(credit_system)
        or _valid_scale(scale) is None
        or rule.get("calculation_method") != "credit_weighted_mean"
        or profile.get("coursework_complete") is not True
        or not isinstance(records, list)
    ):
        return None

    max_grade = _valid_scale(scale)
    if max_grade is None:
        return None

    seen: set[str] = set()
    weighted_grade = 0.0
    total_credits = 0.0
    for record in records:
        if not isinstance(record, dict):
            return None
        course_id = record.get("course_id")
        if not _nonempty(course_id) or course_id in seen:
            return None
        seen.add(course_id)
        if not _nonempty(record.get("subject_code")):
            return None
        if record["subject_code"] != subject:
            continue
        if (
            record.get("status") != "completed"
            or record.get("credit_system") != credit_system
            or _valid_scale(record.get("grade_scale")) != max_grade
        ):
            return None
        credits = record.get("credits")
        grade = record.get("grade")
        if (
            isinstance(credits, bool) or isinstance(grade, bool)
            or not isinstance(credits, (int, float))
            or not isinstance(grade, (int, float))
            or not math.isfinite(credits) or not math.isfinite(grade)
            or credits <= 0 or not 0 <= grade <= max_grade
        ):
            return None
        total_credits += float(credits)
        weighted_grade += float(credits) * float(grade)

    if total_credits == 0:
        return None
    return weighted_grade / total_credits


def resolve_academic_value(
    profile: dict[str, Any],
    rule: dict[str, Any],
) -> bool | float | CreditLowerBound | None:
    """Dispatch structured academic values without evaluating the rule."""

    field = rule.get("field")

    if field == "has_completed_degree":
        return resolve_completed_degree(profile, rule)

    if field == "completed_subject_credits":
        return resolve_subject_credits(profile, rule)

    if field == "subject_gpa":
        return resolve_subject_gpa(profile, rule)

    if field == "course_grade":
        return resolve_course_grade(profile, rule)

    raise ValueError(
        f"Unsupported academic profile field: {field}"
    )


def reuse_degree_context(profile: dict, code: str, context: dict) -> tuple[dict, list[str]]:
    """Reuse one unambiguous completed degree. Disagreement stays unknown.

    Never equate citizenship with awarding country, guess degree equivalence,
    or combine language/duration facts from two different qualifications.
    """
    out = dict(context)
    conflicts = []
    history = profile.get('academic_history')
    history = [r for r in history if isinstance(r, dict) and r.get('status') == 'completed'] if isinstance(history, list) else []
    bachelors = [r for r in history if r.get('degree_level') == 'bachelor']
    def bind(key, value):
        if value is None or value == '':
            return
        existing = out.get(key)
        if existing not in (None, '') and not same_json_fact(existing, value):
            out[key] = None
            conflicts.append(key)
        else:
            out[key] = value
    if code == 'deakin_mit' and len(bachelors) == 1:
        from .scholarship_academic_readiness import DEAKIN_ENGLISH_COUNTRIES
        country = bachelors[0].get('award_country')
        if isinstance(country, str) and country.strip():
            from .verified_tree_bridge import canonicalize_nationality_label
            def listed_country(value):
                if not isinstance(value, str):
                    return None
                normalized = canonicalize_nationality_label(value)
                return next((c for c in DEAKIN_ENGLISH_COUNTRIES if c.casefold() == normalized.casefold()), None)
            canonical = listed_country(country)
            existing = out.get('bachelor_award_country')
            if canonical is not None:
                if listed_country(existing) == canonical:
                    out['bachelor_award_country'] = canonical
                bind('bachelor_award_country', canonical)
            elif existing not in (None, '') and existing != 'Other country':
                # A free-text country not resolved to the reviewed list cannot
                # be replaced by a contradictory positive course declaration.
                # Do not infer that an unrecognized spelling is a negative fact.
                out['bachelor_award_country'] = None
                conflicts.append('bachelor_award_country')
    if code == 'bristol_cs_conversion' and bachelors:
        # Exact source-listed exclusions only. Non-matching names do NOT prove
        # the degree is unrelated; admissions must confirm ambiguous subjects.
        fields = {str(r.get('field_of_study') or '').strip().casefold().replace('_',' ') for r in bachelors}
        if fields & {'computer science','computer engineering','software engineering','intelligent science and technology','actuarial science'}:
            bind('prior_degree_cs_related', True)
    if code == 'bristol_cs_conversion':
        # Internal derived operand, never accept an injected course-context date.
        out.pop('moi_completion_date', None)
        qualifications = [r for r in history if r.get('degree_level') in ('bachelor','master','research_master')]
        if len(qualifications) == 1:
            r = qualifications[0]
            from .qualification_dates import parse_iso_date
            from .profile_evaluator import numeric_score
            day = parse_iso_date(r.get('completion_date'))
            years = numeric_score(r.get('english_medium_full_time_years'))
            english = r.get('taught_examined_english')
            if any(v not in (None,'') for v in (years, english)) or any(out.get(k) not in (None,'') for k in ('moi_degree_kind','moi_award_year','moi_full_time_years','moi_taught_examined_english')):
                bind('moi_degree_kind', 'bachelor' if r['degree_level']=='bachelor' else 'master')
                bind('moi_award_year', day.year if day else None)
                if day is not None:
                    out['moi_completion_date'] = day.isoformat()
                if years is not None and years >= 0:
                    # Context values may arrive as strings from the form.
                    if numeric_score(out.get('moi_full_time_years')) == years:
                        out['moi_full_time_years'] = years
                    bind('moi_full_time_years', years)
                bind('moi_taught_examined_english', {'yes':True,'no':False}.get(english) if isinstance(english,str) else english if type(english) is bool else None)
    # A conflicting qualification must not become a satisfied mixed branch.
    if any(k.startswith('moi_') for k in conflicts):
        for k in ('moi_degree_kind','moi_award_year','moi_full_time_years','moi_taught_examined_english','moi_completion_date'):
            out[k] = None
    return out, conflicts
