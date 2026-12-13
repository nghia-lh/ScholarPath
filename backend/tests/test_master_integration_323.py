"""Programme What-if applicability, source identity and declared country conflicts."""
from copy import deepcopy
import shutil

import pytest

from backend.app import academic_background as ab
from backend.app import scholarship_academic_readiness as ar
from backend.app import programme_field_fit as fit


def bachelor(country):
    return {'degree_level': 'master_coursework', 'academic_history': [
        {'degree_level': 'bachelor', 'status': 'completed', 'award_country': country}]}


@pytest.mark.parametrize('country,context,expected,conflict', [
    ('Australia', 'Canada', None, True), ('Vietnam', 'Australia', None, True),
    ('Viet Nam', 'Australia', None, True), ('unknown spelling', 'Australia', None, True),
    ('AU', 'australia', 'Australia', False), ('Australia', '', 'Australia', False),
    ('Vietnam', 'Other country', 'Other country', False), ('Vietnam', '', '', False),
])
def test_country_context_reuse_and_conflict(country, context, expected, conflict):
    profile = bachelor(country)
    current = {'bachelor_award_country': context}
    old = deepcopy((profile, current))
    result, conflicts = ab.reuse_degree_context(profile, 'deakin_mit', current)
    assert result.get('bachelor_award_country') == expected
    assert bool(conflicts) is conflict
    assert (profile, current) == old


@pytest.fixture
def capture(monkeypatch):
    calls = []
    def fake(rules, facts, resolver, sources):
        from backend.app.verified_tree_bridge import _compile_rule
        values = {}
        for i, rule in enumerate(rules):
            _compile_rule(rule, facts, resolver, sources, values, f'x{i}')
        calls.append(deepcopy(facts))
        return ar._empty_component()
    monkeypatch.setattr(ar, 'evaluate_verified_tree', fake)
    return calls


def test_conflicting_country_is_not_positive_prolog_operand(capture):
    result = ar.evaluate_academic_readiness(ar.DEAKIN, bachelor('Vietnam'), 'deakin_mit', {'bachelor_award_country':'Australia'})
    assert result['profile_context_conflicts'] == ['bachelor_award_country']
    assert capture[-1]['deakin_bachelor_award_country'] is None
    assert result['overall_admission_eligibility'] == 'unknown'


def test_degree_change_keeps_union_and_scope_not_unknown_verdict(capture):
    a, b = {'degree_level':'bachelor'}, {'degree_level':'master_coursework'}
    before = deepcopy((a,b))
    rows = ar.compare_programme_language(a,b)
    assert {r['course_code'] for r in rows} == {c for c, policy in ar.COURSES.items() if policy[0] in ('bachelor','master_coursework')}
    for row in rows:
        outside = 'scenario' if ar.COURSES[row['course_code']][0] == 'bachelor' else 'baseline'
        assert row[f'{outside}_route_status'] == 'degree_missing_or_outside_route'
        assert row[outside]['reasoning_engine'] == 'not_evaluated'
        assert row[f'{outside}_entry_review']['component_statuses'] == {}
        assert row['programme_source_url']
        assert row['scholarship_verdict_changed'] is False
    assert (a,b) == before
    assert ar.compare_programme_language(a, deepcopy(a)) == []


def test_maastricht_entered_and_exited_identity_preserved(capture):
    a = {'degree_level':'master_coursework','maastricht_2027_programme':'MSc Health and Digital Transformation'}
    b = {**a,'maastricht_2027_programme':'MSc Artificial Intelligence'}
    for before, after, side in [(a,b,'scenario'),(b,a,'baseline')]:
        row = next(r for r in ar.compare_programme_language(before,after) if r['course_code']=='maastricht_hdt')
        assert row[f'{side}_route_status']=='programme_identity_unresolved'
        assert row[f'{side}_entry_review']['component_statuses']=={}
        assert row['programme_source_url']==ar.MAASTRICHT_URL


def test_research_components_do_not_execute_for_wrong_degree(capture):
    p = bachelor('Australia')
    result = ar.evaluate_academic_readiness('griffith_guprs', p)
    assert 'research_qualification_component' not in result
    assert 'research_standard_pathways' not in result
    assert not capture


def test_duplicate_source_ids_and_fake_review_status_fail_closed(monkeypatch):
    p = deepcopy(fit.get_verified_programs()[0]); rows = deepcopy(fit.get_verified_sources())
    sid = p['verification']['source_id']; source = next(r for r in rows if r['id']==sid)
    monkeypatch.setattr(fit, 'get_verified_programs', lambda: [p])
    monkeypatch.setattr(fit, 'get_verified_sources', lambda: rows + [deepcopy(source)])
    assert fit.assess_programme_field_fit(p['id'],p['field'])['field_source_ids']==[]
    monkeypatch.setattr(fit, 'get_verified_sources', lambda: rows)
    source['status']='official_source_reviewed_fake'
    assert fit.assess_programme_field_fit(p['id'],p['field'])['reasoning_engine']=='unavailable'


def test_cross_field_provenance_and_malformed_scope(monkeypatch):
    p=deepcopy(fit.get_verified_programs()[0]); rows=deepcopy(fit.get_verified_sources())
    extra={'id':'additional','program_id':p['id'],'source_type':'official_university_website','status':'official_source_reviewed','country':p['country'],'url':'https://example.edu/reviewed'}
    p['verified_interdisciplinary_fields']=[{'field':['bad']},{'field':'artificial_intelligence','source_id':'additional','reviewed_for_programme_cycle':True,'programme_id':p['id'],'source_url':extra['url'],'evidence_excerpt':'Reviewed computing field'}]
    p['fields']=5; p['field_scope_review']={'exhaustive_for_programme_cycle':True,'source_id':p['verification']['source_id']}
    calls=[]
    monkeypatch.setattr(fit,'get_verified_programs',lambda:[p]); monkeypatch.setattr(fit,'get_verified_sources',lambda:rows+[extra])
    def capture_fit(*args):
        calls.append(args); return 'unknown'
    monkeypatch.setattr(fit,'_prolog_fit',capture_fit)
    result=fit.assess_programme_field_fit(p['id'],'artificial_intelligence')
    assert result['field_source_ids']==sorted([p['verification']['source_id'],'additional'])
    assert calls[-1][2]==['artificial_intelligence'] and calls[-1][3] is False


def test_candidate_link_rejects_nonofficial_source_type():
    p=next(p for p in fit.get_verified_programs() if p.get('verified_scholarship_links'))
    rows=deepcopy(fit.get_verified_sources()); sources={r['id']:r for r in rows}
    link=p['verified_scholarship_links'][0]; sources[link['source_id']]['source_type']='community_forum'
    assert fit._reviewed_candidate_scholarship_links(p,sources,{link['scholarship_id']})==[]


@pytest.mark.skipif(not shutil.which('swipl'), reason='Real SWI-Prolog required')
def test_real_prolog_conflicting_country_never_satisfies_alternative():
    p=bachelor('Vietnam'); r=ar.evaluate_academic_readiness(ar.DEAKIN,p,'deakin_mit',{'bachelor_award_country':'Australia'})
    assert r['alternative_english_component']['status']=='unknown'
    assert r['reviewed_english_pathways']['status']=='unknown'
    p=bachelor('AU'); r=ar.evaluate_academic_readiness(ar.DEAKIN,p,'deakin_mit')
    assert r['alternative_english_component']['status']=='satisfied'
    assert r['overall_admission_eligibility']=='unknown'
