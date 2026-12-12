"""Batch 151 scope correction: application documents are guidance, not discovery eligibility."""
import json
from pathlib import Path
from backend.app.requirement_normalizer import normalize_review
from backend.app.profile_evaluator import get_actual_value
from scripts.audit_research_mvp_1c4d144 import audit

ROOT=Path(__file__).resolve().parents[2]
SID="griffith_guprs"
FIELD="has_guprs_2027_english_evidence_submitted_with_application"
SRC="src_griffith_hdr_scholarship_application_tips"

def test_application_evidence_kept_as_official_guidance_not_preliminary_eligibility():
    reviews=json.loads((ROOT/"reports/requirement_reviews.json").read_text())
    awards=json.loads((ROOT/"data/verified/scholarships.json").read_text())
    sources=json.loads((ROOT/"data/verified/sources.json").read_text())
    review=reviews[SID]
    assert not any(r.get("field")==FIELD for r in review["requirements"])
    finding=next(f for f in review["research_findings"] if f.get("key")=="guprs_2027_english_evidence_at_application_1c4d151")
    assert finding["mapping_status"]=="official_application_guidance_not_eligibility_rule"
    assert finding["source_ids"]==[SRC]
    assert finding["mapped_requirement_ids"]==[]
    assert any(s["id"]==SRC and s["url"].startswith("https://www.griffith.edu.au/") for s in sources)
    award=next(a for a in awards if a["id"]==SID)
    normalized=normalize_review(award,review,sources)
    assert not any(rule.get("field")==FIELD for rule in normalized.get("proposed_eligibility_rules",[]))
    assert normalized["status"]=="ready_for_human_release_review"
    assert review["automated_eligibility_allowed"] is True
    assert award["verification"]["eligibility_automation_ready"] is True

def test_application_document_status_not_asked_or_sent_from_frontend():
    app=(ROOT/"frontend/src/App.tsx").read_text()
    assert FIELD not in app
    for rel in ("backend/app/profile_evaluator.py","backend/app/scholarship_followup_service.py"):
        assert FIELD not in (ROOT/rel).read_text()

def test_audit_retains_guidance_without_releasing_guprs():
    row=next(x for x in audit()["scholarships"] if x["id"]==SID)
    assert row["source_reviewed_atoms"]==16
    assert row["eligibility_release"] is True
    assert row["overall_eligibility"]=="unknown"
    assert len(row["application_document_guidance_only"])==1

def test_english_score_not_inferred_from_application_upload_status():
    profile={"institutional_claims":{SID:{FIELD:True}},"ielts_overall":7.0}
    # An application document-status field is not part of verified discovery rules.
    assert not any(FIELD in s for s in json.dumps(json.loads((ROOT/"reports/requirement_reviews.json").read_text())[SID]["requirements"]).split())
