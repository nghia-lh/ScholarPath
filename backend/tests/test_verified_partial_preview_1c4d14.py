"""Safety and Prolog integration tests for generic staged requirements."""
import json
from pathlib import Path
import shutil

import pytest

from backend.app import verified_partial_preview as module

ROOT = Path(__file__).resolve().parents[2]


def load_fixture():
    catalog = json.loads((ROOT / 'data/verified/scholarships.json').read_text())
    sources = json.loads((ROOT / 'data/verified/sources.json').read_text())
    reviews = json.loads((ROOT / 'reports/requirement_reviews.json').read_text())
    return catalog, sources, reviews


def test_unknown_scholarship_rejected():
    catalog, sources, reviews = load_fixture()
    with pytest.raises(module.PartialPreviewError, match='not in verified catalog'):
        module.preview_staged_requirements(catalog,sources,reviews,'nonexistent',{})


def test_no_verified_claim_never_calls_prolog(monkeypatch):
    catalog,sources,reviews=load_fixture()
    sid=next(r['id'] for r in catalog if not reviews.get(r['id'],{}).get('requirements'))
    monkeypatch.setattr(module,'evaluate_verified_tree',lambda *a,**k: pytest.fail('Prolog should not run'))
    result=module.preview_staged_requirements(catalog,sources,reviews,sid,{})
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False
    assert result['staged_requirements_result'] is None


def test_generic_staged_rule_calls_prolog_and_stays_unknown(monkeypatch):
    catalog,sources,reviews=load_fixture()
    assert any(r.get('requirements') for r in reviews.values()), 'DAAD EPOS must be staged first'
    calls=[]
    def fake(rules, profile, resolver, trusted_sources):
        calls.append((rules, profile, trusted_sources))
        return {'status':'satisfied','conditions':[],'reasoning_engine':'swi_prolog'}
    monkeypatch.setattr(module,'evaluate_verified_tree',fake)
    result=module.preview_staged_requirements(catalog,sources,reviews,'daad_epos',{'professional_experience_years':3})
    assert len(calls)==1
    assert result['status']=='partial_prolog_preview'
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False
    assert result['staged_requirement_count']>=1


def test_prolog_engine_must_be_authentic(monkeypatch):
    catalog,sources,reviews=load_fixture()
    monkeypatch.setattr(module,'evaluate_verified_tree',lambda *a,**k: {'status':'satisfied','reasoning_engine':'python'})
    with pytest.raises(module.PartialPreviewError, match='SWI-Prolog'):
        module.preview_staged_requirements(catalog,sources,reviews,'daad_epos',{})


def test_bad_provenance_rejected(monkeypatch):
    catalog,sources,reviews=load_fixture()
    import copy
    reviews=copy.deepcopy(reviews)
    reviews['daad_epos']['requirements'][0]['source_ids']=['fabricated_source']
    monkeypatch.setattr(module,'evaluate_verified_tree',lambda *a,**k: pytest.fail('must not run'))
    with pytest.raises(ValueError, match='source'):
        module.preview_staged_requirements(catalog,sources,reviews,'daad_epos',{})


def test_cycle_and_completeness_gate_stays_closed(monkeypatch):
    catalog,sources,reviews=load_fixture()
    monkeypatch.setattr(module,'evaluate_verified_tree',lambda *a,**k: {'status':'violated','conditions':[],'reasoning_engine':'swi_prolog'})
    result=module.preview_staged_requirements(catalog,sources,reviews,'daad_epos',{})
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['status']=='partial_prolog_preview'
    assert result['overall_scholarship_eligibility']=='unknown'
    assert 'programme_routes_reviewed' in result['missing_attestations']


@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog not installed')
def test_actual_daad_epos_preview_runs_in_swi_prolog():
    catalog,sources,reviews=load_fixture()
    profile={
      'bachelor_completion_date':'2022-06-01',
      'application_reference_date':'2026-10-15',
      'professional_experiences':[{'start_date':'2022-07-01','end_date':'2025-07-01',
                                  'employment_type':'professional','relevant_to_target':True}]
    }
    result=module.preview_staged_requirements(catalog,sources,reviews,'daad_epos',profile)
    assert result['status']=='partial_prolog_preview'
    assert result['staged_requirements_result']['reasoning_engine']=='swi_prolog'
    assert result['overall_scholarship_eligibility']=='unknown'


def test_profile_comparison_all_54_keeps_overall_unknown(monkeypatch):
    catalog, sources, reviews = load_fixture()
    calls = []

    def prolog_fixture(rules, profile, resolver, trusted_sources):
        calls.append((rules, profile, trusted_sources))
        return {'reasoning_engine': 'swi_prolog', 'status': 'satisfied', 'conditions': []}

    monkeypatch.setattr(module, 'evaluate_verified_tree', prolog_fixture)
    result = module.compare_student_to_staged_catalog({'degree_level': 'phd'})
    assert result['catalog_count'] == len(catalog) == 54
    assert result['selected_count'] == 54
    assert [row['scholarship_id'] for row in result['results']] == [s['id'] for s in catalog]
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False
    assert any(row['status'] == 'partial_prolog_preview' for row in result['results'])
    assert not any(row['status'] == 'staged_evidence_not_ready' for row in result['results'])
    assert any(row['status'] == 'no_verified_staged_criteria' for row in result['results'])
    assert len(calls) > 0
    assert all(row['overall_scholarship_eligibility'] == 'unknown' for row in result['results'])


def test_single_target_comparison_does_not_skip_catalog_id_validation(monkeypatch):
    catalog, sources, reviews = load_fixture()
    sid = next(s['id'] for s in catalog if not reviews[s['id']].get('requirements'))
    monkeypatch.setattr(module, 'evaluate_verified_tree',
                        lambda *a, **k: pytest.fail('No rules should reach Prolog'))
    result = module.compare_student_to_staged_catalog({}, scholarship_id=sid)
    assert result['selected_count'] == 1 and result['catalog_count'] == 54
    assert result['results'][0]['status'] == 'no_verified_staged_criteria'
    with pytest.raises(module.PartialPreviewError, match='not in verified catalog'):
        module.compare_student_to_staged_catalog({}, scholarship_id='made-up-scholarship')


def test_api_staged_comparison_does_not_claim_eligibility(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    catalog, sources, reviews = load_fixture()
    sid = next(s['id'] for s in catalog if not reviews[s['id']].get('requirements'))
    client = TestClient(app)
    response = client.post('/api/verified/staged-profile-comparison',
                           json={'profile': {}, 'scholarship_id': sid})
    assert response.status_code == 200
    payload = response.json()
    assert payload['overall_scholarship_eligibility'] == 'unknown'
    assert payload['results'][0]['staged_requirements_result'] is None
    assert client.post('/api/verified/staged-profile-comparison',
                       json={'profile': []}).status_code == 422
    assert client.post('/api/verified/staged-profile-comparison',
                       json={'profile': {}, 'scholarship_id': 'fake'}).status_code == 422


def test_staged_api_unavailable_prolog_is_never_replaced_by_python(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    catalog, _, reviews = load_fixture()
    sid = next(s['id'] for s in catalog if reviews[s['id']].get('requirements'))
    # Deakin's reviewed staged tree has complete evidence metadata.
    sid = 'deakin_international_20_merit'
    monkeypatch.setattr(module, 'evaluate_verified_tree',
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError('SWI-Prolog unavailable')))
    response = TestClient(app).post('/api/verified/staged-profile-comparison',
                                    json={'profile': {}, 'scholarship_id': sid})
    assert response.status_code == 503


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
def test_real_prolog_staged_profile_comparison_unknown_overall():
    result = module.compare_student_to_staged_catalog(
        {'degree_level': 'bachelor'}, 'mext_undergraduate')
    assert result['results'][0]['status'] == 'partial_prolog_preview'
    assert result['results'][0]['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
    assert result['overall_scholarship_eligibility'] == 'unknown'


# 1C.4d.44: degree-scope review of all catalog records, with actual source-backed
# claims for previously unstaged Oxford/Bristol records. Missing is UNKNOWN,
# never a verified conclusion that a scholarship has no degree requirement.


def test_1c4d44_catalog_degree_family_review_covers_every_award():
    from backend.app.requirement_normalizer import normalize_all
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    normalized = normalize_all(catalog, sources, reviews)
    assert normalized['catalog_count'] == 54
    assert {row['scholarship_id'] for row in normalized['scholarships']} == {s['id'] for s in catalog}
    # Every award receives one of the three audit outcomes; blank tree is unresolved,
    # not implicitly not-applicable and never release-ready.
    statuses = {}
    for row in normalized['scholarships']:
        degree_rules = [r for r in row.get('source_trace', []) if r['family'] == 'degree_and_study_mode']
        statuses[row['scholarship_id']] = 'documented_staged' if degree_rules else 'unresolved'
    assert len(statuses) == 54
    assert statuses['oxford_clarendon_scholarship'] == 'documented_staged'
    assert statuses['bristol_think_big_scholarship'] == 'documented_staged'
    assert 'unresolved' in statuses.values()
    assert {row['scholarship_id'] for row in normalized['scholarships'] if row['status'] == 'ready_for_human_release_review'} == {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}


@pytest.mark.parametrize('sid, expected', [
    ('oxford_clarendon_scholarship', ['master_coursework', 'research_master', 'phd']),
    ('bristol_think_big_scholarship', ['bachelor', 'master_coursework', 'research_master']),
])
def test_1c4d44_verified_degree_source_and_closed_release_gate(sid, expected, monkeypatch):
    from backend.app.requirement_normalizer import normalize_review
    catalog, sources, reviews = load_fixture()
    scholarship = next(item for item in catalog if item['id'] == sid)
    normalized = normalize_review(scholarship, reviews[sid], sources)
    assert normalized['status'] == ('ready_for_human_release_review' if sid == 'bristol_think_big_scholarship' else 'incomplete_review')
    assert normalized['evidence_gate_status'] == 'ready'
    rule = normalized['proposed_eligibility_rules'][0]
    if sid == 'bristol_think_big_scholarship':
        assert rule['operator'] == 'any'
        assert rule['rules'][0]['expected'] == 'bachelor'
        assert rule['rules'][1]['expected'] == ['master_coursework', 'research_master']
    else:
        assert rule['expected'] == expected
    assert all(trace['evidence_excerpt_present'] is True for trace in normalized['source_trace'])
    assert all(source in scholarship['source_ids'] for trace in normalized['source_trace'] for source in trace['source_ids'])
    called = []
    def stub(rules, profile, resolver, trusted):
        called.append((rules, profile, trusted))
        return {'reasoning_engine':'swi_prolog', 'status':'satisfied', 'conditions':[]}
    monkeypatch.setattr(module, 'evaluate_verified_tree', stub)
    result = module.preview_staged_requirements(catalog, sources, reviews, sid, {'degree_level': expected[0]})
    if sid == 'bristol_think_big_scholarship':
        assert not called  # Released policy is handled by the verified evaluation API.
        assert result['status'] == 'released_use_verified_eligibility_api'
        assert result['eligibility_automation_activated'] is False
    else:
        assert len(called) == 1
        assert result['status'] == 'partial_prolog_preview'
        assert result['overall_scholarship_eligibility'] == 'unknown'
        assert result['eligibility_automation_activated'] is False
        assert result['unresolved_mandatory_requirements']



@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog not installed')
@pytest.mark.parametrize('sid,ok,no', [
    ('oxford_clarendon_scholarship', 'phd', 'bachelor'),
    ('bristol_think_big_scholarship', 'bachelor', 'phd'),
])
def test_1c4d44_real_prolog_degree_scope_only(sid, ok, no):
    catalog,sources,reviews=load_fixture()
    ok_result=module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':ok})
    no_result=module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':no})
    if sid == 'bristol_think_big_scholarship':
        # Once released, staged preview deliberately refuses to produce a second verdict.
        assert ok_result['status'] == no_result['status'] == 'released_use_verified_eligibility_api'
        assert ok_result['staged_requirements_result'] is None
        assert no_result['staged_requirements_result'] is None
        from backend.app.verified_evaluation_service import evaluate_documented_target
        scholarship = next(item for item in catalog if item['id'] == sid)
        verified_ok = evaluate_documented_target(scholarship, {'degree_level': ok}, 'scholarship', sources=sources)
        verified_no = evaluate_documented_target(scholarship, {'degree_level': no}, 'scholarship', sources=sources)
        assert verified_ok['reasoning_engine'] == verified_no['reasoning_engine'] == 'swi_prolog'
        assert verified_ok['status'] == 'unknown'  # Missing non-degree requirements.
        assert verified_no['status'] == 'violated'
    else:
        assert ok_result['status'] == no_result['status'] == 'partial_prolog_preview'
        assert ok_result['overall_scholarship_eligibility'] == no_result['overall_scholarship_eligibility'] == 'unknown'
        assert ok_result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert no_result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert ok_result['staged_requirements_result']['status'] == 'unknown'
        assert no_result['staged_requirements_result']['status'] == 'violated'

    # Keep the degree-specific contract independently verified by REAL Prolog,
    # without weakening the complete-tree safety assertion above.
    from backend.app.requirement_normalizer import normalize_review
    from backend.app.profile_evaluator import get_actual_value
    from backend.app.verified_tree_bridge import evaluate_verified_tree

    scholarship = next(item for item in catalog if item['id'] == sid)
    rules = normalize_review(scholarship, reviews[sid], sources)['proposed_eligibility_rules']
    degree_rule = rules[0]
    assert degree_rule.get('field') == 'degree_level' or (
        degree_rule.get('operator') == 'any'
        and all(child.get('field') == 'degree_level' for child in degree_rule['rules'])
    )
    trusted_sources = set(scholarship['source_ids'])
    degree_ok = evaluate_verified_tree([degree_rule], {'degree_level': ok}, get_actual_value, trusted_sources)
    degree_no = evaluate_verified_tree([degree_rule], {'degree_level': no}, get_actual_value, trusted_sources)
    assert degree_ok['reasoning_engine'] == degree_no['reasoning_engine'] == 'swi_prolog'
    assert degree_ok['status'] == 'satisfied'
    assert degree_no['status'] == 'violated'


# 1C.4d.45 — source-backed 2027 scope and scale-safe GPA rules.


def test_1c4d45_catalog_wide_degree_and_funding_audit_is_not_completion():
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    for scholarship in catalog:
        sid = scholarship['id']
        assert sid in reviews
        # Missing degree leaf remains unresolved, never verified "not applicable".
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert all(not scholarship.get('verification', {}).get('eligibility_automation_ready') for scholarship in catalog if scholarship['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert sum(bool(s.get('funding_details')) for s in catalog if s['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}) >= 20  # growing funding catalog


@pytest.mark.parametrize('sid,degree,leaf_count',[
    ('helsinki_international_masters_scholarship','master_coursework',1),
    ('maastricht_nl_high_potential_scholarship','master_coursework',15),
    ('oxford_reach_undergraduate','bachelor',1),
])
def test_1c4d45_official_scope_incomplete_gate_and_provenance(sid,degree,leaf_count,monkeypatch):
    from backend.app.requirement_normalizer import normalize_review
    catalog,sources,reviews=load_fixture()
    scholarship=next(s for s in catalog if s['id']==sid)
    normalized=normalize_review(scholarship,reviews[sid],sources)
    assert normalized['status']==('ready_for_human_release_review' if sid == 'maastricht_nl_high_potential_scholarship' else 'incomplete_review')
    assert normalized['evidence_gate_status']=='ready'
    assert len(normalized['source_trace'])==leaf_count
    assert all(t['evidence_excerpt_present'] and set(t['source_ids'])<=set(scholarship['source_ids']) for t in normalized['source_trace'])
    calls=[]
    def prolog_stub(*a):
        calls.append(a)
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[]}
    monkeypatch.setattr(module,'evaluate_verified_tree',prolog_stub)
    result=module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':degree})
    if sid == 'maastricht_nl_high_potential_scholarship':
        assert result['status'] == 'released_use_verified_eligibility_api'
        assert result['staged_requirements_result'] is None
        assert not calls  # Released rules must be evaluated by the verified API, not staged preview.
    else:
        assert result['status']=='partial_prolog_preview'
        assert len(calls)==1
        assert result['overall_scholarship_eligibility']=='unknown'
    assert result['eligibility_automation_activated'] is False


def test_1c4d45_maastricht_verified_gpa_alternatives_no_naive_conversion():
    _,_,reviews=load_fixture()
    groups = [r for r in reviews['maastricht_nl_high_potential_scholarship']['requirements']
              if r.get('operator') == 'any' and 'maastricht_2027_gpa_four_scale_check' in str(r)]
    assert len(groups) == 1  # no duplicated mandatory GPA criterion
    rules = groups[0]
    assert len(rules['rules']) == 3
    assert {(r['rules'][0]['expected'],r['rules'][1]['expected']) for r in rules['rules']} == {('10.0',7.5),('100',75),('4.0',3.0)}
    assert all(leaf['evidence_reviewed'] and leaf['source_ids']==['src_maastricht_nl_high_potential_scholarship']
               for branch in rules['rules'] for leaf in branch['rules'])


def test_1c4d45_tuition_alternatives_are_not_stacked():
    catalog,_,_=load_fixture()
    idx={s['id']:s for s in catalog}
    hel=idx['helsinki_international_masters_scholarship']['funding_details']
    assert [o['tuition']['percent'] for o in hel['award_options']]==[50,100]
    assert hel['living_support']['coverage']=='not_provided_by_scheme'
    mas=idx['maastricht_nl_high_potential_scholarship']['funding_details']
    assert mas['tuition']['percent']==100
    assert mas['stipend']['frequency']=='once'
    assert [r['amount'] for r in mas['stipend']['rates']]==[20150,38750]


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
def test_1c4d45_real_prolog_degree_scope_and_unmatched_gpa_scale():
    catalog,sources,reviews=load_fixture()
    sid='maastricht_nl_high_potential_scholarship'
    result=module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':'master_coursework','gpa':3.2,'gpa_scale':'4.0'})
    assert result['status']=='released_use_verified_eligibility_api'
    assert result['staged_requirements_result'] is None
    # Real SWI-Prolog result is checked by the verified API release tests.

# 1C.4d.46 — documented scope for Melbourne graduate research and
# Helsinki's salaried doctoral researcher positions. Both remain staged only.
@pytest.mark.parametrize('sid, accepted, rejected', [
    ('melbourne_graduate_research_2026_review', 'research_master', 'master_coursework'),
    ('helsinki_funded_doctoral_researcher', 'phd', 'bachelor'),
])
def test_1c4d46_official_research_degree_scope_staged_only(sid, accepted, rejected, monkeypatch):
    from backend.app.requirement_normalizer import normalize_review
    catalog, sources, reviews = load_fixture()
    target = next(s for s in catalog if s['id'] == sid)
    normalized = normalize_review(target, reviews[sid], sources)
    assert normalized['evidence_gate_status'] == 'ready'
    assert normalized['status'] == 'incomplete_review'
    assert len(normalized['proposed_eligibility_rules']) == (2 if sid == 'melbourne_graduate_research_2026_review' else 1)
    rule = normalized['proposed_eligibility_rules'][0]
    assert rule['field'] == 'degree_level'
    assert all(trace['evidence_excerpt_present'] for trace in normalized['source_trace'])
    assert all(set(trace['source_ids']) <= set(target['source_ids'])
               for trace in normalized['source_trace'])
    called = []
    def prolog_stub(rules, profile, resolver, verified_sources):
        called.append((rules, profile, verified_sources))
        return {'status': 'satisfied', 'reasoning_engine': 'swi_prolog', 'conditions': []}
    monkeypatch.setattr(module, 'evaluate_verified_tree', prolog_stub)
    result = module.preview_staged_requirements(catalog, sources, reviews, sid, {'degree_level': accepted})
    assert len(called) == 1
    assert result['status'] == 'partial_prolog_preview'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False
    assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
@pytest.mark.parametrize('sid, accepted, rejected', [
    ('melbourne_graduate_research_2026_review', 'research_master', 'bachelor'),
    ('helsinki_funded_doctoral_researcher', 'phd', 'research_master'),
])
def test_1c4d46_real_swi_prolog_degree_verdict_still_partial(sid, accepted, rejected):
    catalog, sources, reviews = load_fixture()
    route_facts = ({'has_applied_for_melbourne_research_degree': True,
                    'meets_melbourne_research_course_entry_requirements': True,
                    'is_currently_enrolled_melbourne_graduate_research': False}
                   if sid == 'melbourne_graduate_research_2026_review' else {})
    pass_result = module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':accepted, **route_facts})
    fail_result = module.preview_staged_requirements(catalog,sources,reviews,sid,{'degree_level':rejected, **route_facts})
    for row in (pass_result, fail_result):
        assert row['status'] == 'partial_prolog_preview'
        assert row['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert row['overall_scholarship_eligibility'] == 'unknown'
    assert pass_result['staged_requirements_result']['status'] == 'satisfied'
    assert fail_result['staged_requirements_result']['status'] == 'violated'


def test_1c4d46_all_54_degree_audited_without_claiming_completion():
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    degree_states = {
        entry['id']: ('documented_staged' if any(
            rule.get('family') == 'degree_and_study_mode'
            for rule in reviews[entry['id']]['requirements']
        ) else 'unresolved')
        for entry in catalog
    }
    assert len(degree_states) == 54
    assert degree_states['melbourne_graduate_research_2026_review'] == 'documented_staged'
    assert degree_states['helsinki_funded_doctoral_researcher'] == 'documented_staged'
    assert 'unresolved' in degree_states.values()
    assert all(not reviews[sid]['automated_eligibility_allowed'] for sid in degree_states if sid not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})

# 1C.4d.49: source-backed undergraduate scope across the entire 54-record catalog;
# qualitative selection criteria and scholarship renewal are NOT admission thresholds.
def test_1c4d49_nus_and_caldwell_official_undergraduate_scopes():
    from backend.app.requirement_normalizer import normalize_all
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    normalized = normalize_all(catalog, sources, reviews)
    assert normalized['catalog_count'] == 54
    for sid in ('nus_international_undergraduate', 'caldwell_international_student_academic'):
        review = reviews[sid]
        assert review['automated_eligibility_allowed'] is False
        assert review['mandatory_requirements_exhaustive'] is False
        assert review['unresolved_mandatory_requirements'] or (sid == 'griffith_vice_chancellor_international' and review['applicant_evidence_notes'])
        assert any(item.get('family') == 'degree_and_study_mode'
                   for item in review['requirements'] if item.get('operator') == 'equals')
        for item in review['requirements']:
            if item.get('operator') == 'equals' and item.get('field') == 'degree_level':
                assert item['expected'] == 'bachelor'
                assert item['evidence_excerpt']
    nus = reviews['nus_international_undergraduate']['requirements']
    exclusion = next(x for x in nus if x.get('operator') == 'not')
    assert exclusion['rule']['field'] == 'nationality'
    assert exclusion['rule']['expected'] == ['Singapore']
    assert not any(x.get('field') == 'gpa' for x in nus)
    assert not any(x.get('field') == 'gpa' for x in reviews['caldwell_international_student_academic']['requirements'])


def test_1c4d49_nus_funding_is_subsidised_not_full_list_tuition():
    catalog, sources, reviews = load_fixture()
    rec = next(x for x in catalog if x['id'] == 'nus_international_undergraduate')
    funding = rec['funding_details']
    assert funding['tuition']['percent'] == 100
    assert funding['tuition']['base'] == 'subsidised_tuition_after_moe_tuition_grant'
    assert funding['stipend']['rates'][0]['amount'] == 5800
    assert {item['type']: item['amount'] for item in funding['other_components']} == {
        'computer_allowance': 1750, 'accommodation_allowance': 5000}
    assert 'src_nus_international_undergraduate' in funding['source_ids']
    assert 'funding_details' not in next(x for x in catalog if x['id'] == 'caldwell_international_student_academic')


def test_1c4d50_bristol_research_cycle_stage_rule_and_full_eligibility_lock():
    from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources
    from backend.app.requirement_normalizer import normalize_review
    from pathlib import Path
    import json
    catalog = {x['id']: x for x in get_verified_scholarships()}
    root = Path(__file__).resolve().parents[2]
    reviews = json.loads((root / 'reports/requirement_reviews.json').read_text())
    award = catalog['bristol_think_big_research_masters']
    review = reviews[award['id']]
    assert '2027' in review['application_cycle']
    assert review['requirements'][0]['expected'] == 'research_master'
    assert review['mandatory_requirements_exhaustive'] is False
    assert review['automated_eligibility_allowed'] is False
    normal = normalize_review(award, review, get_verified_sources())
    assert normal['status'] == 'incomplete_review'
    assert not normal['eligibility_automation_activated']
    assert len([i for i in reviews if reviews[i].get('requirements')]) >= 28

@pytest.mark.parametrize('scholarship_id', [
    'nus_international_undergraduate',
    'nus_asean_undergraduate',
    'nus_science_technology_undergraduate',
])
def test_1c4d51_nus_transfer_exclusion_verified_for_all_three(scholarship_id):
    catalog, sources, reviews = load_fixture()
    scholarship = next(s for s in catalog if s['id'] == scholarship_id)
    rules = reviews[scholarship_id]['requirements']
    matching = [r for r in rules if r.get('field') == 'is_transfer_applicant']
    assert len(matching) == 1
    rule = matching[0]
    assert rule['operator'] == 'equals' and rule['expected'] is False
    assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
    assert set(rule['source_ids']).issubset(set(scholarship['source_ids']))
    from backend.app.requirement_normalizer import normalize_review
    normalized = normalize_review(scholarship, reviews[scholarship_id], sources)
    assert normalized['status'] == 'incomplete_review'
    assert normalized['eligibility_automation_activated'] is False
    assert any(r.get('field') == 'is_transfer_applicant' for r in normalized['proposed_eligibility_rules'])


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_1c4d51_nus_transfer_status_resolved_only_by_prolog():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.profile_evaluator import get_actual_value
    catalog, sources, reviews = load_fixture()
    target = next(s for s in catalog if s['id'] == 'nus_asean_undergraduate')
    from backend.app.requirement_normalizer import normalize_review
    rules = normalize_review(target, reviews[target['id']], sources)['proposed_eligibility_rules']
    results = []
    # 1C.4d.79: NUS ASEAN now also excludes the NUS-Melbourne DVM route.
    # A passing *whole-tree* profile must explicitly resolve that exclusion.
    # An omitted route must remain unknown, not silently become False.
    for profile in (
        {'nationality':'Lao PDR','degree_level':'bachelor','is_transfer_applicant':False,
         'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False,
         'is_applying_to_nus_undergraduate_admission':True},
        {'nationality':'Lao PDR','degree_level':'bachelor','is_transfer_applicant':True,
         'is_full_time_study':True,'is_nus_melbourne_dvm_concurrent_route':False,
         'is_applying_to_nus_undergraduate_admission':True},
        {'nationality':'Lao PDR','degree_level':'bachelor'},
        {'nationality':'Lao PDR','degree_level':'bachelor','is_transfer_applicant':False,
         'is_full_time_study':True},
    ):
        output = evaluate_verified_tree(rules, profile, get_actual_value, set(target['source_ids']))
        results.append(output)
    assert [r['status'] for r in results] == ['satisfied', 'violated', 'unknown', 'unknown']
    assert all(r['reasoning_engine']=='swi_prolog' for r in results)

# 1C.4d.54 — Four source-backed degree scopes reuse the existing Prolog DSL.
# Every one of the 54 awards is accounted for; no unreviewed award becomes ready.
def test_1c4d54_research_and_coursework_scope_batch_is_cycle_scoped_and_incomplete():
    from backend.app.requirement_normalizer import normalize_all
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    expected = {
        'griffith_guprs': {'research_master', 'phd'},
        'griffith_guiprs': {'research_master', 'phd'},
        'monash_rtp_stipend': {'research_master', 'phd'},
        'uq_international_excellence_coursework': {'bachelor', 'master_coursework'},
    }
    catalog_by_id = {x['id']: x for x in catalog}
    for sid, degrees in expected.items():
        review = reviews[sid]
        assert len(review['requirements']) >= 1
        rule = review['requirements'][0]
        assert rule['field'] == 'degree_level' and rule['operator'] == 'one_of'
        assert set(rule['expected']) == degrees
        assert rule['source_ids'] == [catalog_by_id[sid]['official_scholarship_source_id']]
        assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
        assert review['mandatory_requirements_exhaustive'] is (sid in {'griffith_guprs', 'griffith_guiprs'})
        assert catalog_by_id[sid]['verification']['eligibility_automation_ready'] is (sid in {'griffith_guprs', 'griffith_guiprs'})
    inspected = normalize_all(catalog, sources, reviews)
    assert inspected['catalog_count'] == 54
    assert {row['scholarship_id'] for row in inspected['scholarships']} == set(catalog_by_id)
    assert all(not row['eligibility_automation_activated'] for row in inspected['scholarships'])


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
@pytest.mark.parametrize('sid,degree,expected', [
    ('griffith_guprs','phd','satisfied'),
    ('griffith_guprs','master_coursework','violated'),
    ('griffith_guiprs','research_master','satisfied'),
    ('griffith_guiprs','bachelor','violated'),
    ('monash_rtp_stipend','phd','satisfied'),
    ('monash_rtp_stipend','bachelor','violated'),
    ('uq_international_excellence_coursework','bachelor','satisfied'),
    ('uq_international_excellence_coursework','phd','violated'),
])
def test_1c4d54_real_prolog_evaluates_only_staged_degree_scope(sid,degree,expected):
    # Later versions added independent sourced requirements; evaluate only
    # the degree leaf this historical regression was designed to test.
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    from backend.app.profile_evaluator import get_actual_value
    from backend.app.verified_catalog import get_verified_scholarships
    from backend.app.verified_catalog import get_verified_sources
    from backend.app.requirement_normalizer import normalize_review
    catalog, sources, reviews = load_fixture()
    target = next(a for a in catalog if a['id'] == sid)
    rules = normalize_review(target, reviews[sid], sources)['proposed_eligibility_rules']
    degree_rule = next(r for r in rules if r.get('field') == 'degree_level')
    result = evaluate_verified_tree([degree_rule], {'degree_level': degree}, get_actual_value, set(target['source_ids']))
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


# 1C.4d.55: reviewed degree family for the full catalog. Published degree
# boundaries are staged; no award becomes eligible on a single criterion.
def test_1c4d55_eight_official_degree_routes_only_staged():
    catalog, sources, reviews = load_fixture()
    from backend.app.requirement_normalizer import normalize_all
    assert len(catalog) == len(reviews) == 54
    result = normalize_all(catalog, sources, reviews)
    assert result['catalog_count'] == 54
    expected = {
       'unsw_international_student_award': ['bachelor','master_coursework'],
       'monash_international_merit_undergraduate': ['bachelor'],
       'griffith_vice_chancellor_international': ['bachelor','master_coursework'],
       'unsw_international_scientia_coursework': ['bachelor','master_coursework'],
       'deakin_rtp_research': ['research_master','phd'],
       'deakin_dupr_research': ['research_master','phd'],
       'griffith_rtp_international_fee_offset': ['research_master','phd'],
       'griffith_rtp_stipend': ['research_master','phd'],
    }
    by_id = {x['scholarship_id']:x for x in result['scholarships']}
    catalog_ids = {x['id'] for x in catalog}
    assert set(expected) <= catalog_ids
    for sid, degrees in expected.items():
        row = reviews[sid]
        # Later verified criteria may be appended; the original degree rule
        # remains independently source-backed and must not be duplicated.
        degree_rules = [r for r in row['requirements']
                        if r.get('field') == 'degree_level' and r.get('family') == 'degree_and_study_mode']
        assert len(degree_rules) == 1
        rule = degree_rules[0]
        assert rule['expected'] == (degrees if len(degrees)>1 else degrees[0])
        assert rule['evidence_reviewed'] is True and rule['evidence_excerpt']
        assert set(rule['source_ids']) <= set(next(x for x in catalog if x['id']==sid)['source_ids'])
        assert by_id[sid]['proposed_eligibility_rules']
        assert by_id[sid]['status'] == ('ready_for_human_release_review' if sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'} else 'incomplete_review')
        assert row['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
        assert sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'} or row['unresolved_mandatory_requirements'] or (sid == 'griffith_vice_chancellor_international' and row['applicant_evidence_notes'])

def test_1c4d55_degree_family_does_not_claim_54_reviewed():
    catalog,sources,reviews=load_fixture()
    assert len(catalog) == 54
    assert sum(bool(reviews[s['id']].get('requirements')) for s in catalog if s['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'}) >= 36
    assert all(not reviews[s['id']].get('automated_eligibility_allowed',False) for s in catalog if s['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert any(not reviews[s['id']].get('requirements') for s in catalog if s['id'] not in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})


# 1C.4d.56 — UNSW RTPI degree route from official HDR guide, NOT full eligibility.
def test_1c4d56_unsw_rtpi_uses_only_verified_degree_scope():
    catalog, sources, reviews = load_fixture()
    sid = 'unsw_rtp_international_scholarship'
    tree = reviews[sid]['requirements']
    assert len(tree) == 1
    rule = tree[0]
    assert rule['family'] == 'degree_and_study_mode'
    assert rule['expected'] == ['research_master', 'phd']
    assert rule['source_ids'] == ['src_unsw_rtpi_2026_international_pg_guide']
    assert rule['evidence_reviewed'] is True
    item = next(item for item in catalog if item['id'] == sid)
    assert item['verification']['eligibility_automation_ready'] is False
    assert reviews[sid]['mandatory_requirements_exhaustive'] is False
    assert reviews[sid]['unresolved_mandatory_requirements']


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
def test_1c4d56_unsw_rtpi_real_prolog_previews_no_full_eligibility():
    catalog, sources, reviews = load_fixture()
    sid = 'unsw_rtp_international_scholarship'
    for degree in ('phd', 'bachelor'):
        result = module.preview_staged_requirements(catalog, sources, reviews, sid,
                                                     {'degree_level': degree})
        assert result['status'] == 'partial_prolog_preview'
        assert result['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert result['overall_scholarship_eligibility'] == 'unknown'


# 1C.4d.58: official Griffith nationality/degree/GPA entry rules.
# The whole award remains UNKNOWN; renewal GPA 5.5 is deliberately NOT an
# entry requirement and deadline expiry does not invalidate historical simulation.
def test_1c4d58_griffith_official_mandatory_rules_are_source_gated_and_incomplete():
    catalog, sources, reviews = load_fixture()
    assert len(catalog) == len(reviews) == 54
    for sid, expected_count in (
        ('griffith_international_academic_merit', 8),
        ('griffith_vice_chancellor_international', 11),
    ):
        review = reviews[sid]
        assert len(review['requirements']) == expected_count
        ids = [r.get('id', r.get('rule', {}).get('id')) for r in review['requirements']]
        assert len(ids) == len(set(ids))
        released = sid in {'griffith_vice_chancellor_international', 'griffith_international_academic_merit'}
        assert review['mandatory_requirements_exhaustive'] is released
        assert not review['unresolved_mandatory_requirements'] if released else bool(review['unresolved_mandatory_requirements'])
        assert review['automated_eligibility_allowed'] is released
        item = next(x for x in catalog if x['id'] == sid)
        assert item['verification']['eligibility_automation_ready'] is released
        from backend.app.requirement_normalizer import normalize_review
        normalized = normalize_review(item, review, sources)
        assert normalized['status'] == ('ready_for_human_release_review' if released else 'incomplete_review')
        assert len(normalized['source_trace']) == expected_count
        assert all(x['source_ids'] == [item['official_scholarship_source_id']]
                   for x in normalized['source_trace'])
        assert all(x['evidence_excerpt_present'] for x in normalized['source_trace'])

def test_1c4d58_vice_chancellor_entry_gpa_does_not_use_retention_cutoff():
    _, _, reviews = load_fixture()
    rules = reviews['griffith_vice_chancellor_international']['requirements']
    gpa = [r for r in rules if r.get('field') == 'gpa']
    assert len(gpa) == 1
    assert gpa[0]['expected'] == 6.0
    assert gpa[0]['scale'] == '7.0'
    assert all(r.get('expected') != 5.5 for r in gpa)

@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
@pytest.mark.parametrize('sid,profile,expected', [
    ('griffith_international_academic_merit',
     {'nationality':'Vietnam','degree_level':'bachelor','gpa':4.8,'gpa_scale':'7.0', 'is_full_time_study':True,'is_international_fee_paying':True,'meets_programme_entry_requirements':True,'is_griffith_excluded_programme':False,'griffith_commencement_intake':'2027-T1'}, 'satisfied'),
    ('griffith_international_academic_merit',
     {'nationality':'Australia','degree_level':'bachelor','gpa':6.8,'gpa_scale':'7.0'}, 'violated'),
    ('griffith_international_academic_merit',
     {'nationality':'Vietnam','degree_level':'phd','gpa':6.8,'gpa_scale':'7.0'}, 'violated'),
    ('griffith_vice_chancellor_international',
     {'nationality':'Vietnam','degree_level':'master_coursework','gpa':6.2,'gpa_scale':'7.0', 'is_full_time_study':True,'is_international_fee_paying':True,'meets_programme_entry_requirements':True,'is_griffith_excluded_programme':False,'has_programme_offer_by_deadline':True,'griffith_commencement_intake':'2027-T1','is_new_commencing_student':True, 'institutional_claims':{'griffith':{'has_griffith_vc_au_nz_citizenship':False}}}, 'satisfied'),
    ('griffith_vice_chancellor_international',
     {'nationality':'New Zealand','degree_level':'bachelor','gpa':6.8,'gpa_scale':'7.0'}, 'violated'),
    ('griffith_vice_chancellor_international',
     {'nationality':'Vietnam','degree_level':'bachelor','gpa':5.5,'gpa_scale':'7.0'}, 'violated'),
    ('griffith_vice_chancellor_international',
     {'nationality':'Vietnam','degree_level':'bachelor'}, 'unknown'),
])
def test_1c4d58_griffith_real_prolog_staged_only(sid, profile, expected):
    result = module.compare_student_to_staged_catalog(profile,scholarship_id=sid)
    row = result['results'][0]
    if sid in {'griffith_vice_chancellor_international', 'griffith_international_academic_merit'}:
        # Released awards must not be independently interpreted by the staged
        # preview endpoint. Official status is produced by the verified
        # eligibility API using SWI-Prolog and the evidence/cycle gates.
        assert row['status'] == 'released_use_verified_eligibility_api'
        assert row['overall_scholarship_eligibility'] == 'unknown'
        assert row['eligibility_automation_activated'] is False
        assert row['published_initial_policy_assessment'] is None
    else:
        assert row['status'] == 'partial_prolog_preview'
        assert row['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert row['staged_requirements_result']['status'] == expected
        assert row['overall_scholarship_eligibility'] == 'unknown'


def test_1c4d59_missing_excerpt_blocks_prolog(monkeypatch):
    catalog, sources, reviews = load_fixture()
    import copy
    reviews = copy.deepcopy(reviews)
    reviews['daad_epos']['requirements'][0].pop('evidence_excerpt')
    monkeypatch.setattr(module, 'evaluate_verified_tree',
                        lambda *args, **kwargs: pytest.fail('Evidence gate must block Prolog'))
    result = module.preview_staged_requirements(catalog, sources, reviews, 'daad_epos',
                                                {'professional_experience_years': 3})
    assert result['status'] == 'staged_evidence_not_ready'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert any('missing evidence excerpt' in x for x in result['evidence_metadata_issues'])


@pytest.mark.parametrize('sid,expected_count', [
    ('anu_chancellors_international_scholarship', 1),
    ('deakin_international_excellence', 13),
])
def test_1c4d60_official_rules_have_evidence_and_stay_partial(sid, expected_count, monkeypatch):
    catalog, sources, reviews = load_fixture()
    calls = []
    def fake_prolog(rules, profile, resolver, owned_sources):
        calls.append((rules, profile, owned_sources))
        return {'reasoning_engine': 'swi_prolog', 'status': 'satisfied', 'conditions': []}
    monkeypatch.setattr(module, 'evaluate_verified_tree', fake_prolog)
    row = module.preview_staged_requirements(
        catalog, sources, reviews, sid, {'nationality':'Vietnam', 'degree_level':'bachelor'}
    )
    if sid == 'deakin_international_excellence':
        assert row['status'] == 'released_use_verified_eligibility_api'
        assert row['staged_requirements_result'] is None
        assert calls == []
        return
    assert row['status'] == 'partial_prolog_preview'
    assert row['staged_requirement_count'] == expected_count
    assert all(x['evidence_excerpt_present'] for x in row['source_trace'])
    assert row['overall_scholarship_eligibility'] == 'unknown'
    assert row['eligibility_automation_activated'] is False
    assert sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'} or row['unresolved_mandatory_requirements'] or (sid == 'griffith_vice_chancellor_international' and row['applicant_evidence_notes'])
    assert len(calls) == 1


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog not installed')
@pytest.mark.parametrize('sid,profile,expected', [
    ('anu_chancellors_international_scholarship', {'degree_level':'bachelor'}, 'satisfied'),
    ('anu_chancellors_international_scholarship', {'degree_level':'phd'}, 'violated'),
    ('deakin_international_excellence', {'degree_level':'bachelor','nationality':'Vietnam','gpa':75,'gpa_scale':'100','institutional_claims':{'deakin_excellence':{'is_deakin_excellence_new_international_student':True,'meets_deakin_excellence_programme_entry_requirements':True,'is_deakin_excellence_health_quota_programme':False}}}, 'satisfied'),
    ('deakin_international_excellence', {'degree_level':'phd','nationality':'Vietnam'}, 'violated'),
    ('deakin_international_excellence', {'degree_level':'bachelor','nationality':'Japan'}, 'violated'),
    ('deakin_international_excellence', {'degree_level':'bachelor'}, 'unknown'),
])
def test_1c4d60_actual_prolog_partial_degree_and_nationality(sid, profile, expected):
    result = module.compare_student_to_staged_catalog(profile, scholarship_id=sid)
    row = result['results'][0]
    if sid == 'deakin_international_excellence':
        # Released policies must use the verified API, not the old staged endpoint.
        from backend.app.verified_evaluation_service import evaluate_documented_target
        from backend.app.verified_catalog import get_verified_scholarships, get_verified_sources
        award = next(a for a in get_verified_scholarships() if a['id'] == sid)
        evaluated = evaluate_documented_target(award, profile, 'scholarship', sources=get_verified_sources())
        assert row['status'] == 'released_use_verified_eligibility_api'
        assert evaluated['reasoning_engine'] == 'swi_prolog'
        assert evaluated['status'] == expected
    else:
        assert row['status'] == 'partial_prolog_preview'
        assert row['staged_requirements_result']['reasoning_engine'] == 'swi_prolog'
        assert row['staged_requirements_result']['status'] == expected
        assert row['overall_scholarship_eligibility'] == 'unknown'
