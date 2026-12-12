"""Tests partial real-source review import without activating eligibility."""
import json
import importlib.util
from pathlib import Path
import pytest

SCRIPT=Path(__file__).resolve().parents[2]/'scripts'/'populate_verified_reviews_1c4d4.py'
spec=importlib.util.spec_from_file_location('populate_verified_reviews_1c4d4', SCRIPT)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

CATALOG=Path(__file__).resolve().parents[2]/'data'/'verified'


def data():
    return [json.loads((CATALOG/p).read_text()) for p in ('scholarships.json','sources.json')]


def test_four_real_scholarships_are_staged():
    scholarships,sources=data()
    merged,added=module.plan({},scholarships,sources)
    assert len(added)==4
    assert len(merged)==4
    assert all(x['mandatory_requirements_exhaustive'] is False for x in merged.values())
    assert all(x['automated_eligibility_allowed'] is False for x in merged.values())


def test_no_fabricated_gpa_conversion_or_deakin_exception():
    reviews=module.proposed_reviews()
    griffith=reviews['griffith_international_academic_merit']
    rule=griffith['requirements'][0]
    assert rule['scale']=='7.0' and rule['expected']==4.5
    assert reviews['deakin_international_20_merit']['requirements']==[]
    assert any('India' in x for x in reviews['deakin_international_20_merit']['unresolved_mandatory_requirements'])


def test_normalizer_accepts_partial_real_review_and_keeps_gate_closed():
    from backend.app.requirement_normalizer import normalize_all
    scholarships,sources=data()
    reviews,_=module.plan({},scholarships,sources)
    report=normalize_all(scholarships,sources,reviews)
    assert report['catalog_count']==len(scholarships)
    assert report['status_counts']['incomplete_review']==4
    assert report['status_counts']['not_reviewed']==len(scholarships)-4
    assert all(x['eligibility_automation_activated'] is False for x in report['scholarships'])


def test_idempotence_and_do_not_overwrite_existing_reviews():
    scholarships,sources=data()
    reviews,added=module.plan({},scholarships,sources)
    again,added_again=module.plan(reviews,scholarships,sources)
    assert added_again==[] and again==reviews
    reviews['griffith_guiprs']['research_findings'].append({'personal':'manual addition'})
    with pytest.raises(ValueError,match='refusing to overwrite'):
        module.plan(reviews,scholarships,sources)


def test_broken_source_id_is_rejected():
    scholarships,sources=data()
    with pytest.raises(ValueError,match='Broken source link'):
        module.plan({},scholarships,[])
