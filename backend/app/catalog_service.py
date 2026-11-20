"""Read-only opportunity discovery for the synthetic foundation catalog.

Programs (admission options) and scholarships (funding options) are separate
records. This module NEVER implies that a fixture is an open or real award.
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path
from typing import Any

CATALOG_PATH = Path(__file__).resolve().parents[2] / 'data' / 'catalog.json'


def load_catalog() -> dict[str, Any]:
    db = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    validate_catalog(db)
    return db


def validate_catalog(db: dict[str, Any]) -> None:
    """Fail loudly on broken relationships and duplicate identifiers."""
    programs = db.get('programs', [])
    scholarships = db.get('scholarships', [])
    for label, items in [('program', programs), ('scholarship', scholarships)]:
        ids = [item['id'] for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError(f'Duplicate {label} ID')
    program_ids = {p['id'] for p in programs}
    for scholarship in scholarships:
        for program_id in scholarship.get('applicable_programs', []):
            if program_id not in program_ids:
                raise ValueError(f"Unknown program reference: {program_id}")


def search_opportunities(
    db: dict[str, Any], *, country: str | None = None,
    degree_level: str | None = None, field: str | None = None,
    opportunity_type: str | None = None, q: str | None = None,
) -> list[dict[str, Any]]:
    """Discover opportunities only; eligibility is a separate Prolog decision."""
    results = []
    country_query = country.casefold() if country else None
    field_query = field.casefold() if field else None
    phrase = q.casefold().strip() if q else None

    for p in db['programs']:
        if country_query and p['country'].casefold() != country_query:
            continue
        if degree_level and p['degree_level'] != degree_level:
            continue
        if field_query and field_query not in p['field'].casefold():
            continue
        if phrase and phrase not in ' '.join((p['name'], p['university'], p['country'], p['field'])).casefold():
            continue
        if opportunity_type in (None, 'program', 'self_funded'):
            results.append({
                'id': p['id'], 'type': 'program', 'name': p['name'],
                'country': p['country'], 'university': p['university'],
                'degree_level': p['degree_level'], 'field': p['field'],
                'funding_label': 'Self-funded / funding not selected',
                'verification_status': 'synthetic_demo',
                'application_status': 'not_real',
            })

    if opportunity_type not in (None, 'scholarship'):
        return results

    programs = {p['id']: p for p in db['programs']}
    for scholarship in db['scholarships']:
        for program_id in scholarship['applicable_programs']:
            p = programs[program_id]
            if country_query and p['country'].casefold() != country_query:
                continue
            if degree_level and p['degree_level'] != degree_level:
                continue
            if field_query and field_query not in p['field'].casefold():
                continue
            if phrase and phrase not in ' '.join((scholarship['name'], p['name'], p['university'], p['country'], p['field'])).casefold():
                continue
            results.append({
                'id': scholarship['id'], 'type': 'scholarship',
                'name': scholarship['name'], 'program_id': program_id,
                'country': p['country'], 'university': p['university'],
                'degree_level': p['degree_level'], 'field': p['field'],
                'provider_type': scholarship['provider_type'],
                'funding': scholarship['funding'],
                'verification_status': 'synthetic_demo',
                'application_status': 'not_real',
            })
    return results


def get_opportunity(db: dict[str, Any], opportunity_type: str, opportunity_id: str) -> dict[str, Any] | None:
    key = {'program': 'programs', 'scholarship': 'scholarships'}.get(opportunity_type)
    if key is None:
        return None
    for record in db[key]:
        if record['id'] == opportunity_id:
            return {**record, 'type': opportunity_type, 'verification_status': 'synthetic_demo', 'application_status': 'not_real'}
    return None


def catalog_summary(db: dict[str, Any]) -> dict[str, Any]:
    return {
        'program_count': len(db['programs']),
        'scholarship_count': len(db['scholarships']),
        'countries': dict(sorted(Counter(p['country'] for p in db['programs']).items())),
        'verification_status': 'synthetic_demo',
        'notice': db['notice'],
    }
