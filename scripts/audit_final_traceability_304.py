"""Read-only traceability audit of the final ten released initial policies.

This is a structural inventory and a gap register, not a live source audit,
not a proof of semantic completeness, and never an eligibility engine.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from backend.app.verified_catalog import final_submission_ids, get_verified_scholarships, get_verified_sources
from backend.app.source_evidence import audit_target_evidence
from backend.app.scholarship_academic_readiness import released_programme_routes, TIMING, SECONDARY_ENTRY, GRIFFITH_MIT_DEGREE

ROOT = Path(__file__).resolve().parents[1]


def leaves(nodes, path=()):
    for i,node in enumerate(nodes):
        if not isinstance(node,dict):
            continue
        here=(*path,i)
        if isinstance(node.get('rules'),list):
            yield from leaves(node['rules'],here)
        else:
            if node.get('field'):
                yield here,node
            for key in ('condition','rule'):
                child=node.get(key)
                if isinstance(child,dict):
                    yield from leaves([child],(*here,key))


def audit():
    ids=final_submission_ids()
    catalog={s['id']:s for s in get_verified_scholarships()}
    sources=get_verified_sources(); source_index={r['id']:r for r in sources}
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    frontend=(ROOT/'frontend/src/App.tsx').read_text()
    routes=released_programme_routes(sources)
    rows=[]; errors=[]
    source_ids=set(source_index)
    component_traces={
        'monash_c2001': {'component':'subject_prerequisite_component','input_fields':['academic_history[].secondary_qualification','academic_history[].ib_math_subject','academic_history[].ib_math_grade','programme_contexts[monash_c2001].secondary_entry_route','programme_contexts[monash_c2001].commencement_date'],'source_id':SECONDARY_ENTRY['monash_c2001'][1],'scope':'IB mathematics only; other qualifications not certified'},
        '5612': {'component':'academic_entry_component','input_fields':['academic_history[].degree_level','academic_history[].status'],'source_id':GRIFFITH_MIT_DEGREE[0],'scope':'completed degree only; institutional recognition and alternative routes not certified'},
    }
    # Separate additional traces; these are implementation references, not runtime certification.
    additional_traces={
        'monash_c2001': [('reviewed_english_pathways',['language_certificates[].certificate','language_certificates[].test_date','language_certificates[].retake_date','academic_history[].ib_english_subject','academic_history[].ib_english_grade','academic_history[].english_medium_full_time_years','academic_history[].institution_english_all_aspects','academic_history[].completion_date'],['src_monash_c2001_elp_20261213','src_monash_elp_general_20261213','src_ielts_osr_report_20261212'])],
        'bristol_cs_conversion': [('standard_dated_score_component',['language_certificates[].test_date','language_certificates[].retake_date','language_certificates[].test_centre'],['src_bristol_profile_e_20261213','src_ielts_osr_report_20261212'])],
    }
    additional_traces['bristol_cs_conversion'].append(('academic_entry_grade_component',['academic_history[].award_country','academic_history[].honours_classification','academic_history[].degree_level','academic_history[].status'],['src_bristol_cs_conversion_msc_2027','src_bristol_vietnam_postgrad_311']))
    additional_traces['maastricht_hdt']=[('academic_entry_component',['academic_history[].maastricht_education_route','academic_history[].field_of_study','academic_history[].award_country','academic_history[].completion_date'],['src_maastricht_hdt_admissions_20261213'])]
    for code in ('unsw_cs','unsw_mit'):
        additional_traces[code]=[('reviewed_english_pathways',['language_certificates[].test_date','language_certificates[].retake_date','language_certificates[].test_centre','academic_history[].whed_sole_english','academic_history[].completion_date'],['src_unsw_ielts_20261213','src_ielts_osr_report_20261212'])]
    for code in ('6001','5001'):
        additional_traces[code]=[('research_standard_pathways',['academic_history[].australian_aqf8_honours','academic_history[].honours_classification','academic_history[].award_country','academic_history[].gpa','academic_history[].thesis_grade','academic_history[].research_component_cp','academic_history[].research_component_fte_semesters','academic_history[].examined_independent_research'],['src_griffith_hdr_equivalence_20261213'])]
    for route in routes:
        for component,fields,refs in additional_traces.get(route['code'],[]):
            if not set(refs)<=source_ids: errors.append(f'{route["code"]}: missing source reference for {component}')
    for sid in ids:
        scholarship=catalog[sid]
        reviewed=reviews[sid]
        rules=list(leaves(scholarship.get('eligibility_rules',[])))
        audit_result=audit_target_evidence(scholarship,sources)
        if not rules or audit_result.get('evidence_status')!='ready' or scholarship.get('verification',{}).get('eligibility_automation_ready') is not True:
            errors.append(f'{sid}: initial policy evidence/release regression')
        relevant=[r for r in routes if sid in r['scholarship_ids']]
        if not relevant: errors.append(f'{sid}: no reviewed candidate programme route')
        rule_rows=[]
        for path,r in rules:
            field=r['field']; refs=r.get('source_ids',[])
            rule_rows.append({'path':list(path),'field':field,'operator':r.get('operator'),'expected':r.get('expected'),
                'source_ids':refs,'source_urls':[source_index[x]['url'] for x in refs if x in source_index],
                'evidence_excerpt':r.get('evidence_excerpt'),
                'profile_field_lexical_reference':field in frontend,
                'input_trace_status':'static_reference_only' if field in frontend else 'manual_trace_required',
                'prolog_mapping':'present_in_released_initial_tree',
                'what_if':'initial_tree_reexecuted_for_supported_profile_changes',
                'ui':'generic_eligibility_tree; browser trace not performed',
                'applicant_fact_basis':'self_reported; no document authentication required'})
        # The existing initial tree is preserved. A reviewed direct Honours
        # operand may now be resolved from the same academic record via Prolog.
        shared_fields = {"griffith_guiprs":"has_guiprs_2027_honours_2a_or_equivalent",
                         "griffith_guprs":"has_guprs_2027_first_class_honours"}
        if sid in shared_fields:
            ref = 'src_griffith_hdr_equivalence_20261213'
            if ref not in source_ids:
                errors.append(f'{sid}: missing direct Honours pathway source')
            for leaf in rule_rows:
                if leaf['field'] == shared_fields[sid]:
                    leaf['structured_input_trace'] = {
                        'input_fields':['academic_history[].degree_level','academic_history[].status',
                            'academic_history[].award_country','academic_history[].australian_aqf8_honours',
                            'academic_history[].honours_classification'],
                        'source_id':ref,'resolver':'direct_griffith_honours_fact',
                        'scope':'direct completed Australian Bachelor Honours only; positive evidence from SWI-Prolog; contradictory declaration is unknown',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        if sid == 'griffith_international_academic_merit':
            registry=json.loads((ROOT/'data/verified/gpa_reference_rules.json').read_text())
            reference=next(r for r in registry if r['scholarship_id']==sid)
            for leaf in rule_rows:
                if leaf['field']=='gpa':
                    leaf['official_threshold_reference']={
                        'source_url':reference['source_url'],'source_page':10,
                        'academic_cycle':reference['academic_cycle'],'original_scales':[4,10,100],
                        'input_fields':['gpa','gpa_scale','gpa_minimum_passing_grade','gpa_qualification_type','griffith_commencement_intake'],
                        'scope':'Published tertiary minimum equivalence, not a GPA conversion formula; SWI-Prolog compares original score against matched threshold; missing matching row stays unknown.',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        if sid == 'maastricht_nl_high_potential_scholarship':
            for leaf in rule_rows:
                if leaf['field']=='maastricht_2027_programme':
                    leaf['structured_input_trace']={'input_fields':['institutional_claims.maastricht_2027.maastricht_2027_programme'],
                        'resolver':'maastricht_programme_fact','scope':'Same scoped selection in eligibility, academic readiness and What-if; conflicts remain unknown',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        review_rows=[]
        for req in reviewed.get('requirements',[]):
            if not isinstance(req,dict): continue
            matches=[list(path) for path,r in rules if req.get('field') and all(req.get(k)==r.get(k) for k in ('field','operator','expected'))]
            review_rows.append({'id':req.get('id'),'kind':req.get('kind'),'field':req.get('field'),'source_ids':req.get('source_ids',[]),'matching_initial_leaf_paths':matches,
              'trace_status':'exact_leaf_match' if matches else 'manual_mapping_review_required'})
        funding=scholarship.get('funding_details') or {}
        funding_sources=funding.get('source_ids') or []
        if not funding_sources or not set(funding_sources)<=source_ids: errors.append(f'{sid}: missing registered funding evidence')
        funding_trace={'review_status':funding.get('review_status'),'policy_scope':funding.get('policy_scope'),
                       'source_ids':funding_sources,'source_urls':[source_index[x]['url'] for x in funding_sources if x in source_index],
                       'covered_catalog_components':[k for k in ('tuition','stipend','fixed_award','award_options','other_components','award_duration','living_support') if k in funding],
                       'published_tuition_routes':[r['code'] for r in relevant if r.get('tuition_reference')],
                       'funding_exhaustively_verified':False,'applicant_document_verification_required':False}
        if sid in ('unsw_international_student_award','unsw_international_scientia_coursework'):
            ref='src_unsw_isa_funding_faq_2026_310'
            if ref not in source_ids: errors.append(f'{sid}: missing UNSW residual tuition source')
            funding_trace['combination_rule']={'source_id':ref,'scope':'2027 matched cohort ISA + partial AUD 20,000 Scientia; 20% remaining tuition, no full tuition combination; explicit programme comparison scenario','trace_status':'implemented_financial_scenario_only'}
        if sid=='griffith_guprs': funding_trace['published_scenario']='2027 full-time annual AUD 38,500 living only'
        if sid in ('griffith_guprs','griffith_guiprs'):
            funding_trace['standard_concurrent_awards']={'source_id':'src_griffith_guiprs','scope':'Explicit 2027 standard separate awards scenario in financial planner and programme comparison; NOT packaged independent sponsorship; no award decision'}
        if sid=='maastricht_nl_high_potential_scholarship': funding_trace['published_scenario']='2027/28 annual tuition plus 12 covered months at EUR 1,550/month; insurance and other benefits not inferred'
        rows.append({'funding_trace':funding_trace,'id':sid,'cycle':scholarship.get('application_cycle'),'official_url':scholarship.get('official_scholarship_url'),
          'initial_evidence_status':audit_result.get('evidence_status'),'initial_rule_leaves':rule_rows,'requirement_review_trace':review_rows,
          'candidate_routes':[{**r,'standard_timing_supported':r['code'] in TIMING,'full_admission_verified':False, 'batch309_traces':[{'component':c,'input_fields':f,'source_ids':refs,'source_registered':set(refs)<=source_ids,'trace_status':'implementation_present_runtime_browser_not_certified'} for c,f,refs in additional_traces.get(r['code'],[])], 'additional_component_trace': ({**component_traces[r['code']], 'source_registered':component_traces[r['code']]['source_id'] in source_ids,'trace_status':'implementation_present_runtime_browser_not_certified'} if r['code'] in component_traces else None)} for r in relevant],
          'gaps':[{'criterion':'complete_admission','status':'not_integrated','reason':'Reviewed components do not establish all programme entry routes'},
                  {'criterion':'admission-linked award declarations','status':'manual_review','reason':'Institutional offer/entry confirmations are separate from partial component results'},
                  {'criterion':'funding','status':'manual_review','reason':'Published fee references integrated for scoped routes where available; no exhaustive live funding verification or full cost coverage certified'},
                  {'criterion':'english_evidence','status':'missing_evidence_or_rule','reason':'Other accepted routes, exceptions and format still need per-programme review'}]})
    return {'scope':'final_10_released_initial_scholarship_policies_only','scholarship_ids':ids,'rows':rows,'structural_errors':errors,
            'source_content_live_revalidated':False,'runtime_prolog_acceptance_performed':False,'browser_trace_performed':False,
            'applicant_document_verification_required':False,
            'policy_evidence_required':True,
            'scope_exclusions':['Professor/Lab matching','visa','reference-only scholarships','applicant document authentication'],'full_coverage_certified':False}


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default='reports/FINAL_TRACEABILITY_304.json'); a=parser.parse_args()
    report=audit(); path=Path(a.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(f'{len(report["rows"])} released policies; {sum(len(r["initial_rule_leaves"]) for r in report["rows"])} initial leaves; {len(report["structural_errors"])} structural errors. Full coverage NOT certified: {path}')
    if report['structural_errors']: raise SystemExit(1)

if __name__=='__main__': main()
