from __future__ import annotations
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import AnalysisRequest
from .prolog_bridge import evaluate_requirements
from .engine import ranked_options
from .catalog_service import load_catalog, search_opportunities, get_opportunity, catalog_summary
from .scholarship_matching import find_program_scholarships
from .scholarship_matching import get_program_funding_coverage
from .scholarship_prolog_bridge import check_with_prolog
from .profile_evaluator import evaluate_profile
from pydantic import BaseModel
from .grade_conversion import convert_to_german_grade
class GermanGradeRequest(BaseModel):
    student_grade: float
    maximum_grade: float
    minimum_passing_grade: float

from backend.app.verified_catalog import (
    get_verified_programs,
    get_verified_scholarships,
    get_verified_sources,
    search_verified_programs,
    search_verified_scholarships,
)

DATA = Path(__file__).resolve().parents[2] / 'data' / 'catalog.json'
app = FastAPI(title='ScholarPath API',version='0.2.0',description='Synthetic demo data; not admissions advice')
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])


def catalog():
    return load_catalog()

@app.get('/api/health')
def health():
    from shutil import which
    return {'status':'ok','prolog_available':bool(which('swipl')),'data':'synthetic_demo'}

@app.get('/api/catalog')
def get_catalog():
    return catalog()

@app.get('/api/opportunities')
def discover_opportunities(country: str | None = None, degree_level: str | None = None,
                           field: str | None = None, opportunity_type: str | None = None,
                           q: str | None = None):
    """Search enrollment programs and funding independently; no eligibility claim."""
    from fastapi import HTTPException
    if opportunity_type not in (None, 'program', 'scholarship', 'self_funded'):
        raise HTTPException(status_code=422, detail='opportunity_type must be program, scholarship, or self_funded')
    if degree_level not in (None, 'bachelor', 'master', 'phd'):
        raise HTTPException(status_code=422, detail='Unsupported degree_level')
    items = search_opportunities(catalog(), country=country, degree_level=degree_level,
                                 field=field, opportunity_type=opportunity_type, q=q)
    return {'total': len(items), 'items': items, 'data_status': 'synthetic_demo_not_real'}

@app.get('/api/opportunities/summary')
def opportunities_summary():
    return catalog_summary(catalog())

@app.get('/api/opportunities/{opportunity_type}/{opportunity_id}')
def opportunity_detail(opportunity_type: str, opportunity_id: str):
    item = get_opportunity(catalog(), opportunity_type, opportunity_id)
    if item is None:
        raise HTTPException(status_code=404, detail='Opportunity not found')
    return item

@app.post('/api/analyze')
def analyze(body: AnalysisRequest):
    db = catalog()
    profile = body.profile.model_dump()
    evaluator = evaluate_requirements
    current = ranked_options(db['programs'], db['scholarships'], profile, body.weights.model_dump(),evaluator)
    response = {'mode':'synthetic_demo','profile':profile,'options':current}
    if body.changes:
        # Validate hypothetical changes using the same typed schema; never persist.
        try:
            changed = body.profile.model_copy(update=body.changes)
            verified = type(body.profile).model_validate(changed.model_dump())
        except Exception as e:
            raise HTTPException(status_code=422,detail=f'Invalid scenario: {str(e)}') from e
        amended = verified.model_dump()
        next_options = ranked_options(db['programs'],db['scholarships'],amended,body.weights.model_dump(),evaluator)
        status_before = {(x['program_id'],x['scholarship_id']):(x['admission']['status'],x['scholarship']['status']) for x in current}
        differences = [ {'program_id':x['program_id'],'scholarship_id':x['scholarship_id'],
                          'before':status_before.get((x['program_id'],x['scholarship_id'])),
                          'after':(x['admission']['status'],x['scholarship']['status'])}
                        for x in next_options if status_before.get((x['program_id'],x['scholarship_id'])) != (x['admission']['status'],x['scholarship']['status'])]
        response['what_if']={'changes':body.changes,'options':next_options,'differences':differences,'profile_persisted':False}
    return response

@app.post('/api/nlu/parse')
def parse_text(payload: dict):
    """Explicitly non-LLM parser; refuses to claim support. Actual LLM connector is future work."""
    raise HTTPException(status_code=501,detail='NLU/LLM not configured in this code release. Form mode is available.')


@app.get("/api/verified/programs")
def verified_programs(
    countries: str | None = None,
    degree_level: str | None = None,
    field: str | None = None,
):
    programs = search_verified_programs(
        countries=countries,
        degree_level=degree_level,
        field=field,
    )

    return {
        "total": len(programs),
        "programs": programs,
    }


@app.get("/api/verified/scholarships")
def verified_scholarships(
    countries: str | None = None,
    degree_level: str | None = None,
    funding_type: str | None = None,
    q: str | None = None,
):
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

@app.get("/api/verified/sources")
def verified_sources():
    sources = get_verified_sources()
    return {"total": len(sources), "sources": sources}

@app.get("/api/verified/programs/{program_id}/scholarships")
def program_scholarships(program_id: str):
    try:
        return find_program_scholarships(program_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

@app.get("/api/verified/programs/{program_id}/funding-coverage")
def program_funding_coverage(program_id: str):
    try:
        return get_program_funding_coverage(program_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

@app.post("/api/prolog/check-requirement")
def prolog_check_requirement(payload: dict):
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

@app.post("/api/verified/evaluate-profile")
def verified_evaluate_profile(payload: dict):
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

@app.post("/api/grades/convert/germany")
def german_grade_conversion(body: GermanGradeRequest):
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
