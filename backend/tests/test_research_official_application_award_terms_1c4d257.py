"""Five source-backed scholarship application/award terms are NOT eligibility."""
from copy import deepcopy
from unittest.mock import patch

import pytest

from backend.app import verified_catalog
from backend.app.research_official_funding_reference import official_research_application_award_terms
from backend.app.oxford_bounded_initial_release import released_oxford_initial_policy_info
from backend.app.nus_bounded_initial_release import bounded_nus_scope_info
from backend.app.research_it_2027_initial_release import bounded_research_it_scope_info

IDS = (
    "oxford_clarendon_scholarship", "nus_research_scholarship",
    "nus_asean_research_scholarship", "monash_graduate_scholarship",
    "melbourne_graduate_research_2026_review",
)


@pytest.mark.parametrize("sid", IDS)
def test_official_terms_preserve_real_link_and_do_not_infer_eligibility(sid):
    item = official_research_application_award_terms(sid)
    official = next(x for x in verified_catalog.get_verified_scholarships() if x["id"] == sid)
    assert item["official_scholarship_url"].rstrip("/") == official["official_scholarship_url"].rstrip("/")
    assert item["source_id"] in official["source_ids"]
    assert item["policy_stage"] == "application_and_after_award_information_only"
    assert item["eligibility_result"] == "not_evaluated_here"
    assert item["eligibility_inference_engine"] == "swi_prolog_only"
    assert item["award_received"] == "not_determined"


@pytest.mark.parametrize("sid", IDS)
def test_returned_data_is_defensively_copied(sid):
    first = official_research_application_award_terms(sid)
    first["award_received"] = "fabricated_award"
    if "maximum_award_years" in first:
        first["maximum_award_years"]["phd"] = 999
    second = official_research_application_award_terms(sid)
    assert second["award_received"] == "not_determined"
    if "maximum_award_years" in second:
        assert second["maximum_award_years"]["phd"] == 4


def test_preaward_vs_afteraward_nus_no_fake_disqualification():
    for sid in IDS[1:3]:
        result = bounded_nus_scope_info(sid)
        terms = result["official_application_award_terms"]
        assert terms["international_student_service_commitment"].endswith("after_award")
        assert "prior_university_approval" in terms["outside_work_or_concurrent_awards"]
        assert terms["renewal_condition"] == "satisfactory_progress"
        assert result["catalog_wide_release"] is False
        assert result["competitive_award_selection"] == "not_evaluated"


def test_five_policy_scopes_expose_terms_without_changing_release():
    result = [
        released_oxford_initial_policy_info(),
        bounded_nus_scope_info(IDS[1]), bounded_nus_scope_info(IDS[2]),
        bounded_research_it_scope_info(IDS[3]), bounded_research_it_scope_info(IDS[4]),
    ]
    assert [x["scholarship_id"] for x in result] == list(IDS)
    assert all(x["catalog_wide_release"] is False for x in result)
    assert all(x["official_application_award_terms"]["eligibility_result"]
               == "not_evaluated_here" for x in result)


def test_melbourne_stipend_not_entitled_by_fee_offset():
    result = official_research_application_award_terms(IDS[4])
    assert result["awarded_package"] == "fee_offset_only_or_competitive_stipend_plus_fee_offset"
    assert result["award_received"] == "not_determined"


def test_monash_stipend_not_a_tuition_award():
    result = official_research_application_award_terms(IDS[3])
    assert "tuition_scholarships_separately_assessed" in result["awarded_package"]


def test_policy_source_registry_tampering_fails_closed():
    rows = deepcopy(verified_catalog.get_verified_sources())
    next(row for row in rows if row["id"] == "src_nus_research")["url"] = "https://example.org/invalid"
    with patch.object(verified_catalog, "get_verified_sources", return_value=rows):
        with pytest.raises(RuntimeError, match="URL/source mismatch"):
            official_research_application_award_terms(IDS[1])


def test_unknown_policy_rejected():
    with pytest.raises(ValueError, match="No reviewed"):
        official_research_application_award_terms("invented_scholarship")
