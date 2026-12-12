"""NUS ASEAN source review: separate academic screening from admissions and award."""
import copy
import json
import shutil
from pathlib import Path
import pytest
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = "nus_asean_research_scholarship"

def load():
    return (json.loads((ROOT / "data/verified/scholarships.json").read_text()),
            json.loads((ROOT / "data/verified/sources.json").read_text()),
            json.loads((ROOT / "reports/requirement_reviews.json").read_text()))

def test_verified_page_review_records_separate_policy_stages():
    _, sources, reviews = load()
    policy = reviews[SID]["policy_stage_boundaries_1c4d228"]
    assert policy["source_url"] == next(s["url"] for s in sources if s["id"] == "src_nus_asean")
    assert policy["compulsory_admissions_assessment_items"] == [
        "relevant_degree_gpa", "statement_of_purpose", "recommendation_letters", "curriculum_vitae"]
    assert policy["optional_competitive_evidence_items"] == [
        "gre", "research_publications_or_projects", "toefl_or_ielts"]
    assert policy["verified_funding_2026"]["stipend_sgd_monthly"] == 3000
    assert policy["overall_eligibility_released"] is False
    assert reviews[SID]["automated_eligibility_allowed"] is False

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("profile,expected", [
    ({"degree_level":"phd", "nationality":"Vietnam", "has_nus_asean_official_upper_honours_or_equivalent":True, "is_nus_asean_research_degree_at_nus":True}, "satisfied"),
    ({"degree_level":"phd", "nationality":"France", "has_nus_asean_official_upper_honours_or_equivalent":True, "is_nus_asean_research_degree_at_nus":True}, "violated"),
    ({"degree_level":"phd", "nationality":"Vietnam"}, "unknown"),
])
def test_policy_stages_preserve_prolog_outcome_without_award_inference(profile,expected):
    a,s,r=load()
    out=preview_staged_requirements(a,s,r,SID,profile)
    stage=out["nus_asean_policy_stages"]
    assert stage["staged_prolog_status"] == expected == out["staged_requirements_result"]["status"]
    assert out["staged_requirements_result"]["reasoning_engine"] == "swi_prolog"
    assert stage["award_guaranteed"] is False
    assert stage["overall_scholarship_eligibility"] == "unknown"
    assert out["overall_scholarship_eligibility"] == "unknown"
    assert out["eligibility_automation_activated"] is False
    assert "gre" not in [x.get("field") for x in out["source_trace"]]
    assert "publications" not in [x.get("field") for x in out["source_trace"]]

@pytest.mark.skipif(shutil.which("swipl") is None, reason="SWI-Prolog required")
@pytest.mark.parametrize("tamper", ["source_url", "mandatory", "optional", "release", "masters"])
def test_policy_stage_display_fails_closed_on_tampering(tamper):
    a,s,r=load()
    a,s,r=copy.deepcopy((a,s,r))
    policy=r[SID]["policy_stage_boundaries_1c4d228"]
    if tamper=="source_url": policy["source_url"]="https://example.invalid"
    elif tamper=="mandatory": policy["compulsory_admissions_assessment_items"].append("gre")
    elif tamper=="optional": policy["optional_competitive_evidence_items"].remove("gre")
    elif tamper=="release": policy["overall_eligibility_released"]=True
    else: policy["master_terms_ambiguity"]="master_eligible"
    out=preview_staged_requirements(a,s,r,SID,{"degree_level":"phd","nationality":"Vietnam"})
    assert out["nus_asean_policy_stages"] is None
    assert out["overall_scholarship_eligibility"]=="unknown"
