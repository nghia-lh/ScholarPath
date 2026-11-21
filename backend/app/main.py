
"""
ScholarPath API
===============

Backend API for the ScholarPath study abroad
decision support system.

Core components:
- University program discovery
- Scholarship discovery
- Verified admission and funding information
- Rule-based eligibility evaluation using SWI-Prolog
- German grade conversion
- Academic fields catalog (Module 10)

Important:
ScholarPath distinguishes between synthetic demonstration
data and verified catalog information. An eligibility
assessment does not guarantee admission or funding.
"""

from __future__ import annotations

from pathlib import Path
from shutil import which

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ==========================================================
# 1. Internal imports
# ==========================================================

# Existing synthetic/demo analysis
from .models import AnalysisRequest
from .prolog_bridge import evaluate_requirements
from .engine import ranked_options

# Existing catalog
from .catalog_service import (
    load_catalog,
    search_opportunities,
    get_opportunity,
    catalog_summary,
)

# Verified program and scholarship catalog
from .verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
    search_verified_programs,
    search_verified_scholarships,
)

# Scholarship and funding relationships
from .scholarship_matching import (
    find_program_scholarships,
    get_program_funding_coverage,
)

# SWI-Prolog integration
from .scholarship_prolog_bridge import check_with_prolog
from .profile_evaluator import evaluate_profile

# German grade conversion
from .grade_conversion import convert_to_german_grade

# Module 10 — Academic Fields
from .academic_fields import (
    router as academic_fields_router,
)


# ==========================================================
# 2. Application configuration
# ==========================================================

app = FastAPI(
    title="ScholarPath API",
    version="0.2.0",
    description=(
        "Rule-based study abroad decision support system. "
        "Includes synthetic demonstration data and a separate "
        "verified catalog. Results are not admissions advice."
    ),
)

# Allow local React/Vite development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Module 10 endpoints
# GET /api/academic-fields
app.include_router(academic_fields_router)


# ==========================================================
# 3. Request models
# ==========================================================

class GermanGradeRequest(BaseModel):
    student_grade: float
    maximum_grade: float
    minimum_passing_grade: float


# ==========================================================
# 4. Shared catalog helpers
# ==========================================================

DATA = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "catalog.json"
)


def catalog():
    """Load the existing synthetic demonstration catalog."""
    return load_catalog()


# ==========================================================
# 5. System health
# ==========================================================

@app.get("/api/health")
def health():
    """
    Check backend availability and whether the
    SWI-Prolog executable is installed.
    """
    return {
        "status": "ok",
        "prolog_available": bool(which("swipl")),
        "data": "synthetic_demo",
    }


# ==========================================================
# 6. Synthetic demonstration catalog
# ==========================================================

@app.get("/api/catalog")
def get_catalog():
    """Return the synthetic demonstration catalog."""
    return catalog()


@app.get("/api/opportunities")
def discover_opportunities(
    country: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
    opportunity_type: str | None = None,
    q: str | None = None,
):
    """
    Search synthetic degree programs and funding independently.

    Discovery does not establish admission eligibility.
    """

    if opportunity_type not in (
        None,
        "program",
        "scholarship",
        "self_funded",
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "opportunity_type must be program, "
                "scholarship, or self_funded"
            ),
        )

    if degree_level not in (
        None,
        "bachelor",
        "master",
        "phd",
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


@app.get("/api/opportunities/summary")
def opportunities_summary():
    """Return summary statistics for synthetic opportunities."""
    return catalog_summary(catalog())


@app.get(
    "/api/opportunities/{opportunity_type}/{opportunity_id}"
)
def opportunity_detail(
    opportunity_type: str,
    opportunity_id: str,
):
    """Retrieve one synthetic opportunity by ID."""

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
# 7. Synthetic profile analysis
# ==========================================================

@app.post("/api/analyze")
def analyze(body: AnalysisRequest):
    """
    Analyze synthetic program and scholarship options.

    Supports hypothetical what-if changes without
    persisting the modified profile.
    """

    db = catalog()

    profile = body.profile.model_dump()

    current = ranked_options(
        db["programs"],
        db["scholarships"],
        profile,
        body.weights.model_dump(),
        evaluate_requirements,
    )

    response = {
        "mode": "synthetic_demo",
        "profile": profile,
        "options": current,
    }

    if body.changes:
        # Apply hypothetical changes to an in-memory copy.
        # Do not persist or modify the original profile.

        try:
            changed = body.profile.model_copy(
                update=body.changes
            )

            verified = type(body.profile).model_validate(
                changed.model_dump()
            )

        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid scenario: {exc}",
            ) from exc

        amended = verified.model_dump()

        next_options = ranked_options(
            db["programs"],
            db["scholarships"],
            amended,
            body.weights.model_dump(),
            evaluate_requirements,
        )

        # Save previous results for comparison.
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

            previous_status = status_before.get(key)

            new_status = (
                item["admission"]["status"],
                item["scholarship"]["status"],
            )

            if previous_status != new_status:
                differences.append(
                    {
                        "program_id": item["program_id"],
                        "scholarship_id": item["scholarship_id"],
                        "before": previous_status,
                        "after": new_status,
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
# 8. Natural language parsing
# ==========================================================

@app.post("/api/nlu/parse")
def parse_text(payload: dict):
    """
    Natural-language / LLM parsing is not configured.

    This endpoint intentionally returns 501 rather than
    pretending that an LLM integration is available.
    """

    raise HTTPException(
        status_code=501,
        detail=(
            "NLU/LLM not configured in this code release. "
            "Form mode is available."
        ),
    )


# ==========================================================
# 9. Verified university programs
# ==========================================================

@app.get("/api/verified/programs")
def verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
):
    """
    Return programs from the verified catalog.

    Catalog inclusion does not establish whether a particular
    student satisfies all admission requirements.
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
# 10. Verified scholarships
# ==========================================================

@app.get("/api/verified/scholarships")
def verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
):
    """
    Return scholarships from the verified catalog.

    Scholarship eligibility and specific program coverage
    must be evaluated independently.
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
# 11. Verified evidence sources
# ==========================================================

@app.get("/api/verified/sources")
def verified_sources():
    """Return evidence sources used by the verified catalog."""

    sources = get_verified_sources()

    return {
        "total": len(sources),
        "sources": sources,
    }


# ==========================================================
# 12. Program-scholarship relationships
# ==========================================================

@app.get(
    "/api/verified/programs/{program_id}/scholarships"
)
def program_scholarships(program_id: str):
    """
    Find scholarships associated with a particular program.
    """

    try:
        return find_program_scholarships(program_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@app.get(
    "/api/verified/programs/{program_id}/funding-coverage"
)
def program_funding_coverage(program_id: str):
    """
    Check known funding coverage relationships.

    Unknown coverage must not be represented as confirmed.
    """

    try:
        return get_program_funding_coverage(program_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


# ==========================================================
# 13. SWI-Prolog requirement checking
# ==========================================================

@app.post("/api/prolog/check-requirement")
def prolog_check_requirement(payload: dict):
    """
    Run an individual rule through the Prolog bridge.

    Expected JSON:
    {
        "operator": "minimum",
        "expected": 3.0,
        "actual": 3.6
    }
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
# 14. Verified student profile evaluation
# ==========================================================

@app.post("/api/verified/evaluate-profile")
def verified_evaluate_profile(payload: dict):
    """
    Evaluate a student profile against verified requirements.

    Module 10 profile fields may include:
    - previous_field_of_study
    - target_field_of_study

    Additional optional profile data may include:
    - research_papers
    - research_experiences
    - research_proposal

    These attributes are passed to the existing evaluator.
    This endpoint does not create new eligibility rules.

    Only verified program-specific or scholarship-specific
    rules may support a definitive eligibility result.
    """

    try:
        return evaluate_profile(
            profile=payload["profile"],
            program_id=payload.get("program_id"),
            scholarship_id=payload.get("scholarship_id"),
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
# 15. German grade conversion
# ==========================================================

@app.post("/api/grades/convert/germany")
def german_grade_conversion(body: GermanGradeRequest):
    """
    Convert grades using the existing German grade converter.

    The conversion is preliminary and does not establish
    university-specific grade equivalence or admission.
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
