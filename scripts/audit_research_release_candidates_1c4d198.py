"""Read-only four-scholarship batch review: evidence and stage boundaries, not release.

Use after the normal 54-award validator, regression, and Prolog truth table.
The script never edits sources, review, catalog, or flags.
"""
from pathlib import Path
import json
from backend.app.requirement_normalizer import normalize_review
from backend.app.oxford_clarendon_route_preview import _bounded_route_signoff_valid
from backend.app.sydney_usydis_initial_scope import _source_scope as _sydney_source_scope

ROOT=Path(__file__).resolve().parents[1]
TARGETS=('oxford_clarendon_scholarship','melbourne_graduate_research_2026_review','nus_research_scholarship','monash_graduate_scholarship')

def audit():
    read=lambda path:json.loads((ROOT/path).read_text(encoding='utf-8'))
    awards={x['id']:x for x in read('data/verified/scholarships.json')}
    reviews=read('reports/requirement_reviews.json')
    sources=read('data/verified/sources.json')
    result={}
    for sid in TARGETS:
        norm=normalize_review(awards[sid],reviews[sid],sources)
        flags={key:reviews[sid].get(key) is True for key in ('mandatory_requirements_exhaustive','exceptions_reviewed','programme_routes_reviewed','cycle_evidence_reviewed','automated_eligibility_allowed')}
        result[sid]={
            'application_cycle':reviews[sid]['application_cycle'],
            'review_status':norm['status'],
            'reviewed_atomic_conditions':len(norm['source_trace']),
            'blocking_eligibility_findings':norm['eligibility_blocking_finding_count'],
            'evidence_metadata_issues':norm['evidence_metadata_issues'],
            'unresolved_review_notes':len(reviews[sid]['unresolved_mandatory_requirements']),
            'review_flags':flags,
            'catalog_automation_enabled':awards[sid].get('verification',{}).get('eligibility_automation_ready') is True,
            'catalog_eligibility_rules_published':bool(awards[sid].get('eligibility_rules')),
            'source_content_reverified_during_this_run':False,
            'missing_review_signoffs':[key for key,approved in flags.items() if not approved],
            'pending_eligibility_findings':[
                {'finding_index':f['finding_index'], 'kind':f['kind'],
                 'mapping_status':f['mapping_status'], 'link_problems':f['problems']}
                for f in norm['finding_links'] if f['eligibility_blocking']],
            'remaining_review_notes':list(reviews[sid]['unresolved_mandatory_requirements']),
        }
    ox=reviews[TARGETS[0]]
    routes=ox['policy_family_reviews']['oxford_clarendon_course_routes_1c4d188']['routes']
    c=ox['policy_family_reviews']['oxford_clarendon_release_boundaries_1c4d198']['classification']
    result[TARGETS[0]]['exact_four_route_integrity']=_bounded_route_signoff_valid(ox,routes)
    result[TARGETS[0]]['classified_remaining_notes']=len(c)==3 and [i['original_note'] for i in c]==ox['unresolved_mandatory_requirements']
    # Batch 209: Reconciliation of four 2027/28 Oxford *official course* pages
    # against the existing source-bound course registry. This is an OFFLINE
    # evidence-consistency check of an explicitly dated manual review, NOT a
    # claim that this audit fetched pages live or released eligibility.
    recheck = ox['policy_family_reviews'].get('oxford_2027_28_official_route_recheck_1c4d209') or {}
    expected_route_facts = [
        ('RD_CN1','phd','2026-12-02T12:00','dphil-computer-science'),
        ('TM_MF1','master_coursework','2027-01-06T12:00','msc-advanced-computer-science'),
        ('TM_FB1','master_coursework','2027-01-07T12:00','msc-social-data-science'),
        ('RD_SJ1','phd','2027-01-07T12:00','dphil-information-communication-social-sciences'),
    ]
    actual_facts = recheck.get('route_facts')
    official_course_url_base = 'https://www.ox.ac.uk/admissions/graduate/courses/'
    source_by_id = {src['id']:src for src in sources}
    recheck_ok = (
        recheck.get('reviewed') is True
        and recheck.get('scope') == 'exact_four_2027_28_full_time_course_pages_only'
        and recheck.get('manual_official_page_recheck_not_runtime_fetch') is True
        and recheck.get('scheme_eligibility_released') is False
        and recheck.get('admission_and_award_selection_separate') is True
        and recheck.get('scheme_urls') == [
            'https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon/applicants',
            'https://www.ox.ac.uk/admissions/graduate/fees-and-funding/funding/clarendon']
        and isinstance(actual_facts,list) and len(actual_facts)==4
        and all(isinstance(row,dict) for row in actual_facts)
        and len(routes)==4
        and all(
            row.get('course_code')==code
            and row.get('entry_cycle')=='2027/28'
            and row.get('degree_level')==degree
            and row.get('deadline_local')==date
            and row.get('time_zone')=='Europe/London'
            and row.get('official_url')==official_course_url_base+slug
            and row.get('source_id')==route.get('source_id')
            and source_by_id.get(row.get('source_id'),{}).get('url')==row.get('official_url')
            and route.get('course_code')==code
            and route.get('degree_level')==degree
            and route.get('entry_cycle')=='2027/28'
            and route.get('funding_deadline_local_date')+'T'+route.get('funding_deadline_local_time')==date
            for row,route,(code,degree,date,slug) in zip(actual_facts,routes,expected_route_facts)
        )
        and reviews['oxford_clarendon_scholarship'].get('automated_eligibility_allowed') is False
        and awards['oxford_clarendon_scholarship'].get('verification',{}).get('eligibility_automation_ready') is False
    )
    result[TARGETS[0]]['official_four_route_manual_recheck']={
        'source_registry_consistent':recheck_ok,
        'route_count':4 if recheck_ok else 0,
        'manual_review_only_no_runtime_fetch':True,
        'eligibility_release_allowed':False,
    }
    if not recheck_ok:
        raise ValueError('Oxford 2027/28 four-course official source recheck mismatch')
    # Preserve the official NUS policy-stage distinction in the read-only audit.
    # These are sources/review metadata, NOT a Python eligibility verdict:
    # compulsory GradApp materials are application readiness; merit and award
    # selection are not fabricated hard scholarship cutoff rules.
    nus_boundary = reviews['nus_research_scholarship'].get('policy_stage_boundaries_1c4d204', {})
    # Batch 208: Verify NUS compulsory application materials are RETAINED at
    # their own stage, not silently deleted or converted into fake Prolog GPA
    # thresholds. The normalizer may exclude them from the *initial eligibility*
    # blocking count, but the independent source/stage contract fails closed.
    nus_review = reviews['nus_research_scholarship']
    nus_stage = nus_review['policy_family_reviews']['nus_policy_stage_reconciliation_1c4d208']
    nus_findings = nus_review['research_findings']
    expected_stage = {
        1: ('informational','source_observation_all_citizenship_groups_no_exclusion','applicant_population',False),
        3: ('application_route','verified_separate_programme_admission_stage','programme_admission',True),
        5: ('evidence','verified_compulsory_application_materials_not_academic_cutoff','application_readiness',True),
    }
    stage_rows = nus_stage.get('finding_stage_contract')
    stage_consistent = (
        nus_stage.get('reviewed') is True
        and nus_stage.get('release_claim') is False
        and nus_stage.get('source_id') == 'src_nus_research'
        and nus_stage.get('official_url') == 'https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship/'
        and nus_stage.get('compulsory_application_items') == [
            'relevant_degree_GPA','statement_of_purpose','recommendation_letters','curriculum_vitae']
        and nus_stage.get('initial_prolog_hard_rules_unchanged') is True
        and nus_stage.get('full_initial_eligibility_policy_verified') is False
        and nus_stage.get('admission_not_inferred') is True
        and nus_stage.get('selection_not_inferred') is True
        and isinstance(stage_rows,list) and len(stage_rows) == 3
        and all(isinstance(r,dict) for r in stage_rows)
        and [r.get('index') for r in stage_rows] == [1,3,5]
        and all(
            (f.get('kind'), f.get('mapping_status'), f.get('policy_stage'),
             f.get('mandatory_at_own_stage')) == expected_stage[i]
            and f.get('source_ids') == ['src_nus_research']
            and f.get('evidence_reviewed') is True
            and r.get('kind') == expected_stage[i][0]
            and r.get('stage') == expected_stage[i][2]
            and r.get('mandatory_at_own_stage') == expected_stage[i][3]
            for r in stage_rows
            for i in [r.get('index')]
            for f in [nus_findings[i]]
        )
        and stage_rows[0].get('hard_nationality_exclusion') is False
        and stage_rows[1].get('scholarship_award_or_admission_inferred') is False
        and stage_rows[2].get('require_documents_uploaded_to_DSS') is False
        and len(normalize_review(awards['nus_research_scholarship'],nus_review,sources)['source_trace']) == 3
        and nus_review.get('automated_eligibility_allowed') is False
        and awards['nus_research_scholarship'].get('verification',{}).get('eligibility_automation_ready') is False
        and not awards['nus_research_scholarship'].get('eligibility_rules')
    )
    result['nus_research_scholarship']['policy_stage_reconciliation'] = {
        'source_and_stage_verified':stage_consistent,
        'compulsory_application_items_retained':4 if stage_consistent else 0,
        'initial_prolog_conditions_unchanged':stage_consistent,
        'admission_and_award_not_inferred':stage_consistent,
        'release_still_closed':True,
    }
    if not stage_consistent:
        raise ValueError('NUS compulsory application/admission stage classification mismatch')

    # Batch 205: Check *entire* published 2026 NUS funding matrix against the
    # existing structured catalog, preserving the award-conditional boundary.
    # This is a Python evidence-integrity check, never an eligibility verdict.
    nus_fin = reviews['nus_research_scholarship']['policy_family_reviews']['nus_2026_funding_and_postaward_1c4d205']
    nus_catalog_fin = awards['nus_research_scholarship'].get('funding_details') or {}
    canonical_nus = {
        ('phd','international'):3000,
        ('research_master','international'):2900,
        ('phd','singapore_permanent_resident'):3400,
        ('research_master','singapore_permanent_resident'):3000,
        ('phd','singapore_citizen'):3800,
        ('research_master','singapore_citizen'):3800,
    }
    def validated_matrix(rows):
        if not isinstance(rows,list) or len(rows)!=6:
            return False
        try:
            converted=[((r['degree'],r['citizenship']),r['amount']) for r in rows]
        except (KeyError,TypeError):
            return False
        # Reject duplicates, missing groups, fake 2027 values, and bool amounts.
        return (len({k for k,v in converted}) == 6 and
                all(type(v) is int and canonical_nus.get(k)==v for k,v in converted))
    nus_fin_ok=(
        nus_fin.get('reviewed') is True and nus_fin.get('release_claim') is False
        and nus_fin.get('official_url') == awards['nus_research_scholarship'].get('official_scholarship_url')+'/'
        and nus_fin.get('source_id') == 'src_nus_research'
        and nus_fin.get('rate_effective_from') == '2026-01-01'
        and nus_fin.get('currency') == 'SGD' and nus_fin.get('frequency') == 'monthly'
        and validated_matrix(nus_fin.get('stipend_rates'))
        and nus_fin.get('tuition_coverage') == 'full_waiver'
        and nus_fin.get('duration_max_months') == {'phd':48,'research_master':24}
        and nus_catalog_fin.get('policy_scope','').startswith('Stipend rates effective from 2026-01-01')
        and nus_catalog_fin.get('stipend',{}).get('currency') == 'SGD'
        and nus_catalog_fin.get('stipend',{}).get('frequency') == 'monthly'
        and validated_matrix(nus_catalog_fin.get('stipend',{}).get('rates'))
        and nus_catalog_fin.get('tuition',{}).get('coverage') == 'full_waiver'
        and nus_catalog_fin.get('award_duration',{}).get('phd_months_max') == 48
        and nus_catalog_fin.get('award_duration',{}).get('research_master_months_max') == 24
        and set(nus_fin.get('postaward_conditions',[])) == {
            'international_students_graduate_assistantship',
            'other_employment_or_awards_require_university_approval'}
        and reviews['nus_research_scholarship']['automated_eligibility_allowed'] is False
    )
    result['nus_research_scholarship']['verified_2026_funding']={
        'evidence_catalog_consistent':nus_fin_ok,
        'matrix_entries':6 if nus_fin_ok else 0,
        'tuition_covered_if_awarded':nus_fin_ok,
        'is_award_or_eligibility_decision':False,
        'policy_year':2026,
    }
    if not nus_fin_ok:
        raise ValueError('NUS published 2026 stipend or post-award evidence mismatch')

    # Monash 2027 research scholarship application ROUNDS are not degree,
    # academic, admission or award-selection verdicts. Verify source-bound
    # distinct international/domestic windows and keep tuition separate.
    mon_fin=reviews['monash_graduate_scholarship']['policy_family_reviews']['monash_2027_rounds_and_funding_1c4d205']
    mon_catalog=awards['monash_graduate_scholarship'].get('funding_details') or {}
    expected_rounds=[(1,'international','02-28'),(2,'domestic','05-31'),
                     (3,'international','08-31'),(4,'domestic','10-31')]
    actual_rounds=mon_fin.get('rounds')
    mon_fin_ok=(
        mon_fin.get('reviewed') is True and mon_fin.get('release_claim') is False
        and mon_fin.get('official_url') == awards['monash_graduate_scholarship'].get('official_scholarship_url')
        and mon_fin.get('source_id') == 'src_monash_graduate_scholarship'
        and mon_fin.get('rate_year') == 2027
        and type(mon_fin.get('annual_stipend_aud')) is int and mon_fin.get('annual_stipend_aud') == 41100
        and isinstance(actual_rounds,list) and len(actual_rounds)==4
        and all((type(r.get('round')) is int and r.get('round')==number
                 and r.get('applicant_group')==group and r.get('closes_month_day')==date
                 and r.get('deadline_year')==2027)
                for r,(number,group,date) in zip(actual_rounds,expected_rounds))
        and len(mon_catalog.get('stipend',{}).get('rates',[]))==2
        and all(rate.get('rate_year')==2027 and rate.get('amount')==41100
                for rate in mon_catalog.get('stipend',{}).get('rates',[]))
        and mon_catalog.get('tuition',{}).get('coverage')=='separate_tuition_scholarship_may_be_packaged'
        and mon_fin.get('no_current_submission_inferred') is True
        and reviews['monash_graduate_scholarship']['automated_eligibility_allowed'] is False
    )
    result['monash_graduate_scholarship']['verified_2027_rounds_and_funding']={
        'evidence_catalog_consistent':mon_fin_ok,
        'rounds_reviewed':4 if mon_fin_ok else 0,
        'stipend_aud_annual':41100 if mon_fin_ok else None,
        'tuition_is_separate':mon_fin_ok,
        'is_award_or_eligibility_decision':False,
    }
    if not mon_fin_ok:
        raise ValueError('Monash 2027 scholarship rounds or stipend evidence mismatch')
    # Batch 206: independent source-linked reconciliation audit; do not treat
    # matching text as proof by itself. The *normalizer* confirms exact
    # requirement IDs and official source identities for every mapped finding.
    mon_reconciliation = reviews['monash_graduate_scholarship']['policy_family_reviews']['monash_duplicate_mandatory_source_reconciliation_1c4d206']
    mon_findings = reviews['monash_graduate_scholarship']['research_findings']
    mon_links = normalize_review(awards['monash_graduate_scholarship'],
                                 reviews['monash_graduate_scholarship'], sources)['finding_links']
    canonical_links = {0:'monash_mgs_2026_research_degree',
                       4:'monash_mgs_2026_research_degree',
                       6:'monash_mgs_english_proficiency',
                       7:'monash_mgs_english_proficiency'}
    mon_reconciliation_ok = (
        mon_reconciliation.get('reviewed') is True
        and mon_reconciliation.get('automated_release_allowed') is False
        and mon_reconciliation.get('no_new_eligibility_rule') is True
        and mon_reconciliation.get('source_id') == 'src_monash_graduate_scholarship'
        and mon_reconciliation.get('reconciled_original_finding_indices') == [0,4,6,7]
        and all(mon_findings[i].get('requirement_id') == rid
                and mon_findings[i].get('mapping_status') == 'mapped_to_reviewed_rule'
                and mon_findings[i].get('evidence_reviewed') is True
                and mon_links[i].get('link_verified') is True
                and mon_links[i].get('eligibility_blocking') is False
                for i,rid in canonical_links.items())
        and mon_findings[1].get('mapping_status') == 'source_observation_nonrestrictive_population_not_eligibility_leaf'
        and mon_findings[1].get('kind') == 'informational'
        and mon_findings[1].get('evidence_reviewed') is True
        and mon_links[1].get('eligibility_blocking') is False
        and result['monash_graduate_scholarship']['blocking_eligibility_findings'] == 0
        and reviews['monash_graduate_scholarship']['automated_eligibility_allowed'] is False
        and awards['monash_graduate_scholarship']['verification']['eligibility_automation_ready'] is False
    )
    result['monash_graduate_scholarship']['duplicate_finding_reconciliation'] = {
        'exact_source_linkage_verified': mon_reconciliation_ok,
        'reconciled_original_findings': 4 if mon_reconciliation_ok else 0,
        'unresolved_applicant_population_review': False,
        'no_new_prolog_rule_needed_for_duplicate_claims': True,
        'overall_eligibility_still_unreleased': True,
    }
    # Batch 207: the source explicitly includes BOTH domestic and international
    # research applicants. It is a nonrestrictive population observation, not a
    # citizenship whitelist. Reject relabeling it as a fake mandatory Prolog
    # cutoff or silently dropping the reviewed primary-source assertion.
    pop_review = reviews['monash_graduate_scholarship']['policy_family_reviews']['monash_inclusive_population_scope_1c4d207']
    population_ok = (
        pop_review.get('reviewed') is True
        and pop_review.get('source_id') == 'src_monash_graduate_scholarship'
        and pop_review.get('official_url') == awards['monash_graduate_scholarship']['official_scholarship_url']
        and pop_review.get('population_finding_index') == 1
        and pop_review.get('population_classification') == 'informational_inclusive_scope'
        and pop_review.get('no_citizenship_restriction_inferred') is True
        and pop_review.get('no_eligibility_leaf_added') is True
        and pop_review.get('other_policy_gates_remain_open') is True
        and mon_findings[1].get('kind') == 'informational'
        and mon_findings[1].get('source_ids') == ['src_monash_graduate_scholarship']
        and mon_findings[1].get('evidence_reviewed') is True
        and 'both domestic and international' in mon_findings[1].get('statement','').lower()
        and 'both domestic and international' in mon_findings[1].get('evidence_excerpt','').lower()
        and not mon_findings[1].get('requirement_id')
        and mon_links[1].get('eligibility_blocking') is False
    )
    # Independently check that a classification-only change did not alter the
    # number or identity of actual reviewed Prolog leaves.
    population_ok = population_ok and {x['id'] for x in reviews['monash_graduate_scholarship']['requirements'] if x.get('id')} == {'monash_mgs_2026_research_degree', 'monash_mgs_english_proficiency'}
    result['monash_graduate_scholarship']['inclusive_applicant_population_review'] = {
        'source_and_semantic_classification_verified': population_ok,
        'domestic_and_international_allowed': population_ok,
        'citizenship_cutoff_added': False,
        'release_unchanged': True,
    }
    if not mon_reconciliation_ok or not population_ok:
        raise ValueError('Monash source population scope classification or evidence linkage invalid')
    # Batch 215: lifecycle facts verified from the university-owned HTML
    # scholarship pages on 2026-12-11. These are evidence/stage facts ONLY.
    # In particular they are not Python eligibility rules, an intake-level
    # admission guarantee, or an approved university-wide scholarship release.
    nus_lifecycle = reviews['nus_research_scholarship']['policy_family_reviews'].get('nus_official_scholarship_lifecycle_1c4d215') or {}
    mon_lifecycle = reviews['monash_graduate_scholarship']['policy_family_reviews'].get('monash_official_scholarship_lifecycle_1c4d215') or {}
    nus_lifecycle_ok = (
        nus_lifecycle.get('reviewed') is True
        and nus_lifecycle.get('source_id') == 'src_nus_research'
        and nus_lifecycle.get('official_url') == 'https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship/'
        and nus_lifecycle.get('academic_scope') == {'degree_levels':['phd','research_master'],'official_upper_honours_or_equivalent':True,'no_numeric_gpa_inferred':True}
        and nus_lifecycle.get('citizenship_groups') == ['singapore_citizen','singapore_permanent_resident','international']
        and nus_lifecycle.get('compulsory_graduate_application_items') == ['relevant_degree_GPA','statement_of_purpose','recommendation_letters','curriculum_vitae']
        and nus_lifecycle.get('optional_application_evidence') == ['GRE','publications_or_research_projects','TOEFL_or_IELTS_for_non_native_speakers']
        and nus_lifecycle.get('application_process') == {'channel':'NUS_GradApp','scholarship_interest_indicated_in_admissions_application':True,'deadlines_faculty_specific':True,'intakes':['august','january']}
        and nus_lifecycle.get('award_terms') == {'tuition':'full_waiver_if_awarded','stipend':'six_2026_rates_verified_separately','initial_tenure_months':12,'subsequent_renewal':'semester_by_semester_subject_to_satisfactory_progress_and_university_discretion','max_duration_months':{'phd':48,'research_master':24},'additional_employment_or_award_requires_prior_university_approval':True,'international_scholar_graduate_assistantship_required':True,'no_specific_bond_requirements':True}
        and nus_lifecycle.get('policy_stage_separation') == {'academic_scholarship_scope':'initial_eligibility','compulsory_materials':'application_readiness','optional_evidence':'competitive_support','award_terms':'postaward_and_funding','admission_and_selection':'not_inferred'}
        and nus_lifecycle.get('release_claim') is False
        and reviews['nus_research_scholarship'].get('automated_eligibility_allowed') is False
        and awards['nus_research_scholarship']['verification']['eligibility_automation_ready'] is False
        and not awards['nus_research_scholarship'].get('eligibility_rules')
        and result['nus_research_scholarship']['blocking_eligibility_findings'] == 0
    )
    mon_lifecycle_ok = (
        mon_lifecycle.get('reviewed') is True
        and mon_lifecycle.get('source_id') == 'src_monash_graduate_scholarship'
        and mon_lifecycle.get('official_url') == 'https://www.monash.edu/study/fees-scholarships/scholarships/find-a-scholarship/monash-graduate-scholarship-mgs'
        and mon_lifecycle.get('academic_scope') == {'degree_levels':['research_master','phd'],'location':'Monash_Australia_campus','joint_award_monash_home_institution_required':True}
        and mon_lifecycle.get('applicant_groups') == ['australian_citizen','new_zealand_citizen','australian_permanent_resident','australian_humanitarian_visa_holder','international']
        and mon_lifecycle.get('published_requirements') == ['competitive_scholarship_selection_process','monash_english_language_proficiency']
        and mon_lifecycle.get('selection_factors_not_numeric_hard_cutoffs') == ['academic_excellence','research_outputs','prior_research_experience']
        and mon_lifecycle.get('application_process') == {'applies_with_research_course_admission_unless_already_enrolled':True,'portal':'Monash_myApp','specific_MGS_selection_not_required':True,'2027_rounds':[{'round':1,'group':'international','month_day':'02-28'},{'round':2,'group':'domestic','month_day':'05-31'},{'round':3,'group':'international','month_day':'08-31'},{'round':4,'group':'domestic','month_day':'10-31'}]}
        and mon_lifecycle.get('award_terms') == {'stipend_2027_aud_annual':41100,'relocation_allowance_if_eligible':True,'tuition_scholarship_separate':True,'award_not_guaranteed':True}
        and mon_lifecycle.get('policy_stage_separation') == {'degree_campus_joint_and_english':'initial_scholarship_scope','course_admission':'separate_admission','competitive_selection':'not_hard_cutoff','rounds':'application_timing','funding':'award_conditional'}
        and mon_lifecycle.get('release_claim') is False
        and reviews['monash_graduate_scholarship'].get('automated_eligibility_allowed') is False
        and awards['monash_graduate_scholarship']['verification']['eligibility_automation_ready'] is False
        and not awards['monash_graduate_scholarship'].get('eligibility_rules')
        and result['monash_graduate_scholarship']['blocking_eligibility_findings'] == 0
    )
    result['nus_research_scholarship']['official_lifecycle_policy'] = {
        'source_facts_consistent':nus_lifecycle_ok,'application_required_items':4,'optional_evidence_groups':3,
        'university_level_only':True,'postaward_restrictions_separate':True,'released':False}
    result['monash_graduate_scholarship']['official_lifecycle_policy'] = {
        'source_facts_consistent':mon_lifecycle_ok,'applicant_groups':5,'rounds_2027':4,
        'tuition_separate_from_stipend':True,'released':False}
    if not nus_lifecycle_ok or not mon_lifecycle_ok:
        raise ValueError('NUS/Monash lifecycle official policy evidence mismatch')
    # Batch 216: directly reviewed the complete official NUSGS.030/21
    # scholarship terms (30 Oct 2025), including both annexes. This resolves
    # ONE post-award source review note, not initial eligibility signoffs.
    terms = reviews['nus_research_scholarship']['policy_family_reviews'].get(
        'nus_2025_official_terms_full_document_1c4d216') or {}
    expected_clauses = {
        'initial_tenure_12_months_renewal_semester_discretion':'4, page 1',
        'max_master_24_and_phd_48_months':'4, page 1',
        'full_time_study_and_residence_in_singapore':'3 and 5, page 1',
        'international_graduate_assistantship':'6 and Annex B, pages 1 and 5',
        'work_limit_16_hours_per_week':'6, page 1',
        'citizen_or_pr_additional_duties':'7, pages 1-2',
        'other_employment_and_concurrent_awards_prior_written_approval':'8, page 2',
        'programme_change_requires_prior_written_permission':'8, page 2',
        'stipend_ceases_part_time_or_expiry_or_thesis_or_withdrawal':'9, page 2',
        'university_may_withhold_or_terminate_on_unsatisfactory_progress':'10, pages 2-3',
        'no_extra_travel_or_living_assistance':'15, page 3',
        '2026_six_stipend_rates_and_conditional_phd_topup':'Annex A, page 4',
        'international_assistantship_service_hours':'Annex B, page 5',
    }
    expected_note = 'Read applicable terms and conditions for progress, teaching duties, restrictions and extensions.'
    document_ok = (
        terms.get('reviewed') is True
        and terms.get('official_document_date') == '2025-10-30'
        and terms.get('official_document_id') == 'NUSGS.030/21'
        and terms.get('source_id') == 'src_nus_research'
        and terms.get('official_url') == 'https://nusgs.nus.edu.sg/wp-content/uploads/2026/07/NUS-Research-Scholarship-Terms-Conditions.pdf'
        and terms.get('publication_page') == 'https://nusgs.nus.edu.sg/scholarships/nus-research-scholarship/'
        and terms.get('verified_clause_map') == expected_clauses
        and terms.get('annex_a') == {
            'monthly_base_stipend_sgd_2026': {
                'phd':{'singapore_citizen':3800,'singapore_permanent_resident':3400,'international':3000},
                'research_master':{'singapore_citizen':3800,'singapore_permanent_resident':3000,'international':2900}},
            'phd_post_qualifying_exam_topup_sgd_per_month_max':500,
            'topup_guaranteed':False,
            'additional_stipend_subject_to_performance_and_renewal':True,
            'topup_only_up_to_candidature_month':48}
        and terms.get('annex_b') == {
            'applies_to_international_scholars_admitted_from_ay':'2014/2015',
            'total_hours':{'phd':416,'research_master_two_year':156,'research_master_one_year':78},
            'service_unpaid':True,'not_initial_applicant_exclusion':True}
        and terms.get('finance_guards') == {
            'tuition_full_waiver_only_if_awarded':True,
            'scholarship_award_not_guaranteed':True,
            'thesis_candidature_and_funding_terms_not_pre_admission_eligibility':True,
            'no_additional_travel_living_grant_guaranteed':True}
        and terms.get('review_note_resolved') == expected_note
        and expected_note not in reviews['nus_research_scholarship']['unresolved_mandatory_requirements']
        and terms.get('initial_scholarship_eligibility_released') is False
        and reviews['nus_research_scholarship']['exceptions_reviewed'] is False
        and reviews['nus_research_scholarship']['automated_eligibility_allowed'] is False
        and not awards['nus_research_scholarship'].get('eligibility_rules')
    )
    result['nus_research_scholarship']['official_2025_terms_and_2026_annexes'] = {
        'full_five_page_document_reviewed':document_ok,
        'resolved_postaward_review_note': document_ok,
        'verified_2026_six_stipend_tiers':document_ok,
        'conditional_phd_topup_not_guaranteed':True,
        'initial_release_still_closed':True,
    }
    if not document_ok:
        raise ValueError('NUS official 2025 terms and 2026 annex evidence mismatch')

    result['nus_research_scholarship']['policy_stage_boundaries'] = {
        'initial_scholarship_scope': nus_boundary.get('initial_scholarship_scope', []),
        'graduate_application_readiness': nus_boundary.get('graduate_application_readiness', []),
        'competitive_selection_not_hard_cutoffs': nus_boundary.get('competitive_selection_not_hard_cutoffs', []),
        'postaward_obligations': nus_boundary.get('postaward_obligations', []),
        'release_allowed': nus_boundary.get('scholarship_eligibility_release_allowed') is True,
    }
    ml=reviews[TARGETS[1]]['policy_family_reviews']['melbourne_research_eligibility_alternatives_1c4d198']
    result[TARGETS[1]]['research_route_tree_reviewed']=ml['reviewed'] is True
    result[TARGETS[1]]['historical_2026_cycle_verified']=ml['historical_2026_cycle_reviewed'] is True
    result[TARGETS[1]]['stipend_merit_separate']=ml['stipend_merit_selection_separate'] is True
    monash=reviews['monash_graduate_scholarship']['policy_family_reviews']['monash_joint_research_home_institution_1c4d200']
    result['monash_graduate_scholarship']['joint_research_route_reviewed']=monash['reviewed'] is True
    result['monash_graduate_scholarship']['joint_research_home_institution_must_be_confirmed']=monash['joint_research_monash_home_required'] is True
    for sid in ('nus_research_scholarship','monash_graduate_scholarship'):
        result[sid]['no_invented_cutoff'] = True
        result[sid]['stage'] = 'partial_initial_scope_only'
    # Batch 219: Concrete source-demonstrated faculty/campus exceptions. These
    # do not constitute programme-complete cycle policies and MUST NOT be
    # promoted into new hard eligibility rules. Prolog remains the sole judge.
    nfac=reviews['nus_research_scholarship']['policy_family_reviews'].get('nus_faculty_programme_scope_1c4d219',{})
    mfac=reviews['monash_graduate_scholarship']['policy_family_reviews'].get('monash_faculty_campus_admission_scope_1c4d219',{})
    faculty_routes=nfac.get('faculty_routes') or []
    faculty_ok=(
        nfac.get('reviewed')=='official_page_observations_not_cycle_complete'
        and nfac.get('policy_stage')=='faculty_specific_admission_and_award_scope_NOT_university_wide_eligibility'
        and nfac.get('source_cycle_verified') is False
        and nfac.get('initial_eligibility_released') is False
        and nfac.get('global_nus_initial_rules_unchanged') is True
        and nfac.get('programme_admission_separate') is True
        and nfac.get('award_selection_separate') is True
        and isinstance(faculty_routes,list) and len(faculty_routes)==2
        and [(r.get('faculty'),r.get('programme'),r.get('official_url')) for r in faculty_routes]==[
            ('Saw Swee Hock School of Public Health','MSc by Research','https://sph.nus.edu.sg/education/grp/scholarship-financial-aid/'),
            ('Faculty of Arts and Social Sciences','Research Master and PhD','https://fass.nus.edu.sg/graduate/research/scholarships/nus-research-scholarship/')]
        and all(r.get('cycle_specific_rule_publishable') is False
                and r.get('prolog_eligibility_result')=='unknown'
                and isinstance(r.get('observation'),str) and len(r['observation'])>50
                for r in faculty_routes)
    )
    monash_scope_ok=(
        mfac.get('reviewed')=='official_page_observations_not_faculty_complete'
        and mfac.get('policy_stage')=='faculty_and_campus_specific_admission_readiness_NOT_MGS_award'
        and mfac.get('official_url')=='https://www.monash.edu/graduate-research/study/apply'
        and mfac.get('source_cycle')=='2027 application rounds shown; faculty-specific details not exhaustively verified'
        and all(mfac.get(k) is True for k in (
            'australian_campus_rounds_only','faculty_specific_supervisor_process',
            'course_entry_and_english_requirements_separate',
            'supervisor_availability_not_automatic_scholarship_eligibility_cutoff',
            'research_proposal_is_application_material_not_award_guarantee',
            'joint_and_part_time_routes_need_independent_review',
            'global_mgs_initial_rules_unchanged'))
        and mfac.get('initial_eligibility_released') is False
    )
    for sid,ok in [('nus_research_scholarship',faculty_ok),('monash_graduate_scholarship',monash_scope_ok)]:
        if not ok or reviews[sid].get('automated_eligibility_allowed') is not False or awards[sid].get('eligibility_rules'):
            raise ValueError('Research faculty programme/campus boundary review mismatch: '+sid)
        result[sid]['faculty_programme_scope_1c4d219']={
            'official_observations_consistent':True,
            'programme_cycle_eligibility_rule_complete':False,
            'must_not_generalize_to_all_faculties':True,
            'eligibility_release_allowed':False,
            'scope':nfac['policy_stage'] if sid=='nus_research_scholarship' else mfac['policy_stage'],
        }
    external=read('data/review/research_mvp_candidates_1c4d143.json')['candidates']
    syd=next(c for c in external if c['id']=='sydney_international_scholarship')
    if syd['id'] in awards or syd.get('eligibility_automation_ready') is not False:
        raise ValueError('Sydney candidate cannot be presented as a released catalog scholarship')
    # Cycle-specific source observations for the named Sydney award are NOT
    # evaluated as scholarship eligibility, and may not silently imply RTP
    # funding. Fail closed if the selected variant or 2027 source changes.
    selected = syd.get('verified_2027_rounded_facts') or {}
    cycles = selected.get('submission_deadlines_by_research_period') or []
    sydney_identity_consistent = (
        syd.get('selected_award_variant') == 'USYDIS_Stipend'
        and syd.get('verified_policy_cycle') == '2027'
        and selected.get('target_award') == 'USYDIS_Stipend'
        and selected.get('international_students') is True
        and selected.get('eligible_higher_degree_by_research') is True
        and selected.get('stipend_aud_annual_2027') == 44293
        and [c.get('submission_deadline') for c in cycles] == ['2026-09-11', '2026-12-18']
        and syd.get('award_variant_exclusions', {}).get('RTP_Stipend') == 'separate_government_award'
        and syd.get('award_variant_exclusions', {}).get('RTP_Fee_Offset') == 'separate_tuition_award'
        and syd.get('eligibility_automation_ready') is False
        and syd.get('release_status') == 'unknown'
    )
    # Keep the named 2027 Sydney applicant-stage draft source-scoped and
    # explicitly unreleased; never turn this Python audit into an eligibility
    # decision or equate a scholarship form with a student eligibility fact.
    proposed = syd.get('source_scoped_initial_applicant_policy_draft') or {}
    policy_draft_consistent = (
        proposed.get('policy_stage') == '2027_USYDIS_initial_scholarship_consideration_not_award'
        and proposed.get('source_url') == syd.get('source_url')
        and proposed.get('publication_allowed') is False
        and [x.get('key') for x in proposed.get('mandatory_source_observations', [])]
            == ['international_student', 'higher_degree_by_research', 'application_route', 'submitted_by_round_deadline']
        and proposed['mandatory_source_observations'][-1].get('reasoning_engine_required') == 'swi_prolog'
        and proposed['mandatory_source_observations'][2].get('operator') == 'OR'
    )
    # Already classified Oxford notes are not additional initial *hard rules*;
    # nevertheless they remain review notes, and the final release gate stays
    # closed until explicit signoff and Prolog/API acceptance on Mac.
    oxford_boundaries = ox['policy_family_reviews']['oxford_clarendon_release_boundaries_1c4d198']
    oxford_classified = (
        result[TARGETS[0]]['classified_remaining_notes']
        and oxford_boundaries.get('reviewed') is True
        and oxford_boundaries.get('release_claim') is False
        and result[TARGETS[0]]['exact_four_route_integrity']
    )
    result[TARGETS[0]]['review_notes_classified_as_separate_stages'] = oxford_classified
    result[TARGETS[0]]['unclassified_review_notes'] = (
        [] if oxford_classified else list(ox['unresolved_mandatory_requirements'])
    )
    result[TARGETS[0]]['release_gate_still_closed'] = (
        ox['automated_eligibility_allowed'] is False
        and awards[TARGETS[0]]['verification']['eligibility_automation_ready'] is False
    )
    if not sydney_identity_consistent or not policy_draft_consistent:
        raise ValueError('Sydney 2027 USYDIS identity/cycle evidence mismatch')
    summary={
        'initial_eligibility_releases_in_this_batch':0,
        'unresolved_review_notes':sum(v['unresolved_review_notes'] for v in result.values()),
        'blocking_eligibility_findings':sum(v['blocking_eligibility_findings'] for v in result.values()),
        'unapproved_review_signoffs':sum(len(v['missing_review_signoffs']) for v in result.values()),
        'source_content_rechecked_live':False,
    }
    return {'catalog_count':len(awards),'target_count':len(TARGETS),'targets':result,'external_sydney_candidate':{
        'id':syd['id'],
        'in_verified_catalog':False,
        'source_url':syd['source_url'],
        'official_page_variants_to_disambiguate':syd['official_page_variants_to_disambiguate'],
        'selected_award_variant':syd['selected_award_variant'],
        'verified_policy_cycle':syd['verified_policy_cycle'],
        '2027_source_observations_only':selected,
        'named_award_evidence_consistent':sydney_identity_consistent,
        'initial_applicant_policy_draft':proposed,
        'policy_draft_consistent':policy_draft_consistent,
        'source_scoped_prolog_rule_tree_prepared': _sydney_source_scope(syd) is not None,
        'swi_prolog_truth_table_requires_mac':True,
        'full_initial_eligibility_policy_verified':False,
        'ready_for_release':False,
        'unresolved':syd['unresolved'],
        'eligibility_status':'unknown',
        'funding_award_outcome':'not_evaluated',
    },'blocker_summary':summary,'no_release_performed':True}

if __name__=='__main__':
    print(json.dumps(audit(),indent=2,ensure_ascii=False))
