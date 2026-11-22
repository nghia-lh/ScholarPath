
"""
ScholarPath API — Version 0.2.0

Rule-based Study Abroad Decision Support System
using SWI-Prolog.

Features:
- Synthetic opportunity catalog and what-if analysis
- Verified university program catalog
- Verified scholarship catalog
- Evidence sources
- Program-scholarship funding relationships
- SWI-Prolog requirement evaluation
- Student profile eligibility evaluation
- German grade conversion
- Academic fields catalog (Module 10)

Notes:
- Synthetic demonstration data and verified catalog data
  are maintained separately.
- Discovery results do not establish eligibility.
- An eligibility assessment does not guarantee
  university admission or scholarship funding.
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

# Prolog reasoning and profile evaluation
from .scholarship_prolog_bridge import check_with_prolog
from .profile_evaluator import evaluate_profile

# German GPA conversion
from .grade_conversion import convert_to_german_grade

# Module 10 — Academic Fields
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
        "Rule-based study abroad decision support system "
        "powered by SWI-Prolog. The API provides synthetic "
        "demonstration data, a separate verified catalog, "
        "and evidence-based eligibility evaluation. "
        "Results are not admissions advice."
    ),
)


# ==========================================================
# 3. CORS CONFIGURATION
# ==========================================================

# Development configuration for React/Vite.
#
# Vite normally starts at http://localhost:5173.
# If another Vite process occupies that port, it may
# automatically switch to 5174, 5175, 5176, etc.
#
# Allow localhost and 127.0.0.1 on dynamic ports so
# frontend requests do not fail because of port changes.
#
# IMPORTANT:
# This policy is intended for LOCAL DEVELOPMENT ONLY.
# Use explicit trusted origins in production.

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

# Module 10 — Academic Fields:
#
# GET /api/academic-fields
#
# Returns the field taxonomy and discovery terms
# used by the React frontend.
#
# The academic field catalog supports discovery.
# It does not itself establish admission eligibility.

app.include_router(academic_fields_router)


# ==========================================================
# 5. REQUEST MODELS
# ==========================================================

class GermanGradeRequest(BaseModel):
    """
    Input for preliminary German grade conversion.
    """

    student_grade: float

    maximum_grade: float = Field(gt=0)

    minimum_passing_grade: float


# ==========================================================
# 6. SHARED HELPERS
# ==========================================================

def catalog():
    """
    Load the synthetic demonstration catalog.

    This catalog is separate from the verified
    university program and scholarship datasets.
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
    Check whether FastAPI is running and whether
    the SWI-Prolog executable is available.

    This does not verify that every Prolog rule
    or backend integration is functioning.
    """

    return {
        "status": "ok",
        "prolog_available": bool(which("swipl")),
        "data": "synthetic_demo",
    }


# ==========================================================
# 8. SYNTHETIC OPPORTUNITY CATALOG
# ==========================================================

@app.get(
    "/api/catalog",
    tags=["Synthetic Catalog"],
)
def get_catalog():
    """
    Return the synthetic demonstration dataset.
    """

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

    A search match is not a determination
    of admission or scholarship eligibility.
    """

    allowed_opportunity_types = {
        "program",
        "scholarship",
        "self_funded",
    }

    allowed_degree_levels = {
        "bachelor",
        "master",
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
    """
    Return summary information for
    synthetic opportunities.
    """

    return catalog_summary(catalog())


@app.get(
    "/api/opportunities/{opportunity_type}/{opportunity_id}",
    tags=["Synthetic Catalog"],
)
def opportunity_detail(
    opportunity_type: str,
    opportunity_id: str,
):
    """
    Retrieve one synthetic opportunity.
    """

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

    Supports hypothetical what-if scenarios.

    Changes are evaluated in memory and are
    not persisted to a database.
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
    # What-if scenario validation
    # ------------------------------------------------------

    try:
        # Create a new profile with hypothetical changes.
        # Do not modify the original profile object.

        updated_data = {
            **profile,
            **body.changes,
        }

        validated = type(body.profile).model_validate(
            updated_data
        )

    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid scenario: {exc}",
        ) from exc

    amended_profile = validated.model_dump()

    # ------------------------------------------------------
    # Re-evaluate the hypothetical student profile
    # ------------------------------------------------------

    next_options = ranked_options(
        db["programs"],
        db["scholarships"],
        amended_profile,
        weights,
        evaluate_requirements,
    )

    # ------------------------------------------------------
    # Compare before and after results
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
            differences.append(
                {
                    "program_id": item["program_id"],
                    "scholarship_id": item["scholarship_id"],
                    "before": before,
                    "after": after,
                }
            )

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

    ScholarPath does not currently rely on an
    external LLM or paid AI API.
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
):
    """
    Search university programs in the verified catalog.

    Parameters:
    - countries: optional country filter
    - degree_level: optional degree filter
    - field: optional academic field filter

    A program being listed does not establish
    that a student meets its admission criteria.

    The existing verified catalog service performs
    the actual filtering.
    """

    programs = search_verified_programs(
        countries=countries,
        degree_level=degree_level,
        field=field,
    )

    return {
        "total": len(programs),
        "programs": programs,
    }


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
):
    """
    Search scholarships in the verified catalog.

    Parameters:
    - countries: optional country filter
    - degree_level: optional degree filter
    - funding_type: optional funding category
    - q: optional search query

    Scholarship eligibility and university
    program eligibility are separate assessments.

    A scholarship existing in the catalog does not
    establish that the student will receive funding.
    """

    scholarships = search_verified_scholarships(
        countries=countries,
        degree_level=degree_level,
        funding_type=funding_type,
        q=q,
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
    Return evidence sources recorded
    in the verified catalog.

    Source records should be used to explain
    where admission and scholarship conditions
    originate.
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

    Scholarships and university admissions
    remain separate eligibility assessments.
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
    Return available program funding
    coverage information.

    Missing coverage must not be interpreted
    as confirmed funding.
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
    Evaluate an individual requirement through SWI-Prolog.

    Example request body:

    {
        "operator": "minimum",
        "expected": 3.0,
        "actual": 3.6
    }

    The Prolog bridge performs the actual logical check.

    Supported operators are determined by the
    existing scholarship_prolog_bridge implementation.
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
    Evaluate a student profile against supported,
    verified program and scholarship requirements.

    Main student profile fields:
    - nationality
    - degree_level
    - gpa
    - gpa_scale
    - ielts
    - budget_usd

    Module 10 student profile fields:
    - previous_field_of_study
    - target_field_of_study

    Optional research information:
    - research_papers
    - research_experiences
    - research_proposal

    Optional evaluation targets:
    - program_id
    - scholarship_id

    The React frontend can invoke this endpoint
    separately for multiple university programs
    and scholarships.

    The existing evaluator performs the actual
    rule-based eligibility assessment.

    This route does not introduce new admission
    requirements or claim that every supplied
    student field is evaluated.
    """

    profile = payload.get("profile")

    if not isinstance(profile, dict):
        raise HTTPException(
            status_code=422,
            detail="profile must be a JSON object",
        )

    program_id = payload.get("program_id")

    scholarship_id = payload.get("scholarship_id")

    # Validate optional target IDs.

    for name, value in (
        ("program_id", program_id),
        ("scholarship_id", scholarship_id),
    ):
        if (
            value is not None
            and not isinstance(value, str)
        ):
            raise HTTPException(
                status_code=422,
                detail=f"{name} must be a string or null",
            )

    try:
        return evaluate_profile(
            profile=profile,
            program_id=program_id,
            scholarship_id=scholarship_id,
        )

    except KeyError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Missing field: {exc}",
        ) from exc

    except ValueError as exc:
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
# 17. GERMAN GRADE CONVERSION
# ==========================================================

@app.post(
    "/api/grades/convert/germany",
    tags=["Grade Conversion"],
)
def german_grade_conversion(body: GermanGradeRequest):
    """
    Convert a grade using the German grading scale.

    The existing conversion module contains the
    calculation and validation logic.

    The conversion is indicative and does not
    automatically establish admission eligibility.

    The React frontend should display this
    feature only when a specific German
    university program has been selected.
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
