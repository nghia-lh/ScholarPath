"""Conditional official GPA references do not become applicant facts."""
import json
from pathlib import Path
import pytest
from backend.app.scholarship_gpa_reference import GpaReferenceRequest, lookup_reference
from backend.app.scholarship_academic_readiness import AWARDS, RESEARCH_AWARDS, COURSES

@pytest.mark.parametrize('scale,score,count',[(4,3.4,6),(10,8.5,4),(100,85,16)])
def test_unknown_qualification_returns_only_conditional_reference(scale,score,count):
    result=lookup_reference(GpaReferenceRequest(scholarship_id='griffith_international_academic_merit',original_gpa=score,original_scale=scale,qualification_type=None))
    assert result['status']=='qualification_required'
    assert result['converted_gpa'] is None and result['eligibility_status'] is None
    assert 'original_scale_threshold' not in result
    preview=result['reference_previews'][0]
    assert preview['qualification_type']=='tertiary'
    assert preview['target_minimum_gpa']==4.5
    assert len(preview['rows'])==count
    assert all(r['scale']==scale for r in preview['rows'])

@pytest.mark.parametrize('qualification,cycle',[(None,'2025'),('secondary','2026-2027')])
def test_preview_never_crosses_explicit_scope(qualification,cycle):
    r=lookup_reference(GpaReferenceRequest(scholarship_id='griffith_international_academic_merit',original_gpa=3.4,original_scale=4,qualification_type=qualification,academic_cycle=cycle))
    assert r['status']=='no_verified_reference' and r['eligibility_status'] is None
    assert not r.get('reference_previews')


def test_missing_pass_mark_never_produces_selected_threshold():
    r=lookup_reference(GpaReferenceRequest(scholarship_id='griffith_international_academic_merit',original_gpa=3.4,original_scale=4,qualification_type='tertiary'))
    assert r['status']=='pass_mark_required'
    assert 'original_scale_threshold' not in r
    assert r['converted_gpa'] is None and r['eligibility_status'] is None
    assert [x['minimum_gpa'] for x in r['reference_previews'][0]['rows']]==[1.5,2,2.2,2.4,2.6,2.7]


def test_all_10_released_awards_no_invented_publication_minimum():
    root=Path(__file__).resolve().parents[2]
    catalog={r['id']:r for r in json.loads((root/'data/verified/scholarships.json').read_text())}
    scope=json.loads((root/'data/verified/mvp_scope_1c4d99.json').read_text())
    assert set(scope['completion_target_15']['ids'][:10])==AWARDS
    assert len(AWARDS)==10 and len(RESEARCH_AWARDS)==2 and len(COURSES)==10
    def leaves(x):
        if isinstance(x,list):
            for c in x: yield from leaves(c)
        elif isinstance(x,dict):
            if 'field' in x: yield x
            for key in ('rules','rule','condition'): yield from leaves(x.get(key))
    for sid in AWARDS:
        fields=list(leaves(catalog[sid]['eligibility_rules']))
        assert fields
        assert not any('publication' in str(r['field']) or 'research_papers' in str(r['field']) for r in fields),sid
        if sid!='griffith_international_academic_merit':
            r=lookup_reference(GpaReferenceRequest(scholarship_id=sid,original_gpa=3.4,original_scale=4,qualification_type=None))
            assert r['status']=='no_verified_reference' and r['eligibility_status'] is None
