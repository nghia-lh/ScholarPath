"""Official UNSW 2026-27 / PUCA1025 T1-2027 policy, strict award scope."""
from pathlib import Path
import json
import shutil
import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.requirement_normalizer import normalize_review
from scripts.audit_eligibility_readiness import inventory

ROOT = Path(__file__).resolve().parents[2]
ISA = 'unsw_international_student_award'
SCI = 'unsw_international_scientia_coursework'
SOURCE = {ISA:'src_unsw_international_student_award', SCI:'src_unsw_international_scientia_coursework'}
NEW_FIELDS = {
 'is_unsw_international_student':{ISA,SCI},
 'is_unsw_isa_eligible_2026_2027_start':{ISA},
 'is_unsw_isa_new_eligible_study_route':{ISA},
 'has_unsw_isa_qualifying_admission_offer':{ISA},
 'has_unsw_isa_personal_statement_within_500_words':{ISA},
 'is_unsw_scientia_term1_2027_eligible_route':{SCI},
 'has_unsw_scientia_offer_by_2026_10_30':{SCI},
 'is_unsw_scientia_pending_year12_or_uac_applicant':{SCI},
}

def data():
    def load(name): return json.loads((ROOT/name).read_text(encoding='utf-8'))
    return load('data/verified/scholarships.json'),load('data/verified/sources.json'),load('reports/requirement_reviews.json')


def test_catalog_wide_institutional_scope_and_full_release_remains_blocked():
    catalog,sources,reviews=data()
    assert len(catalog)==len(reviews)==54
    seen={k:set() for k in NEW_FIELDS}
    for award in catalog:
        sid=award['id']
        for group in reviews[sid]['requirements']:
            rules = group.get('rules', [group])
            for rule in rules:
                if rule.get('field') in NEW_FIELDS:
                    key=rule['field'];seen[key].add(sid)
                    assert sid in NEW_FIELDS[key]
                    assert rule['source_ids']==[SOURCE[sid]]
                    assert rule['evidence_reviewed'] is True
                    assert rule['evidence_locator'] and rule['evidence_excerpt']
                    validate_rule({**rule,'verified':True})
        assert reviews[sid]['automated_eligibility_allowed'] is (sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international', 'unsw_international_student_award', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence', 'bristol_think_big_scholarship', 'maastricht_nl_high_potential_scholarship', 'griffith_guiprs', 'griffith_guprs'})
    assert seen==NEW_FIELDS
    for sid in (ISA,SCI):
        award=next(a for a in catalog if a['id']==sid)
        assert normalize_review(award,reviews[sid],sources)['status']=='ready_for_human_release_review'
    report=inventory()
    assert report['scholarships']==54
    assert report['staged_atomic_leaf_count']>=129
    assert report['human_release_candidates'] == 10
    assert report['criteria_compatibility_summary']['staged_backend_contract_blocked']==0


@pytest.mark.parametrize('sid,field',[(sid,field) for field,owners in NEW_FIELDS.items() for sid in owners])
def test_institution_scope_and_boolean_not_coerced(sid,field):
    _,_,reviews=data()
    rule=next(r for group in reviews[sid]['requirements'] for r in group.get('rules',[group]) if r.get('field')==field)
    for raw in (None, 'yes','true','false', 1,0,[],{},''):
        p={'institutional_claims':{'unsw':{field:raw}}}
        assert get_actual_value(p,rule) is None
    for value in (True,False):
        p={'institutional_claims':{'unsw':{field:value}}}
        assert get_actual_value(p,rule) is value
    assert get_actual_value({field:True},rule) is None
    assert get_actual_value({'institutional_claims':{'bristol':{field:True}}},rule) is None
    bad_source=('src_griffith_vice_chancellor_international' if field=='is_unsw_international_student' else SOURCE[SCI if sid==ISA else ISA])
    with pytest.raises(ValueError):
        validate_rule({**rule,'verified':True,'source_ids':[bad_source]})
    with pytest.raises(ValueError):
        validate_rule({**rule,'verified':True,'expected':False})


def test_frontend_profile_does_not_default_unknown_to_negative():
    code=(ROOT/'frontend/src/App.tsx').read_text(encoding='utf-8')
    from_names={'is_unsw_international_student':'unsw_international_student',
                'is_unsw_isa_eligible_2026_2027_start':'unsw_isa_2026_27_start',
                'is_unsw_isa_new_eligible_study_route':'unsw_isa_new_route',
                'has_unsw_isa_qualifying_admission_offer':'unsw_isa_admission_offer',
                'has_unsw_isa_personal_statement_within_500_words':'unsw_isa_statement_500',
                'is_unsw_scientia_term1_2027_eligible_route':'unsw_scientia_t1_2027_route',
                'has_unsw_scientia_offer_by_2026_10_30':'unsw_scientia_offer_oct2026',
                'is_unsw_scientia_pending_year12_or_uac_applicant':'unsw_scientia_pending_year12_uac'}
    for field,ui in from_names.items():
        assert code.count(ui+': "",')==2
        assert 'profile.'+ui+' === "" ? null' in code
        assert field+': profile.'+ui in code


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('sid,field',[(sid,field) for field,owners in NEW_FIELDS.items() for sid in owners])
def test_new_staged_claims_evaluated_exclusively_by_prolog(sid,field):
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    catalog,sources,reviews=data()
    award=next(a for a in catalog if a['id']==sid)
    normalized=normalize_review(award,reviews[sid],sources)['proposed_eligibility_rules']
    rule=next(r for group in normalized for r in group.get('rules',[group]) if r.get('field')==field)
    for val,status in [(True,'satisfied'),(False,'violated'),(None,'unknown')]:
        result=evaluate_verified_tree([rule],{'institutional_claims':{'unsw':{field:val}}},
                                      get_actual_value,set(award['source_ids']))
        assert result['status']==status
        assert result['reasoning_engine']=='swi_prolog'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
def test_unsw_fulltime_and_missing_input_are_not_inferred_from_degree():
    from backend.app.verified_tree_bridge import evaluate_verified_tree
    catalog,sources,reviews=data()
    for sid in (ISA,SCI):
        award=next(a for a in catalog if a['id']==sid)
        normalized=normalize_review(award,reviews[sid],sources)['proposed_eligibility_rules']
        full=next(r for r in normalized if r.get('field')=='is_full_time_study')
        assert evaluate_verified_tree([full],{'degree_level':'bachelor'},get_actual_value,set(award['source_ids']))['status']=='unknown'
        assert evaluate_verified_tree([full],{'is_full_time_study':False},get_actual_value,set(award['source_ids']))['status']=='violated'
