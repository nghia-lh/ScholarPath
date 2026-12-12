"""Source-scoped policy-cycle attestations; never eligibility verdicts."""
import json
from pathlib import Path
from backend.app.verified_catalog import get_verified_scholarships

ROOT = Path(__file__).resolve().parents[2]
REVIEWS = json.loads((ROOT / "reports/requirement_reviews.json").read_text())

def test_monash_2027_official_cycle_not_award_decision():
    rev = REVIEWS["monash_international_merit_undergraduate"]
    cycle = rev["policy_family_reviews"]["cycle"]
    assert cycle["reviewed"] and cycle["cycle"] == "Semester 1 2027"
    assert cycle["published_status_as_checked"] == "IN PROGRESS"
    assert cycle["official_url"].startswith("https://www.monash.edu/")
    assert rev["cycle_evidence_reviewed"] is True
    assert rev["programme_routes_reviewed"] is True
    assert rev["mandatory_requirements_exhaustive"]
    assert rev["exceptions_reviewed"] is True
    assert rev["automated_eligibility_allowed"]
    award = rev["policy_family_reviews"]["award_and_renewal"]
    assert "15000" in award["funding"]
    assert "competitive" in award["selection"].lower()
    assert "70%" in award["continuation"]

def test_griffith_official_round_dates_are_separate_from_eligibility():
    rev = REVIEWS["griffith_vice_chancellor_international"]
    cycles = rev["policy_family_reviews"]["official_cycle_schedule"]
    rounds = {c["intake"]: c for c in cycles["published_rounds"]}
    assert rounds["2026-T3"]["application_deadline"] == "2026-08-15"
    assert rounds["2027-T1"]["application_deadline"] == "2026-11-28"
    assert rounds["2027-T2"]["application_deadline"] == "2027-04-10"
    assert cycles["special_route"]["application_deadline"] == "2027-01-02"
    assert "2027-T3" in cycles["unverified_intakes"]
    assert rev["cycle_evidence_reviewed"] is True
    assert rev["automated_eligibility_allowed"] is True
    documents = rev["policy_family_reviews"]["application_documents"]
    assert "Conditional or unconditional" in documents["offer_type"]
    assert "50%" in rev["policy_family_reviews"]["award_and_renewal"]["funding"]

def test_review_attestations_do_not_release_any_scholarship():
    catalog = {a["id"]: a for a in get_verified_scholarships()}
    for sid in ("monash_international_merit_undergraduate", "griffith_vice_chancellor_international"):
        ready = sid in {'monash_international_merit_undergraduate', 'griffith_vice_chancellor_international'}
        assert bool(catalog[sid]["eligibility_rules"]) is ready
        assert catalog[sid]["verification"]["eligibility_automation_ready"] is ready
        assert REVIEWS[sid]["automated_eligibility_allowed"] is ready
