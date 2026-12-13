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
from backend.app.fact_identity import same_json_fact
from backend.app.scholarship_gpa_reference import _verified_rules, GRIFFITH_MERIT_GPA_AWARD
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


def policy_shape(node):
    """Preserve all rule operands, scope and grouping; remove review-only metadata."""
    if not isinstance(node, dict):
        return node
    metadata = {'id', 'kind', 'family', 'evidence_locator', 'verified'}
    return {k: ([policy_shape(v) for v in value] if k == 'rules' and isinstance(value, list)
                else policy_shape(value) if k in ('condition', 'rule') else value)
            for k, value in node.items() if k not in metadata}



def review_signoff_trace(scholarship, review, source_ids):
    """Verify the recorded review, not the content of external websites.

    Every mandatory finding must link to a real reviewed node and its
    owned source. This complements the exact tree comparison below. It
    never promotes an unresolved or reference-only policy to release.
    """
    issues = []
    flags = ('mandatory_requirements_exhaustive', 'exceptions_reviewed',
             'programme_routes_reviewed', 'cycle_evidence_reviewed',
             'automated_eligibility_allowed')
    for flag in flags:
        if review.get(flag) is not True:
            issues.append(f'missing review gate: {flag}')
    if review.get('unresolved_mandatory_requirements') != []:
        issues.append('mandatory review items are unresolved or missing')
    for key in ('reviewer_signoff', 'application_cycle'):
        value = review.get(key)
        if not isinstance(value, str) or not value.strip():
            issues.append(f'missing {key}')

    def walk(value):
        if isinstance(value, list):
            for item in value:
                yield from walk(item)
        elif isinstance(value, dict):
            yield value
            for key in ('rules', 'rule', 'condition'):
                yield from walk(value.get(key))

    nodes = {}
    for node in walk(review.get('requirements')):
        node_id = node.get('id')
        if node.get('field') and (node.get('kind') != 'mandatory'
                                  or node.get('evidence_reviewed') is not True
                                  or not isinstance(node_id, str) or not node_id.strip()):
            issues.append('atomic review lacks mandatory classification, reviewed evidence or identity')
        if isinstance(node_id, str) and node_id.strip():
            if node_id in nodes:
                issues.append(f'duplicate review node id: {node_id}')
            nodes[node_id] = node
    findings = review.get('research_findings', [])
    if not isinstance(findings, list):
        issues.append('invalid research findings collection')
        findings = []
    owned = set(scholarship.get('source_ids') or []) & source_ids
    traces = []
    for finding in findings:
        if not isinstance(finding, dict):
            issues.append('invalid research finding')
            continue
        if finding.get('kind') != 'mandatory':
            continue
        mapped = finding.get('mapped_requirement_ids') or [finding.get('requirement_id')]
        refs = finding.get('source_ids')
        valid_mapping = (isinstance(mapped, list) and bool(mapped)
                         and all(isinstance(i, str) and i in nodes for i in mapped))
        valid_refs = (isinstance(refs, list) and bool(refs)
                      and all(isinstance(ref, str) and ref in owned for ref in refs))
        mapped_sources = set()
        if valid_mapping:
            for node_id in mapped:
                for node in walk(nodes[node_id]):
                    mapped_sources.update(node.get('source_ids') or [])
        valid = (finding.get('mapping_status') == 'mapped_to_reviewed_rule'
                 and valid_mapping and valid_refs and set(refs) <= mapped_sources)
        if not valid:
            issues.append(f'unresolved mandatory finding mapping: {finding.get("key") or finding.get("requirement_id")}')
        traces.append({'finding_key': finding.get('key') or finding.get('requirement_id'),
                       'mapped_requirement_ids': mapped, 'source_ids': refs,
                       'linked_to_reviewed_tree': valid})
    return {'reviewed_cycle': review.get('application_cycle'),
            'review_gates': {flag: review.get(flag) is True for flag in flags},
            'mandatory_findings': traces, 'issues': issues,
            'recorded_initial_review_complete': not issues,
            'independent_live_policy_coverage_certified': False}

def audit():
    ids=final_submission_ids()
    catalog={s['id']:s for s in get_verified_scholarships()}
    sources=get_verified_sources(); source_index={r['id']:r for r in sources}
    reviews=json.loads((ROOT/'reports/requirement_reviews.json').read_text())
    frontend=(ROOT/'frontend/src/App.tsx').read_text()
    routes=released_programme_routes(sources)
    rows=[]; errors=[]
    source_ids=set(source_index)
    released_ids = {sid for sid, row in catalog.items() if (row.get('verification') or {}).get('eligibility_automation_ready') is True}
    if released_ids != set(ids): errors.append('Catalog release IDs differ from the exact final ten')
    if len(source_ids)!=len(sources): errors.append('Duplicate source IDs in traceability registry')
    try:
        gpa_references=_verified_rules(catalog)
    except ValueError as exc:
        errors.append(f'GPA reference registry: {exc}')
        gpa_references={}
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
        review_trace=review_signoff_trace(scholarship, reviewed, source_ids)
        errors.extend(f'{sid}: {issue}' for issue in review_trace['issues'])
        policy=scholarship.get('eligibility_rules',[])
        reviewed_policy=reviewed.get('requirements',[])
        rules=list(leaves(policy))
        review_leaves=list(leaves(reviewed_policy))
        tree_matches=same_json_fact([policy_shape(r) for r in policy], [policy_shape(r) for r in reviewed_policy])
        if not tree_matches:
            errors.append(f'{sid}: reviewed and released tree differ in grouping, scope, operands or evidence')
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
        shared_fields = {"griffith_guiprs":{"has_guiprs_2027_honours_2a_or_equivalent"},
                         "griffith_guprs":{"has_guprs_2027_first_class_honours", "has_guprs_2027_significant_research_masters"}}
        if sid in shared_fields:
            ref = 'src_griffith_hdr_equivalence_20261213'
            if ref not in source_ids:
                errors.append(f'{sid}: missing direct Honours pathway source')
            for leaf in rule_rows:
                if leaf['field'] in shared_fields[sid]:
                    honours = leaf['field'] != 'has_guprs_2027_significant_research_masters'
                    masters = leaf['field'] != 'has_guprs_2027_first_class_honours'
                    leaf['structured_input_trace'] = {
                        'input_fields':['academic_history[].degree_level','academic_history[].status','academic_history[].award_country']
                            + (['academic_history[].australian_aqf8_honours','academic_history[].honours_classification'] if honours else [])
                            + (['academic_history[].institution','academic_history[].gpa','academic_history[].gpa_scale',
                                'academic_history[].thesis_grade','academic_history[].thesis_grade_scale','academic_history[].research_component_cp',
                                'academic_history[].research_component_fte_semesters','academic_history[].examined_independent_research'] if masters else []),
                        'source_id':ref,
                        'resolver':'direct_griffith_honours_fact' if not masters else 'griffith_master_qualification_fact' if not honours else 'direct_griffith_honours_fact OR griffith_master_qualification_fact',
                        'scope':'Positive SWI-Prolog proof of reviewed Australian Honours and/or native Griffith Master standard route, as applicable to this exact clause; no institutional decision inferred; contradictory declaration is unknown',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        if sid == GRIFFITH_MERIT_GPA_AWARD:
            refs=[r for r in gpa_references.get(sid,[]) if r.get('method')=='official_threshold_equivalence']
            if len(refs)!=1:
                errors.append(f'{sid}: missing or ambiguous reviewed GPA threshold reference')
            for leaf in rule_rows:
                if leaf['field']=='gpa' and len(refs)==1:
                    reference=refs[0]
                    leaf['official_threshold_reference']={
                        'source_id':reference['source_id'],'source_url':reference['source_url'],'source_page':10,
                        'academic_cycle':reference['academic_cycle'],'original_scales':[4,10,100],
                        'input_fields':['gpa','gpa_scale','gpa_minimum_passing_grade','gpa_qualification_type','griffith_commencement_intake'],
                        'scope':'Published minimum equivalence for recognised completed Bachelor or higher or at least one year full-time recognised graded tertiary study; SWI-Prolog compares original score against the matched threshold. No GPA conversion formula; missing matching row or unreviewed intake stays unknown.',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        if sid == 'maastricht_nl_high_potential_scholarship':
            for leaf in rule_rows:
                if leaf['field']=='is_maastricht_2027_35_or_younger_on_sept_1':
                    leaf['structured_input_trace']={'input_fields':['institutional_claims.maastricht_2027.date_of_birth'],
                        'resolver':'maastricht_age_fact','scope':'Declared birth date, existing 1 September 2027 age policy, Prolog date ordinal comparison; legacy conflicting boolean remains unknown',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
                if leaf['field']=='maastricht_2027_programme':
                    leaf['structured_input_trace']={'input_fields':['institutional_claims.maastricht_2027.maastricht_2027_programme'],
                        'resolver':'maastricht_programme_fact','scope':'Same scoped selection in eligibility, academic readiness and What-if; conflicts remain unknown',
                        'trace_status':'implementation_present_runtime_browser_not_certified'}
        review_rows=[]
        for review_path, req in review_leaves:
            matches=[list(path) for path,r in rules if path == review_path and same_json_fact(policy_shape(req), policy_shape(r))]
            review_rows.append({'id':req.get('id'),'kind':req.get('kind'),'field':req.get('field'),'source_ids':req.get('source_ids',[]),'review_path':list(review_path),'matching_initial_leaf_paths':matches,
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
          'initial_evidence_status':audit_result.get('evidence_status'),'initial_rule_leaves':rule_rows,'requirement_review_trace':review_rows,'review_tree_structure_matches':tree_matches,'recorded_review_signoff':review_trace,
          'candidate_routes':[{**r,'standard_timing_supported':r['code'] in TIMING,'full_admission_verified':False, 'batch309_traces':[{'component':c,'input_fields':f,'source_ids':refs,'source_registered':set(refs)<=source_ids,'trace_status':'implementation_present_runtime_browser_not_certified'} for c,f,refs in additional_traces.get(r['code'],[])], 'additional_component_trace': ({**component_traces[r['code']], 'source_registered':component_traces[r['code']]['source_id'] in source_ids,'trace_status':'implementation_present_runtime_browser_not_certified'} if r['code'] in component_traces else None)} for r in relevant],
          'gaps':[{'criterion':'complete_admission','status':'not_integrated','reason':'Reviewed components do not establish all programme entry routes'},
                  {'criterion':'admission-linked award declarations','status':'manual_review','reason':'Institutional offer/entry confirmations are separate from partial component results'},
                  {'criterion':'funding','status':'manual_review','reason':'Published fee references integrated for scoped routes where available; no exhaustive live funding verification or full cost coverage certified'},
                  {'criterion':'english_evidence','status':'missing_evidence_or_rule','reason':'Other accepted routes, exceptions and format still need per-programme review'}]})
    return {'scope':'final_10_released_initial_scholarship_policies_only','scholarship_ids':ids,'rows':rows,'structural_errors':errors,
            'source_content_live_revalidated':False,'runtime_prolog_acceptance_performed':False,'browser_trace_performed':False,
            'applicant_document_verification_required':False,
            'policy_evidence_required':True,
            'recorded_initial_review_trace_complete':not errors and len(rows)==10,
            'mandatory_findings_linked_count':sum(len(row['recorded_review_signoff']['mandatory_findings']) for row in rows),
            'scope_exclusions':['Professor/Lab matching','visa','reference-only scholarships','applicant document authentication'],'full_coverage_certified':False}


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--output',default='reports/FINAL_TRACEABILITY_304.json'); a=parser.parse_args()
    report=audit(); path=Path(a.output); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(f'{len(report["rows"])} released policies; {sum(len(r["initial_rule_leaves"]) for r in report["rows"])} initial leaves; {len(report["structural_errors"])} structural errors. Full coverage NOT certified: {path}')
    if report['structural_errors']: raise SystemExit(1)

if __name__=='__main__': main()
