"""MVP review workload only; never infer eligibility or change scholarship flags."""
from __future__ import annotations
import json
import argparse
from pathlib import Path
from scripts.audit_eligibility_readiness import inventory
from backend.app.verified_catalog import get_mvp_scope, get_verified_scholarships
ROOT = Path(__file__).resolve().parents[1]

def summarize():
    inventory_result = inventory()
    scope = get_mvp_scope()
    rows = {row["id"]: row for row in inventory_result["rows"]}
    reviews = json.loads((ROOT / "reports" / "requirement_reviews.json").read_text(encoding="utf-8"))
    scholarships = {scholarship["id"]: scholarship for scholarship in get_verified_scholarships()}
    release_flags = ("mandatory_requirements_exhaustive", "exceptions_reviewed", "programme_routes_reviewed", "cycle_evidence_reviewed", "automated_eligibility_allowed")

    def review_row(scholarship_id):
        row = rows[scholarship_id]
        review = reviews[scholarship_id]
        catalogue = scholarships[scholarship_id]
        missing = [flag for flag in release_flags if review.get(flag) is not True]
        unresolved = review.get("unresolved_mandatory_requirements") or []
        return {
            "id": scholarship_id,
            "staged_atoms": row["staged_atomic_leaf_count"],
            "findings": len(row["pending_mandatory_findings"]),
            "review_actions": row["review_action_count"],
            "remaining_release_gates": missing,
            "approved_release_checks": [flag for flag in release_flags if review.get(flag) is True],
            "unresolved_review_items": len(unresolved),
            "applicant_evidence_notes": len(review.get("applicant_evidence_notes") or []),
            "cycle_evidence_notes": len(review.get("cycle_evidence_notes") or []),
            "decision_support_notes": len(review.get("decision_support_notes") or []),
            "competitive_selection_separate": bool(catalogue.get("competitive_selection_review")),
            "zero_findings_is_not_release": len(row["pending_mandatory_findings"]) == 0 and bool(missing),
            "published_cycle_unverified_intakes": (review.get("policy_family_reviews", {}).get("official_cycle_schedule", {}).get("unverified_intakes", [])),
            "initial_public_policy_audited": bool(review.get("policy_family_reviews", {}).get("initial_public_eligibility_completeness", {}).get("reviewed", False)),
        }

    target_ids = scope.get("completion_target_15", {}).get("ids", [])
    if (not isinstance(target_ids, list) or len(target_ids) != 15
            or len(set(target_ids)) != 15
            or not set(target_ids).issubset(set(scholarships))):
        raise ValueError("15-scholarship completion target must be unique and catalog/candidate-backed")
    active = scope.get(scope.get("active_mvp_target_key", "completion_target_15"), {})
    active_ids = active.get("ids", [])
    review_candidates_path = ROOT / "data" / "review" / "research_mvp_candidates_1c4d143.json"
    review_candidates = json.loads(review_candidates_path.read_text(encoding="utf-8"))["candidates"] if review_candidates_path.exists() else []
    candidate_ids = {row["id"] for row in review_candidates}
    if active_ids:
        assert len(active_ids) == len(set(active_ids)) == 15
        assert not (set(active_ids) - set(scholarships))
        assert sum(map(len, active.get("groups", {}).values())) == 15
        assert set().union(*map(set, active["groups"].values())) == set(active_ids)
    result = {
        "completion_target_15": target_ids,
        "completion_target_17": scope.get("completion_target_17", {}).get("ids", []),
        "active_mvp_ids": active_ids,
        "active_mvp_groups": active.get("groups", {}),
        "active_mvp_existing_catalog_only": set(active_ids).issubset(set(scholarships)),
        "unreleased_external_candidates": sorted(candidate_ids),
        "scope": "MVP_CATALOG_REVIEW_ONLY_NOT_PROLOG_VERDICT",
        "full_catalog_count": inventory_result["scholarships"],
        "full_catalog_pending_findings": inventory_result["pending_mandatory_finding_count"],
        "full_catalog_staged_atoms": inventory_result["staged_atomic_leaf_count"],
        "groups": {},
        "prolog_authority_unchanged": True,
        "release_claim": "Source-reviewed initial applicant eligibility only; competitive award selection not determined",
    }
    for group, ids in (("primary",scope["primary_ids"]), ("reserve",scope["reserve_ids"]), ("archived",scope["archived_ids"])):
        selected = [rows[i] for i in ids]
        result["groups"][group] = {
            "count": len(ids), "ids": ids,
            "pending_eligibility_findings": sum(len(row["pending_mandatory_findings"]) for row in selected),
            "staged_atomic_rules": sum(row["staged_atomic_leaf_count"] for row in selected),
            "fully_verified": sum(row["candidate_for_human_release_review"] for row in selected),
            "approved_release_checks": sum(sum(1 for f in release_flags if reviews[i].get(f) is True) for i in ids),
            "published_initial_policy_audits": sum(bool(reviews[i].get("policy_family_reviews", {}).get("initial_public_eligibility_completeness", {}).get("reviewed", False)) for i in ids),
            "per_scholarship": [review_row(i) for i in ids],
        }
    assert sum(result["groups"][g]["count"] for g in result["groups"]) == result["full_catalog_count"]
    assert sum(result["groups"][g]["pending_eligibility_findings"] for g in result["groups"]) == result["full_catalog_pending_findings"]
    return result

if __name__ == "__main__":
    result = summarize()
    parser = argparse.ArgumentParser(description="Readiness summary; no output file by default")
    parser.add_argument("--write-report", action="store_true", help="Explicitly write the existing JSON report")
    parser.add_argument("--release-blockers", action="store_true",
                        help="Print source-review blockers for MVP scholarships without opening any release gate")
    parser.add_argument("--roadmap", action="store_true", help="Print concise current MVP roadmap; never imply eligibility release")
    parser.add_argument("--policy-matrix", action="store_true", help="Show every staged source-linked criterion for the highest-priority MVP scholarships; never claim source text is independently verified")
    parser.add_argument("--prolog-smoke", action="store_true", help="Run Prolog profiles for Monash, two Griffith awards and UNSW ISA citizenship; fail if statuses disagree")
    parser.add_argument("--top", type=int, default=8,
                        help="Number of primary scholarship blocker summaries to print (default 8)")
    args = parser.parse_args()
    if args.write_report:
        path = ROOT / "reports" / "MVP_SCOPE_READINESS_1C4D99.json"
        path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    for name, g in result["groups"].items():
        print(f"{name}: {g['count']} scholarships, {g['staged_atomic_rules']} staged atoms, {g['pending_eligibility_findings']} findings")
    print(f"Full catalog remains {result['full_catalog_count']}; initial eligibility released for {result['groups']['primary']['fully_verified']} primary scholarships; no award guarantees")
    if result["active_mvp_ids"]:
        print("ACTIVE 15-scholarship Research MVP: 4 Bachelor + 4 Coursework + 7 Research; " + str(result["groups"]["primary"]["fully_verified"]) + " initial releases; all 15 already in verified catalog")
        print("External source candidates (not included in the 54-record verified catalog): " + ", ".join(result["unreleased_external_candidates"]))
        print("Published initial eligibility releases: " + str(result["groups"]["primary"]["fully_verified"]) + "/15; no guaranteed awards")
        # The Oxford four-course release is explicitly distinct from the
        # 10 existing catalog-wide published policies; do not double-count.
        from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info
        oxford_scope = released_oxford_initial_policy_info()
        from backend.app.nus_bounded_initial_release import bounded_nus_scope_info
        nus_research = bounded_nus_scope_info('nus_research_scholarship')
        nus_asean = bounded_nus_scope_info('nus_asean_research_scholarship')
        from backend.app.research_it_2027_initial_release import POLICIES as RESEARCH_POLICIES, bounded_research_it_scope_info
        research_scopes = [bounded_research_it_scope_info(sid) for sid in RESEARCH_POLICIES]
        assert all(row['catalog_wide_release'] is False for row in (oxford_scope, nus_research, nus_asean, *research_scopes))
        print("Published BOUNDED initial prerequisite screens: " + str(result["groups"]["primary"]["fully_verified"] + 5) + "/15 = "
              + str(result["groups"]["primary"]["fully_verified"]) + " catalog-wide + Oxford 4-course + 2 NUS Computing 2026/27 + "
              + "2 Australian IT PhD 2027 subset-only. NOT full award eligibility, admission or funding entitlement.")
        from scripts.audit_mvp_release_1c4d235 import audit as audit_release
        release_summary = audit_release()
        if not release_summary["valid"]:
            raise RuntimeError("MVP scholarship release integrity failed")
        print("STILL NOT CATALOG-WIDE RELEASED: " + str(release_summary["not_catalog_released_mvp_count"])
              + "/15 (" + ", ".join(release_summary["not_catalog_released_mvp_ids"]) + ").")
    print("Active focused 15-scholarship queue (not an eligibility release):")
    by_id = {r["id"]: r for r in result["groups"]["primary"]["per_scholarship"]}
    for index, sid in enumerate(result["completion_target_15"], 1):
        if sid in by_id:
            row = by_id[sid]
            suffix = " [four-course 2027/28 bounded initial policy RELEASED; catalog-wide still blocked]" if sid == "oxford_clarendon_scholarship" else ""
            print(f"  {index:02d}. {sid}: {row['staged_atoms']} staged, {row['findings']} findings, {len(row['remaining_release_gates'])} release gates open{suffix}")
        else:
            scope = ""
            if sid in ('nus_research_scholarship','nus_asean_research_scholarship'):
                scope = " [NUS Computing PhD 2026/27 bounded initial ACADEMIC scope; catalog-wide NOT released]"
            elif sid in ('monash_graduate_scholarship','melbourne_graduate_research_2026_review'):
                scope = " [2027 IT PhD bounded initial PREREQUISITE subset only; catalog-wide NOT released]"
            print(f"  {index:02d}. {sid}: retained outside primary review queue; catalog-wide NOT released{scope}")
    print("Verified policy review checks in historical primary-25 catalog: " + str(result["groups"]["primary"]["approved_release_checks"]) + " / " + str(5 * result["groups"]["primary"]["count"]) + " (not an eligibility verdict)")
    print("Separately audited published initial-applicant policies: " + str(result["groups"]["primary"]["published_initial_policy_audits"]) + " (NOT released eligibility)")
    misleading_zero_count = sum(row["zero_findings_is_not_release"] for row in result["groups"]["primary"]["per_scholarship"])
    print(f"Important: {misleading_zero_count} primary scholarships have zero mapped findings but still fail release review gates")
    print("Primary scholarships ranked by remaining evidence findings:")
    for row in sorted(result["groups"]["primary"]["per_scholarship"], key=lambda x: (x["findings"], -x["staged_atoms"], x["id"])):
        print(f"  {row['id']}: {row['staged_atoms']} staged, {row['findings']} findings, {len(row['remaining_release_gates'])} missing release checks, {row['unresolved_review_items']} unresolved notes")

    if args.roadmap:
        primary = result["groups"]["primary"]
        print("\nSCHOLARPATH DSS ROADMAP — VERIFIED CURRENT STATE")
        print("Done: SWI-Prolog rule engine + explanation and staged review integration; 54-catalog preserved; 25 primary, 5 reserve, 24 historical/archived.")
        print("Done: staged atomic source/adapter coverage: " + str(result["full_catalog_staged_atoms"]) + " atoms (this does not prove policy completeness).")
        print("Active focus: " + str(len(result["active_mvp_ids"])) + " scholarships (" + str(primary["fully_verified"]) + " released initial eligibility; remaining records remain staged until independently released).")
        print("Initial published eligibility audits: " + str(primary["published_initial_policy_audits"]) + "; separate from release gates and scholarship awards.")
        print("Verified policy checks: " + str(primary["approved_release_checks"]) + "/" + str(5 * primary["count"]) + "; released primary scholarships: " + str(primary["fully_verified"]) + "/" + str(primary["count"]) + ".")
        print("Next P0: verify source-specific mandatory criteria and exceptions, then release only fully audited scholarships; historical expired cycles allowed.")
        print("Next P1: confirm end-to-end Prolog statuses (satisfied/violated/unknown), follow-ups, and explanation on Mac with SWI-Prolog.")
        print("Next P2: verify eligibility-first frontend flow (profile, 15 results, explanation, follow-up and what-if). Existing finance/ranking engines remain separate from eligibility.")
        print("Out of scope: visa, speculative admission thresholds, RAG, expanded university administration, new financial/ranking features.")
        for sid in ('monash_international_merit_undergraduate','griffith_vice_chancellor_international','unsw_international_student_award','griffith_international_academic_merit','unsw_international_scientia_coursework'):
            row=next(r for r in primary['per_scholarship'] if r['id']==sid)
            print("  " + sid + ": " + str(len(row['approved_release_checks'])) + "/5 checks; remaining=" + ', '.join(row['remaining_release_gates']))
            if row["initial_public_policy_audited"]:
                print("    Public initial policy evidence audit complete; initial eligibility may be released if all five gates pass; award selection is always separate")
            if row['published_cycle_unverified_intakes']:
                print("    Missing official schedule evidence: " + ', '.join(row['published_cycle_unverified_intakes']))

    if args.prolog_smoke:
        import shutil
        if shutil.which("swipl") is None:
            parser.error("SWI-Prolog executable 'swipl' is required for --prolog-smoke")
        from backend.app.verified_partial_preview import preview_staged_requirements
        catalog = json.loads((ROOT / "data" / "verified" / "scholarships.json").read_text(encoding="utf-8"))
        source_list = json.loads((ROOT / "data" / "verified" / "sources.json").read_text(encoding="utf-8"))
        reviews = json.loads((ROOT / "reports" / "requirement_reviews.json").read_text(encoding="utf-8"))
        from backend.app.profile_evaluator import MONASH_MERIT_FIELDS
        negative = {"is_monash_merit_current_student", "is_monash_merit_australian_year12_student",
                    "is_monash_merit_md_commencing", "is_monash_merit_pathway_programme",
                    "is_monash_merit_transfer_applicant", "is_monash_merit_full_time_long_term_staff"}
        merit_claims = {field: field not in negative for field in MONASH_MERIT_FIELDS}
        merit_base = {"degree_level": "bachelor", "is_full_time_study": True,
                      "institutional_claims": {"monash_merit": merit_claims}}
        griffith_base = {
            "nationality": "Vietnam", "degree_level": "bachelor", "gpa": 6.5,
            "gpa_scale": "7.0", "is_full_time_study": True,
            "is_international_fee_paying": True,
            "meets_programme_entry_requirements": True,
            "is_griffith_excluded_programme": False,
            "has_programme_offer_by_deadline": True,
            "griffith_commencement_intake": "2027-T1",
            "is_new_commencing_student": True,
            "institutional_claims": {"griffith": {"has_griffith_vc_au_nz_citizenship": False}},
        }
        def merit_variant(**updates):
            return {**merit_base, "institutional_claims": {
                "monash_merit": {**merit_claims, **updates}}}
        def griffith_variant(**updates):
            return {**griffith_base, **updates}
        griffith_merit_base = {
            "nationality": "Vietnam", "degree_level": "bachelor",
            "gpa": 4.8, "gpa_scale": "7.0",
            "is_full_time_study": True, "is_international_fee_paying": True,
            "meets_programme_entry_requirements": True,
            "griffith_commencement_intake": "2027-T1",
            "institutional_claims": {"griffith": {
                "griffith_international_academic_merit": False,
            }},
        }
        def griffith_merit_variant(**updates):
            return {**griffith_merit_base, **updates}
        unsw_base = {
            "nationality": "Vietnam", "degree_level": "bachelor",
            "is_full_time_study": True,
            "institutional_claims": {"unsw": {
                "is_unsw_international_student": True,
                "is_unsw_isa_eligible_2026_2027_start": True,
                "is_unsw_isa_new_eligible_study_route": True,
                "is_unsw_isa_not_current_student": True,
                "has_unsw_isa_tuition_payable_to_unsw": True,
                "has_unsw_isa_qualifying_admission_offer": True,
                "has_unsw_isa_personal_statement_within_500_words": True,
            }},
        }
        def unsw_variant(**updates):
            return {**unsw_base, "institutional_claims": {
                "unsw": {**unsw_base["institutional_claims"]["unsw"], **updates}}}
        scientia_base = {
            "degree_level": "bachelor", "nationality": "Vietnam",
            "is_full_time_study": True,
            "institutional_claims": {"unsw": {
                "is_unsw_international_student": True,
                "is_unsw_scientia_term1_2027_eligible_route": True,
                "has_unsw_scientia_offer_by_2026_10_30": True,
                "is_unsw_scientia_pending_year12_or_uac_applicant": False,
            }},
        }
        def scientia_variant(**updates):
            return {**scientia_base, "institutional_claims": {
                "unsw": {**scientia_base["institutional_claims"]["unsw"], **updates}}}
        deakin_base = {
            "degree_level": "bachelor", "nationality": "Vietnam",
            "gpa": 75, "gpa_scale": "100",
            "institutional_claims": {"deakin_excellence": {
                "is_deakin_excellence_new_international_student": True,
                "meets_deakin_excellence_programme_entry_requirements": True,
                "is_deakin_excellence_health_quota_programme": False,
                "is_deakin_excellence_resident_in_home_country": None,
            }},
        }
        def deakin_variant(**updates):
            return {**deakin_base, **updates}
        def deakin_home_variant(home, **updates):
            base = deakin_variant(**updates)
            return {**base, "institutional_claims": {"deakin_excellence": {
                **deakin_base["institutional_claims"]["deakin_excellence"],
                "is_deakin_excellence_resident_in_home_country": home,
            }}}
        scenarios = [
            ("deakin_international_excellence", "vietnam_bachelor_75_percent", deakin_variant(), "satisfied"),
            ("deakin_international_excellence", "vietnam_bachelor_below_threshold", deakin_variant(gpa=74), "violated"),
            ("deakin_international_excellence", "vietnam_bachelor_incompatible_scale", deakin_variant(gpa=3.8, gpa_scale="4.0"), "unknown"),
            ("deakin_international_excellence", "india_postgrad_75_home_resident", deakin_home_variant(True, nationality="India", degree_level="master_coursework"), "satisfied"),
            ("deakin_international_excellence", "india_postgrad_75_not_home_resident", deakin_home_variant(False, nationality="India", degree_level="master_coursework"), "violated"),
            ("unsw_international_scientia_coursework", "known_term1_2027", scientia_variant(), "satisfied"),
            ("unsw_international_scientia_coursework", "not_international", scientia_variant(is_unsw_international_student=False), "violated"),
            ("unsw_international_scientia_coursework", "missing_offer_and_pending_route", scientia_variant(has_unsw_scientia_offer_by_2026_10_30=None, is_unsw_scientia_pending_year12_or_uac_applicant=None), "unknown"),
            ("unsw_international_scientia_coursework", "pending_year12_alternative", scientia_variant(has_unsw_scientia_offer_by_2026_10_30=False, is_unsw_scientia_pending_year12_or_uac_applicant=True), "satisfied"),
            ("monash_international_merit_undergraduate", "all_known_staged", merit_variant(), "satisfied"),
            ("monash_international_merit_undergraduate", "excluded_current_student", merit_variant(is_monash_merit_current_student=True), "violated"),
            ("monash_international_merit_undergraduate", "missing_offer", merit_variant(has_monash_merit_unconditional_offer=None), "unknown"),
            ("griffith_vice_chancellor_international", "all_known_staged", griffith_variant(), "satisfied"),
            ("griffith_vice_chancellor_international", "excluded_nationality", griffith_variant(nationality="Australia"), "violated"),
            ("griffith_vice_chancellor_international", "missing_nationality_declaration",
             {**griffith_base, "institutional_claims": {"griffith": {}}}, "unknown"),
            ("griffith_international_academic_merit", "all_known_coursework", griffith_merit_variant(), "satisfied"),
            ("griffith_international_academic_merit", "excluded_australian_citizenship", griffith_merit_variant(nationality="Australia"), "violated"),
            ("griffith_international_academic_merit", "missing_gpa_scale", griffith_merit_variant(gpa_scale=None), "unknown"),
            ("unsw_international_student_award", "all_known_coursework", unsw_variant(), "satisfied"),
            ("unsw_international_student_award", "not_international", unsw_variant(is_unsw_international_student=False), "violated"),
            ("unsw_international_student_award", "missing_admission_offer", unsw_variant(has_unsw_isa_qualifying_admission_offer=None), "unknown"),
        ]
        from backend.app.verified_evaluation_service import evaluate_documented_target
        from backend.app.verified_catalog import get_verified_sources
        official_sources = get_verified_sources()
        print("\nSWI-PROLOG DSS SMOKE: released Deakin Excellence, Monash, Griffith VC, Griffith Merit, UNSW ISA and UNSW Scientia T1 2027 initial eligibility plus staged awards; NEVER an award guarantee")
        for sid, label, profile, expected in scenarios:
            award = next(a for a in catalog if a["id"] == sid)
            if sid in {"monash_international_merit_undergraduate", "griffith_vice_chancellor_international", "unsw_international_student_award", "griffith_international_academic_merit", "unsw_international_scientia_coursework", "deakin_international_excellence"}:
                verified = evaluate_documented_target(award, profile, "scholarship", sources=official_sources)
                actual = verified.get("status")
                if (verified.get("reasoning_engine") != "swi_prolog"
                        or verified.get("evaluation_performed") is not True
                        or verified.get("evidence_audit", {}).get("evidence_status") != "ready"
                        or actual != expected):
                    raise AssertionError(f"{sid}/{label}: verified initial Prolog status expected {expected}, got {actual}")
                if award.get("verification", {}).get("award_selection_guaranteed") is not False:
                    raise AssertionError("Initial eligibility must not guarantee an award")
                print(f"  PASS {sid} / {label}: released_initial={actual}, award=unknown; engine=swi_prolog")
            else:
                result = preview_staged_requirements(catalog, source_list, reviews, sid, profile)
                staged = result.get("staged_requirements_result") or {}
                actual = staged.get("status")
                if staged.get("reasoning_engine") != "swi_prolog" or actual != expected:
                    raise AssertionError(f"{sid}/{label}: staged Prolog status expected {expected}, got {actual}")
                if (result.get("overall_scholarship_eligibility") != "unknown"
                        or result.get("eligibility_automation_activated") is not False):
                    raise AssertionError("Staged preview must NOT release full eligibility")
                print(f"  PASS {sid} / {label}: staged={actual}, overall=unknown; engine=swi_prolog")
        # Also independently verify the positive UNSW citizenship input fact;
        # this narrower rule check is NOT an award-selection guarantee.
        from backend.app.verified_tree_bridge import evaluate_verified_tree
        from backend.app.profile_evaluator import get_actual_value
        unsw_id = "unsw_international_student_award"
        unsw_award = next(a for a in catalog if a["id"] == unsw_id)
        # Send only normalized, evidence-reviewed claims to the Prolog bridge.
        # Raw review records deliberately lack its `verified` marker.
        from backend.app.requirement_normalizer import normalize_review
        vetted_unsw = normalize_review(unsw_award, reviews[unsw_id], source_list)
        country_rule = next(r for r in vetted_unsw["proposed_eligibility_rules"]
                            if r.get("field") == "has_unsw_isa_eligible_country_citizenship")
        for country, expected in (("Vietnam", "satisfied"), ("Thailand", "unknown")):
            country_output = evaluate_verified_tree([country_rule], {"nationality": country},
                                                    get_actual_value, set(unsw_award["source_ids"]))
            if (country_output.get("reasoning_engine") != "swi_prolog"
                    or country_output.get("status") != expected):
                raise AssertionError(f"UNSW ISA {country}: incorrect SWI-Prolog country fact")
            print(f"  PASS {unsw_id} / published_country_{country}: criterion={expected}, overall=unknown; engine=swi_prolog")
        # Griffith Academic Merit publishes a DIFFERENT blacklist from VC.
        # Even when the same institution code is entered, only the correct
        # award-specific positive exclusion is sent through Prolog NOT.
        merit_sid = "griffith_international_academic_merit"
        merit_award = next(a for a in catalog if a["id"] == merit_sid)
        vetted_merit = normalize_review(merit_award, reviews[merit_sid], source_list)
        merit_exclusion = next(g for g in vetted_merit["proposed_eligibility_rules"]
                               if g.get("operator") == "not" and g.get("rule", {}).get("field") == "is_griffith_excluded_programme")
        for code, expected in (("5099", "violated"), ("9999", "unknown")):
            programme_out = evaluate_verified_tree(
                [merit_exclusion],
                {"institutional_claims": {"griffith": {"griffith_vc_programme_code": code}}},
                get_actual_value, set(merit_award["source_ids"]))
            if (programme_out.get("reasoning_engine") != "swi_prolog"
                    or programme_out.get("status") != expected):
                raise AssertionError(f"Griffith Merit {code}: incorrect Prolog programme exclusion")
            print(f"  PASS {merit_sid} / excluded_code_{code}: criterion={expected}, overall=unknown; engine=swi_prolog")
        print("All configured SWI-Prolog DSS checks passed; published initial eligibility releases are independently counted above, no award guarantee.")

    if args.policy_matrix:
        # A compact per-scholarship evidence map for completing the existing
        # Knowledge Base. This is NOT a policy-truth validator and never
        # changes eligibility rules, reviews, or release gates.
        reviews = json.loads((ROOT / "reports" / "requirement_reviews.json").read_text(encoding="utf-8"))
        sources = {source["id"]: source for source in json.loads((ROOT / "data" / "verified" / "sources.json").read_text(encoding="utf-8"))}
        def traced_leaves(node, enclosing=()):
            """Keep NOT/OR context so a prohibited value is never displayed as allowed."""
            op = node.get('operator')
            if op in ('not', 'conditional'):
                if op == 'not':
                    yield from traced_leaves(node['rule'], enclosing + ('NOT',))
                else:
                    yield from traced_leaves(node['condition'], enclosing + ('IF',))
                    yield from traced_leaves(node['rule'], enclosing + ('THEN',))
            elif op in ('all', 'any', 'at_least'):
                for child in node['rules']:
                    yield from traced_leaves(child, enclosing + (op.upper(),))
            else:
                yield node, enclosing
        ranked = sorted(result["groups"]["primary"]["per_scholarship"],
                        key=lambda r: (r["findings"], -r["staged_atoms"], r["id"]))
        for row in ranked[:args.top]:
            sid = row["id"]
            review = reviews[sid]
            leaves = [entry for node in review.get("requirements", []) for entry in traced_leaves(node)]
            print(f"\nPOLICY MATRIX: {sid} | cycle: {review.get('application_cycle', 'UNSPECIFIED')}")
            print(f"  Staged leaves: {len(leaves)}; mapped findings remaining: {row['findings']}; release gates outstanding: {', '.join(row['remaining_release_gates']) or 'none'}")
            family_counts = {}
            for leaf, logical_scope in leaves:
                family = str(leaf.get("family", "UNMAPPED"))
                family_counts[family] = family_counts.get(family, 0) + 1
                source_ids = leaf.get("source_ids") or []
                source_valid = all(source_id in sources and isinstance(sources[source_id].get("url"), str)
                                   and sources[source_id]["url"].startswith("https://") for source_id in source_ids)
                evidence_metadata = bool(source_ids and source_valid and leaf.get("evidence_reviewed") is True
                                         and str(leaf.get("evidence_excerpt", "")).strip()
                                         and str(leaf.get("evidence_locator", "")).strip())
                print("  " + ("SOURCE-LINKED" if evidence_metadata else "SOURCE-METADATA-GAP")
                      + f" | {leaf.get('id', 'NO_ID')} | {family}"
                      + f" | {'/'.join(logical_scope) + ' ' if logical_scope else ''}{leaf.get('field', '?')} {leaf.get('operator', '?')} {leaf.get('expected', '?')}"
                      + " | " + ",".join(source_ids))
            print("  Family coverage: " + ", ".join(f"{k}={v}" for k, v in sorted(family_counts.items())))
            print("  Official source links:")
            for source_id in sorted({source_id for leaf, _ in leaves for source_id in (leaf.get("source_ids") or [])}):
                source = sources.get(source_id)
                print(f"    {source_id}: {source.get('url') if source else 'SOURCE NOT IN CATALOG'}")
            for blocker in review.get("unresolved_mandatory_requirements") or []:
                print("  POLICY BLOCKER: " + str(blocker))
            print("  CAUTION: source-linked metadata does not establish completeness or verify the cited page independently.")

    if args.release_blockers:
        # Read-only evidence work queue. A zero finding count is not proof of
        # policy completeness; unreviewed cycles and exceptions are blockers.
        if args.top < 1 or args.top > 25:
            parser.error("--top must be between 1 and 25")
        reviews = json.loads((ROOT / "reports" / "requirement_reviews.json").read_text(encoding="utf-8"))
        for row in sorted(result["groups"]["primary"]["per_scholarship"],
                          key=lambda r: (r["findings"], -r["staged_atoms"],
                                         r["unresolved_review_items"], r["id"]))[:args.top]:
            review = reviews[row["id"]]
            print(f"\nRELEASE BLOCKED: {row['id']}")
            print("  Unapproved gates: " + ", ".join(row["remaining_release_gates"]))
            print(f"  Unmapped eligibility findings: {row['findings']}")
            for item in review.get("unresolved_mandatory_requirements") or []:
                print("  Unresolved policy requirement: " + str(item))
            for item in review.get("cycle_evidence_notes") or []:
                print("  Application-cycle evidence (not hard eligibility): " + str(item))
            for item in review.get("applicant_evidence_notes") or []:
                print("  Applicant-specific evidence (ask at evaluation time): " + str(item))
            for item in review.get("decision_support_notes") or []:
                print("  Other DSS stage (not initial eligibility): " + str(item))
            print("  NO AUTOMATED ELIGIBILITY RELEASE")
