"""Oxford 2027/28 bounded initial-policy release evidence audit (read-only).

No release flags are changed. This script checks metadata plus catalog shape,
not the truth of online official sources nor actual student's eligibility.
"""
import json
from pathlib import Path
from backend.app.oxford_clarendon_route_preview import _bounded_route_signoff_valid
from backend.app.requirement_normalizer import normalize_review

ROOT = Path(__file__).resolve().parents[1]
SID = "oxford_clarendon_scholarship"

def audit():
    load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    review = load("reports/requirement_reviews.json")[SID]
    scholarship = next(x for x in load("data/verified/scholarships.json") if x["id"] == SID)
    sources = load("data/verified/sources.json")
    routes = review["policy_family_reviews"]["oxford_clarendon_course_routes_1c4d188"]["routes"]
    integrity = _bounded_route_signoff_valid(review, routes)
    normalized = normalize_review(scholarship, review, sources)
    return {
        "scope": "four_2027_28_oxford_programmes_only",
        "bounded_route_integrity": integrity,
        "scheme_initial_source_trace_count": len(normalized["source_trace"]),
        "evidence_metadata_issues": normalized["evidence_metadata_issues"],
        "blocking_eligibility_findings": normalized["eligibility_blocking_finding_count"],
        "unresolved_review_notes": list(normalized["unresolved_mandatory_requirements"]),
        "remaining_release_gates": [x for x in ("mandatory_requirements_exhaustive", "exceptions_reviewed", "programme_routes_reviewed", "cycle_evidence_reviewed", "automated_eligibility_allowed") if review.get(x) is not True],
        "overall_release_enabled": scholarship.get("verification", {}).get("eligibility_automation_ready") is True,
        "note": "Source metadata check only; live SWI-Prolog and official source checks required for a release."
    }

if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, ensure_ascii=False))
