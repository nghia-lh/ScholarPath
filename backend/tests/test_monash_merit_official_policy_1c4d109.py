"""Monash Merit source-scoped reviewed subset; only SWI-Prolog decides status."""
import json
import shutil
from pathlib import Path
import pytest
from backend.app.profile_evaluator import (
    MONASH_MERIT_FIELDS, MONASH_MERIT_SOURCE, MONASH_MERIT_STAFF_SOURCE, get_actual_value, validate_rule,
)
from backend.app.requirement_normalizer import normalize_review
from backend.app.verified_tree_bridge import evaluate_verified_tree

ROOT=Path(__file__).resolve().parents[2]
SID="monash_international_merit_undergraduate"

def load():
    awards=json.loads((ROOT/'data/verified/scholarships.json').read_text())
    sources=json.loads((ROOT/'data/verified/sources.json').read_text())
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    award=next(a for a in awards if a['id']==SID)
    rules=normalize_review(award,reviews[SID],sources)['proposed_eligibility_rules']
    return award, reviews[SID], rules

def applicant(**updates):
    values={field:(False if field in {
        'is_monash_merit_current_student','is_monash_merit_australian_year12_student',
        'is_monash_merit_md_commencing','is_monash_merit_pathway_programme',
        'is_monash_merit_transfer_applicant','is_monash_merit_full_time_long_term_staff'} else True) for field in MONASH_MERIT_FIELDS}
    values.update(updates)
    return {'degree_level':'bachelor','is_full_time_study':True,
            'institutional_claims':{'monash_merit':values}}

def test_official_source_and_release_gate_unchanged():
    award,review,rules=load()
    assert len(rules)==11
    assert len(MONASH_MERIT_FIELDS)==9
    assert all(r.get('evidence_reviewed') and r.get('evidence_excerpt')
               and r.get('source_ids') in ([MONASH_MERIT_SOURCE], [MONASH_MERIT_STAFF_SOURCE]) for r in rules)
    assert review['automated_eligibility_allowed'] is True
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['exceptions_reviewed'] is True
    assert review['programme_routes_reviewed'] is True
    assert review['cycle_evidence_reviewed'] is True
    assert review['policy_family_reviews']['exceptions']['reviewed'] is True
    assert review['policy_family_reviews']['programme_routes']['reviewed'] is True
    assert award['verification']['eligibility_automation_ready'] is True
    assert all(r.get('field')!='gpa' for r in rules)  # competitive selection is not a threshold

def test_source_scoped_boolean_claims_no_leakage():
    for field in MONASH_MERIT_FIELDS:
        rule={'field':field,'operator':'equals','expected':True,
              'source_ids':[MONASH_MERIT_STAFF_SOURCE if field=='is_monash_merit_full_time_long_term_staff' else MONASH_MERIT_SOURCE]}
        for value in [True,False,None,'yes',1]:
            p={'institutional_claims':{'monash_merit':{field:value}}}
            assert get_actual_value(p,rule) is (value if isinstance(value,bool) else None)
        assert get_actual_value({'institutional_claims':{'deakin_excellence':{field:True}}},rule) is None
        with pytest.raises(ValueError):
            validate_rule({**rule,'source_ids':['src_deakin_international_excellence']})

def test_ui_declares_all_eight_optional_claims():
    ui=(ROOT/'frontend/src/App.tsx').read_text()
    assert 'monash_merit: {' in ui
    for field in MONASH_MERIT_FIELDS:
        assert field in ui

@pytest.mark.skipif(shutil.which('swipl') is None,reason='SWI-Prolog required')
@pytest.mark.parametrize('update,expected',[
    ({},'satisfied'),
    ({'is_monash_merit_current_student':True},'violated'),
    ({'is_monash_merit_australian_year12_student':True},'violated'),
    ({'is_monash_merit_md_commencing':True},'violated'),
    ({'is_monash_merit_pathway_programme':True},'violated'),
    ({'is_monash_merit_transfer_applicant':True},'violated'),
    ({'has_monash_merit_unconditional_offer':False},'violated'),
    ({'has_monash_merit_unconditional_offer':None},'unknown'),
    ({'is_monash_merit_australian_campus':False},'violated'),
    ({'is_monash_merit_international_student':None},'unknown'),
    ({'is_monash_merit_full_time_long_term_staff':True},'violated'),
    ({'is_monash_merit_full_time_long_term_staff':None},'unknown'),
])
def test_prolog_staged_policy(update,expected):
    award,review,rules=load()
    result=evaluate_verified_tree(rules,applicant(**update),get_actual_value,set(award['source_ids']))
    assert result['reasoning_engine']=='swi_prolog'
    assert result['status']==expected


def test_monash_public_policy_attestation_traces_all_mapped_exceptions_and_routes():
    award, review, rules = load()
    by_id = {raw['id']: normalized for raw, normalized in zip(review['requirements'], rules)}
    families = review['policy_family_reviews']
    ids = set()
    for family in ('exceptions', 'programme_routes'):
        group = families[family]
        assert group['official_url'].startswith('https://www.monash.edu/')
        assert group['source_id'] == MONASH_MERIT_SOURCE
        assert group['mapped_requirement_ids']
        for rid in group['mapped_requirement_ids']:
            assert rid in by_id, rid
            assert rid not in ids, rid
            ids.add(rid)
            assert by_id[rid]['evidence_reviewed'] is True
            assert by_id[rid]['source_ids'] == ([MONASH_MERIT_STAFF_SOURCE] if rid=='monash_merit_staff_employment_exclusion_s1_2027' else [MONASH_MERIT_SOURCE])
    assert len(families['exceptions']['mapped_requirement_ids']) == 6
    assert len(families['programme_routes']['mapped_requirement_ids']) == 4
    # Attested public policy families cannot activate decisions on an
    # unverified cycle or substitute for a human release review.
    assert review['automated_eligibility_allowed'] is True
    assert len(award["eligibility_rules"]) == 11
    assert award['verification']['eligibility_automation_ready'] is True
    assert review["unresolved_mandatory_requirements"] == []


def test_monash_2027_initial_published_policy_evidence_audit_is_distinct_from_release():
    award, review, rules = load()
    audit = review['policy_family_reviews']['initial_public_eligibility_completeness']
    assert audit['reviewed'] is True
    assert audit['initial_requirement_count'] == len(rules) == 11
    assert set(audit['mapped_requirement_ids']) == {r['id'] for r in review['requirements']}
    assert len(audit['source_ids']) == 2
    assert all(r['evidence_reviewed'] and r['evidence_excerpt'] for r in review['requirements'])
    assert audit['competitive_selection_has_no_published_gpa_hard_cutoff'] is True
    assert not audit['individual_applicant_offer_verified']
    assert not audit['individual_scholarship_agreement_attested']
    assert not audit['award_selection_or_acceptance_attested']
    assert audit['automated_eligibility_release_attested']
    assert review['mandatory_requirements_exhaustive'] is True
    assert review['automated_eligibility_allowed'] is True
    assert len(award["eligibility_rules"]) == 11
    assert award['verification']['eligibility_automation_ready'] is True
    for sid, other in json.loads((ROOT/'reports/requirement_reviews.json').read_text()).items():
        if sid not in {SID, 'unsw_international_student_award', 'griffith_vice_chancellor_international', 'griffith_international_academic_merit', 'unsw_international_scientia_coursework', 'deakin_international_excellence'}:
            assert 'initial_public_eligibility_completeness' not in other.get('policy_family_reviews', {})
