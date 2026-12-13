
"""
ScholarPath API - Version 0.2.0

Rule-based Study Abroad Decision Support System
powered by SWI-Prolog.

Features:
- Synthetic opportunity catalog and what-if analysis
- Verified university and scholarship catalog
- Evidence sources and funding relationships
- SWI-Prolog requirement evaluation
- Evidence-gated profile eligibility evaluation
- German grade conversion
- Academic fields catalog

Scope:
- Evaluate documented admission and scholarship requirements
- Do not use deadlines or current application status
  as eligibility criteria
- Discovery does not establish eligibility
- Eligibility does not guarantee admission or funding

SWI-Prolog remains the authoritative reasoning engine.
"""

from __future__ import annotations

from shutil import which

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ==========================================================
# 1. INTERNAL MODULES
# ==========================================================

# Synthetic analysis
from .models import AnalysisRequest
from .prolog_bridge import evaluate_requirements
from .engine import ranked_options

# Synthetic opportunity catalog
from .catalog_service import (
    load_catalog,
    search_opportunities,
    get_opportunity,
    catalog_summary,
)

# Verified university and scholarship catalog
from .verified_catalog import (
    get_verified_sources,
    search_verified_programs,
    search_verified_scholarships,
)

# Program-scholarship relationships
from .scholarship_matching import (
    find_program_scholarships,
    get_program_funding_coverage,
)

# SWI-Prolog atomic requirement checking
from .scholarship_prolog_bridge import (
    check_with_prolog,
)

# NEW: Mandatory evidence-gated eligibility service
from .verified_evaluation_service import (
    evaluate_documented_by_id,
)

# German GPA conversion
from .scholarship_gpa_reference import router as scholarship_gpa_reference_router
from .grade_conversion import (
    convert_to_german_grade,
)

# Module 10 - Academic Fields
from .academic_fields import (
    router as academic_fields_router,
)


# ==========================================================
# 2. FASTAPI APPLICATION
# ==========================================================

app = FastAPI(
    title="ScholarPath API",
    version="0.2.0",
    description=(
        "Prolog-based Study Abroad Decision Support System. "
        "ScholarPath evaluates documented university admission "
        "and scholarship requirements using SWI-Prolog. "
        "Verified eligibility requests must pass evidence "
        "verification before reaching the inference engine. "
        "ScholarPath does not check live application availability "
        "or guarantee admission or scholarship awards."
    ),
)


# ==========================================================
# 3. CORS CONFIGURATION
# ==========================================================

# Local development configuration for React/Vite.
#
# Vite may use 5173, 5174, 5175, etc.
#
# IMPORTANT:
# This permissive localhost rule is intended only for
# local development. Use explicit origins in production.

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_origin_regex=(
        r"^http://(?:localhost|127\.0\.0\.1):[0-9]{2,5}$"
    ),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================================
# 4. ROUTER REGISTRATION
# ==========================================================

# Module 10:
# GET /api/academic-fields

app.include_router(academic_fields_router)
app.include_router(scholarship_gpa_reference_router)


# ==========================================================
# 5. REQUEST MODELS
# ==========================================================

class GermanGradeRequest(BaseModel):
    """Input for preliminary German grade conversion."""

    student_grade: float
    maximum_grade: float = Field(gt=0)
    minimum_passing_grade: float


# ==========================================================
# 6. SHARED HELPERS
# ==========================================================

def catalog():
    """
    Load the synthetic demonstration catalog.

    Synthetic data remains separate from the
    documented university and scholarship catalogs.
    """
    return load_catalog()


# ==========================================================
# 7. HEALTH CHECK
# ==========================================================

@app.get(
    "/api/health",
    tags=["System"],
)
def health():
    """
    Check API status and SWI-Prolog availability.

    This does not verify all Prolog rules or
    the complete application workflow.
    """

    return {
        "status": "ok",
        "prolog_available": bool(which("swipl")),
        "data": "mixed_catalogs",
        "verified_catalog": "/api/verified/scholarships",
        "synthetic_demo_catalog": "/api/catalog",
        "evidence_reverified_by_health": False,
    }


# ==========================================================
# 8. SYNTHETIC OPPORTUNITY CATALOG
# ==========================================================

@app.get(
    "/api/catalog",
    tags=["Synthetic Catalog"],
)
def get_catalog():
    """Return synthetic demonstration data."""

    return catalog()


@app.get(
    "/api/opportunities",
    tags=["Synthetic Catalog"],
)
def discover_opportunities(
    country: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
    opportunity_type: str | None = None,
    q: str | None = None,
):
    """
    Search synthetic enrollment and funding options.

    A discovery match does not establish admission
    or scholarship eligibility.
    """

    allowed_opportunity_types = {
        "program",
        "scholarship",
        "self_funded",
    }

    allowed_degree_levels = {
        "bachelor",
        "master",
        "research_master",
        "phd",
    }

    if (
        opportunity_type is not None
        and opportunity_type not in allowed_opportunity_types
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "opportunity_type must be program, "
                "scholarship, or self_funded"
            ),
        )

    if (
        degree_level is not None
        and degree_level not in allowed_degree_levels
    ):
        raise HTTPException(
            status_code=422,
            detail="Unsupported degree_level",
        )

    items = search_opportunities(
        catalog(),
        country=country,
        degree_level=degree_level,
        field=field,
        opportunity_type=opportunity_type,
        q=q,
    )

    return {
        "total": len(items),
        "items": items,
        "data_status": "synthetic_demo_not_real",
    }


@app.get(
    "/api/opportunities/summary",
    tags=["Synthetic Catalog"],
)
def opportunities_summary():
    """Return synthetic catalog statistics."""

    return catalog_summary(catalog())


@app.get(
    "/api/opportunities/{opportunity_type}/{opportunity_id}",
    tags=["Synthetic Catalog"],
)
def opportunity_detail(
    opportunity_type: str,
    opportunity_id: str,
):
    """Retrieve one synthetic opportunity."""

    item = get_opportunity(
        catalog(),
        opportunity_type,
        opportunity_id,
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Opportunity not found",
        )

    return item


# ==========================================================
# 9. SYNTHETIC PROFILE ANALYSIS
# ==========================================================

@app.post(
    "/api/analyze",
    tags=["Synthetic Analysis"],
)
def analyze(body: AnalysisRequest):
    """
    Evaluate synthetic program and scholarship options.

    Supports hypothetical What-if scenarios.

    Changes are evaluated in memory and are not
    persisted to a database.

    This endpoint is for synthetic demonstrations,
    not verified scholarship eligibility.
    """

    db = catalog()

    profile = body.profile.model_dump()
    weights = body.weights.model_dump()

    current = ranked_options(
        db["programs"],
        db["scholarships"],
        profile,
        weights,
        evaluate_requirements,
    )

    response = {
        "mode": "synthetic_demo",
        "profile": profile,
        "options": current,
    }

    if not body.changes:
        return response

    # ------------------------------------------------------
    # 1. Validate hypothetical changes
    # ------------------------------------------------------

    try:
        updated_data = {
            **profile,
            **body.changes,
        }

        validated = type(
            body.profile
        ).model_validate(updated_data)

    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid scenario: {exc}",
        ) from exc

    amended_profile = validated.model_dump()

    # ------------------------------------------------------
    # 2. Re-evaluate with hypothetical profile
    # ------------------------------------------------------

    next_options = ranked_options(
        db["programs"],
        db["scholarships"],
        amended_profile,
        weights,
        evaluate_requirements,
    )

    # ------------------------------------------------------
    # 3. Compare previous and new results
    # ------------------------------------------------------

    status_before = {
        (
            item["program_id"],
            item["scholarship_id"],
        ): (
            item["admission"]["status"],
            item["scholarship"]["status"],
        )
        for item in current
    }

    differences = []

    for item in next_options:
        key = (
            item["program_id"],
            item["scholarship_id"],
        )

        before = status_before.get(key)

        after = (
            item["admission"]["status"],
            item["scholarship"]["status"],
        )

        if before != after:
            differences.append({
                "program_id": item["program_id"],
                "scholarship_id": item["scholarship_id"],
                "before": before,
                "after": after,
            })

    response["what_if"] = {
        "changes": body.changes,
        "options": next_options,
        "differences": differences,
        "profile_persisted": False,
    }

    return response


# ==========================================================
# 10. NATURAL LANGUAGE PROCESSING
# ==========================================================

@app.post(
    "/api/nlu/parse",
    tags=["Natural Language"],
)
def parse_text(payload: dict):
    """
    Natural language parsing is not implemented.

    This endpoint intentionally returns HTTP 501.

    LLM/NLU integration will be implemented later.
    It must never override SWI-Prolog eligibility.
    """

    raise HTTPException(
        status_code=501,
        detail=(
            "NLU/LLM not configured in this code release. "
            "Form mode is available."
        ),
    )


# ==========================================================
# 11. VERIFIED UNIVERSITY PROGRAMS
# ==========================================================

@app.get(
    "/api/verified/programs",
    tags=["Verified Programs"],
)
def verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
    q: str | None = None,
):
    """
    Discover university programs.

    Discovery is independent of application deadlines
    and does not establish admission eligibility.
    """

    programs = search_verified_programs(
        countries=countries,
        degree_level=degree_level,
        field=field,
        q=q,
    )

    return {
        "total": len(programs),
        "programs": programs,
    }


class ProgrammeFitRequest(BaseModel):
    programme_id: str
    target_field: str


@app.post("/api/verified/programme-field-fit", tags=["Verified Programs"])
def verified_programme_field_fit(payload: ProgrammeFitRequest):
    """SWI-Prolog discovery fit; NEVER an admission or scholarship verdict."""
    from .programme_field_fit import assess_programme_field_fit, ProgrammeFitInputError
    try:
        return assess_programme_field_fit(payload.programme_id, payload.target_field)
    except ProgrammeFitInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (RuntimeError, OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Prolog field-fit service unavailable") from exc


@app.get("/api/verified/programme-field-matches", tags=["Verified Programs"])
def verified_programme_field_matches(
    target_field: str | None = None,
    degree_level: str | None = None,
    only_matches: bool = False,
    study_mode: str | None = None,
):
    """Real catalogue shortlist: Prolog field fit, sourced study-mode options."""
    from .programme_field_fit import assess_programme_field_matches, ProgrammeFitInputError
    try:
        return assess_programme_field_matches(target_field, degree_level=degree_level, only_matches=only_matches, study_mode=study_mode)
    except ProgrammeFitInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (RuntimeError, OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Prolog field-fit service unavailable") from exc


# ==========================================================
# 12. VERIFIED SCHOLARSHIPS
# ==========================================================

@app.get(
    "/api/verified/scholarships",
    tags=["Verified Scholarships"],
)
def verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
    scope: str = "all",
):
    """
    Discover documented scholarships.

    Discovery is independent of deadlines.

    Scholarship eligibility and university admission
    eligibility are separate decisions.
    """

    scholarships = search_verified_scholarships(
        countries=countries,
        degree_level=degree_level,
        funding_type=funding_type,
        q=q,
        scope=scope,
    )

    return {
        "total": len(scholarships),
        "scholarships": scholarships,
    }


# ==========================================================
# 13. VERIFIED EVIDENCE SOURCES
# ==========================================================

@app.get(
    "/api/verified/sources",
    tags=["Verified Sources"],
)
def verified_sources():
    """
    Return recorded evidence sources.

    A source being present in the registry does not
    automatically verify every eligibility rule.
    """

    sources = get_verified_sources()

    return {
        "total": len(sources),
        "sources": sources,
    }


# ==========================================================
# 14. PROGRAM-SCHOLARSHIP RELATIONSHIPS
# ==========================================================

@app.get(
    "/api/verified/programs/{program_id}/scholarships",
    tags=["Funding Relationships"],
)
def program_scholarships(program_id: str):
    """
    Find recorded scholarship relationships
    for a selected university program.

    This does not establish confirmed funding.
    """

    try:
        return find_program_scholarships(
            program_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@app.get(
    "/api/verified/programs/{program_id}/funding-coverage",
    tags=["Funding Relationships"],
)
def program_funding_coverage(program_id: str):
    """
    Return recorded program funding coverage.

    Unknown coverage must not be presented
    as confirmed financial support.
    """

    try:
        return get_program_funding_coverage(
            program_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


# ==========================================================
# 15. SWI-PROLOG REQUIREMENT CHECKING
# ==========================================================

@app.post(
    "/api/prolog/check-requirement",
    tags=["Prolog Reasoning"],
)
def prolog_check_requirement(payload: dict):
    """
    Check one requirement using SWI-Prolog.

    This is a generic logical demonstration endpoint.

    It is NOT the verified scholarship eligibility
    endpoint and does not bypass the evidence gate
    for documented catalog assessments.
    """

    try:
        return check_with_prolog(
            operator=payload["operator"],
            expected=payload["expected"],
            actual=payload.get("actual"),
        )

    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc


# ==========================================================
# 16. VERIFIED PROFILE ELIGIBILITY EVALUATION
# ==========================================================

@app.post(
    "/api/verified/evaluate-profile",
    tags=["Prolog Reasoning"],
)
def verified_evaluate_profile(payload: dict):
    """
    Evaluate a student profile against documented
    admission and scholarship requirements.

    REQUIRED WORKFLOW:

        FastAPI
            -> Verified Evaluation Service
            -> Evidence Audit
            -> Unified SWI-Prolog

    If evidence is incomplete or unreviewed,
    the target returns UNKNOWN.

    Applicant data is not allowed to create or
    override the verified eligibility rules.

    Scope:
        Documented requirements only.
        No live deadline or availability checking.

    The LLM must not make eligibility decisions.
    """

    # ------------------------------------------------------
    # 1. Validate student profile
    # ------------------------------------------------------

    profile = payload.get("profile")

    if not isinstance(profile, dict):
        raise HTTPException(
            status_code=422,
            detail="profile must be a JSON object",
        )

    # ------------------------------------------------------
    # 2. Validate optional target IDs
    # ------------------------------------------------------

    program_id = payload.get("program_id")
    scholarship_id = payload.get("scholarship_id")

    for field_name, value in (
        ("program_id", program_id),
        ("scholarship_id", scholarship_id),
    ):
        if value is None:
            continue

        if (
            not isinstance(value, str)
            or not value.strip()
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"{field_name} must be "
                    "a non-empty string or null"
                ),
            )

    if program_id is None and scholarship_id is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "program_id or scholarship_id is required"
            ),
        )

    # ------------------------------------------------------
    # 3. Mandatory evidence-gated evaluation
    # ------------------------------------------------------

    try:
        result = evaluate_documented_by_id(
            profile=profile,
            program_id=program_id,
            scholarship_id=scholarship_id,
        )

    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        # Never silently fall back to Python eligibility
        # reasoning if SWI-Prolog fails.
        raise HTTPException(
            status_code=503,
            detail=(
                "Verified reasoning service unavailable: "
                f"{exc}"
            ),
        ) from exc

    # ------------------------------------------------------
    # 4. Return documented-requirements assessment
    # ------------------------------------------------------

    return result


@app.get("/api/verified/released-programme-routes", tags=["Verified Programs"])
def released_programme_route_index():
    from .scholarship_academic_readiness import released_programme_routes
    from .verified_catalog import final_submission_ids
    return {"scope":"final_10_candidate_programme_routes", "scholarship_ids":final_submission_ids(), "routes":released_programme_routes()}


@app.post("/api/verified/scholarship-academic-readiness", tags=["Prolog Reasoning"])
def scholarship_academic_readiness(payload: dict):
    from .scholarship_academic_readiness import evaluate_academic_readiness
    sid, profile, course = payload.get("scholarship_id"), payload.get("profile"), payload.get("course_code")
    if not isinstance(sid, str) or not isinstance(profile, dict) or (course is not None and not isinstance(course, str)):
        raise HTTPException(status_code=422, detail="Invalid academic readiness input")
    try:
        return evaluate_academic_readiness(sid, profile, course, payload.get("context"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/verified/screen-mvp-scholarships", tags=["Prolog Reasoning"])
def screen_mvp_scholarships(payload: dict):
    """Ten final MVP evaluations; retain five legacy bounded/reference rows separately."""
    from .all_scholarships_service import screen_focused_mvp

    profile = payload.get("profile")
    if not isinstance(profile, dict):
        raise HTTPException(status_code=422, detail="profile must be a JSON object")
    try:
        return screen_focused_mvp(profile)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ==========================================================
# 17. GERMAN GRADE CONVERSION
# ==========================================================

@app.post(
    "/api/grades/convert/germany",
    tags=["Grade Conversion"],
)
def german_grade_conversion(
    body: GermanGradeRequest,
):
    """
    Calculate an indicative German grade conversion.

    This does not establish university admission
    eligibility or replace official assessment.
    """

    try:
        return convert_to_german_grade(
            student_grade=body.student_grade,
            maximum_grade=body.maximum_grade,
            minimum_passing_grade=body.minimum_passing_grade,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

# Progressive profile inputs: never return unverified scholarship-specific
# questions and never create eligibility decisions outside SWI-Prolog.
@app.post("/api/verified/followup-questions", tags=["Prolog Reasoning"])
def verified_followup_questions(payload: dict):
    from .scholarship_followup_service import (
        plan_all_scholarship_followups, plan_target_followups,
    )
    from .verified_catalog import (
        get_verified_scholarships, get_verified_programs, get_verified_sources,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("profile"), dict):
        raise HTTPException(status_code=422, detail="profile must be a JSON object")
    profile = payload["profile"]
    scholarship_id = payload.get("scholarship_id")
    program_id = payload.get("program_id")
    if scholarship_id is not None and program_id is not None:
        raise HTTPException(status_code=422, detail="Select either one scholarship or one program")
    if scholarship_id is None and program_id is None:
        try:
            return plan_all_scholarship_followups(profile)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    target_id = scholarship_id if scholarship_id is not None else program_id
    if not isinstance(target_id, str) or not target_id.strip():
        raise HTTPException(status_code=422, detail="target ID must be a nonempty string")
    targets = get_verified_scholarships() if scholarship_id is not None else get_verified_programs()
    matched = [target for target in targets if target.get("id") == target_id]
    if len(matched) != 1:
        raise HTTPException(status_code=422, detail="Unknown or duplicate target ID")
    try:
        return plan_target_followups(
            matched[0], profile, get_verified_sources(),
            target_type="scholarship" if scholarship_id is not None else "admission",
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/verified/staged-profile-comparison", tags=["Prolog Reasoning"])
def verified_staged_profile_comparison(payload: dict):
    """Prolog comparison of source-reviewed subsets; never full eligibility."""
    from .verified_partial_preview import (
        PartialPreviewError, compare_student_to_staged_catalog,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("profile"), dict):
        raise HTTPException(status_code=422, detail="profile must be a JSON object")
    try:
        return compare_student_to_staged_catalog(
            payload["profile"], payload.get("scholarship_id")
        )
    except (PartialPreviewError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        # A missing SWI-Prolog engine never triggers a Python substitute.
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post('/api/verified/staged-what-if', tags=['Prolog Reasoning'])
def verified_staged_what_if(payload: dict):
    """Compare two explicit profiles via SWI-Prolog; no eligibility release."""
    from .staged_what_if import compare_staged_what_if
    from .verified_partial_preview import PartialPreviewError

    if (not isinstance(payload, dict)
            or not isinstance(payload.get('baseline'), dict)
            or not isinstance(payload.get('scenario'), dict)):
        raise HTTPException(status_code=422, detail='baseline and scenario must be JSON objects')
    try:
        return compare_staged_what_if(
            payload['baseline'], payload['scenario'], payload.get('scholarship_id')
        )
    except (PartialPreviewError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/verified/sydney-usydis-2027-source-scope", tags=["Prolog Reasoning"])
def verified_sydney_usydis_2027_source_scope(payload: dict):
    """USYDIS 2027 source subset only, NEVER a scholarship eligibility release."""
    from .sydney_usydis_initial_scope import preview_sydney_usydis_2027
    try:
        if not isinstance(payload, dict) or not isinstance(payload.get("profile"), dict):
            raise ValueError("profile must be a JSON object")
        return preview_sydney_usydis_2027(payload["profile"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/verified/oxford-selected-course-initial", tags=["Prolog Reasoning"])
def verified_oxford_selected_course_initial(payload: dict):
    """Actual selected Oxford course: Prolog initial conditions, NOT eligibility release."""
    from .oxford_selected_course_assessment import (
        assess_selected_oxford_course, OxfordSelectedCourseError,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("profile"), dict):
        raise HTTPException(status_code=422, detail="profile must be a JSON object")
    try:
        return assess_selected_oxford_course(payload["profile"])
    except (OxfordSelectedCourseError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/verified/oxford-course-what-if", tags=["Prolog Reasoning"])
def verified_oxford_course_what_if(payload: dict):
    """Compare FOUR Oxford 2027/28 course scenarios; never publish eligibility."""
    from .oxford_route_what_if import compare_oxford_course_choices, OxfordRouteWhatIfError
    if not isinstance(payload, dict) or not isinstance(payload.get("profile"), dict):
        raise HTTPException(status_code=422, detail="profile must be a JSON object")
    try:
        return compare_oxford_course_choices(
            payload["profile"],
            acknowledge_hypothetical=payload.get("acknowledge_hypothetical") is True,
        )
    except (OxfordRouteWhatIfError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post('/api/verified/verified-what-if', tags=['Prolog Reasoning'])
def verified_scholarship_what_if(payload: dict):
    """Evaluate two profiles with released, source-gated Prolog eligibility."""
    from .staged_what_if import compare_verified_what_if, ScopedWhatIfError
    from .verified_partial_preview import PartialPreviewError
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail='Expected a JSON object')
    try:
        return compare_verified_what_if(
            payload['baseline'], payload['scenario'], payload['scholarship_id']
        )
    except ScopedWhatIfError as exc:
        return exc.row
    except (PartialPreviewError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post('/api/verified/final-mvp-what-if', tags=['Prolog Reasoning'])
def final_mvp_what_if(payload: dict):
    from .staged_what_if import compare_final_mvp_what_if
    from .verified_partial_preview import PartialPreviewError
    try:
        return compare_final_mvp_what_if(payload['baseline'], payload['scenario'])
    except (PartialPreviewError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post('/api/verified/bounded-research-what-if', tags=['Prolog Reasoning'])
def bounded_research_what_if(payload: dict):
    """Reuse signed research policy screens; never infer catalog eligibility."""
    from .staged_what_if import compare_bounded_what_if
    from .verified_partial_preview import PartialPreviewError
    try:
        return compare_bounded_what_if(payload['baseline'], payload['scenario'], payload['scholarship_id'])
    except (PartialPreviewError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post('/api/verified/financial-feasibility', tags=['Funding Relationships'])
def verified_financial_feasibility(payload: dict):
    """Non-authoritative financial arithmetic over caller-supplied costs/awards."""
    from .financial_feasibility import FinancialPlanError, evaluate_financial_plan
    try:
        return evaluate_financial_plan(payload)
    except FinancialPlanError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post('/api/verified/decision-comparison', tags=['Decision Support'])
def verified_decision_comparison(payload: dict):
    """Rank user-entered alternatives without claiming admission or eligibility."""
    from .decision_comparison import DecisionComparisonError, compare_decision_options
    from .financial_feasibility import FinancialPlanError
    try:
        return compare_decision_options(payload)
    except (DecisionComparisonError, FinancialPlanError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
