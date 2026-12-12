
"""
Test-only source fixtures for legacy Module 11 tests.

Synthetic sources must never be written to the
production verified knowledge base.

Only the named legacy tests are affected.
"""

import pytest

from backend.app import profile_evaluator


MIGRATED_LEGACY_TESTS = {
    "test_ielts_satisfies_or_without_toefl",
    "test_toefl_satisfies_or_when_ielts_fails",
    "test_both_scores_below_threshold",
    "test_group_all_requires_every_condition",
    "test_admission_target_type_matches_frontend_contract",
    "test_or_group_contains_child_condition_details",
    "test_missing_language_scores_remain_unknown",
    "test_nested_all_and_any_tree",
    "test_verified_requirements_call_prolog",
    "test_gpa_scale_mismatch_returns_unknown",
}


SYNTHETIC_SOURCE_IDS = {
    "synthetic_test_source",
    "synthetic_gpa_source",
    "synthetic_ielts_source",
    "synthetic_toefl_source",
    "synthetic_language_source",
    "synthetic_module11b_source",
}


@pytest.fixture(autouse=True)
def module11_synthetic_source_registry(
    request,
    monkeypatch,
):
    """
    Isolate synthetic data within migrated legacy tests.

    Production source verification remains unchanged.
    """

    if request.node.name not in MIGRATED_LEGACY_TESTS:
        return

    synthetic_sources = [
        {
            "id": source_id,
            "url": (
                "https://example.org/"
                "synthetic-test-only"
            ),
        }
        for source_id in sorted(SYNTHETIC_SOURCE_IDS)
    ]

    monkeypatch.setattr(
        profile_evaluator,
        "get_verified_sources",
        lambda: synthetic_sources,
    )
