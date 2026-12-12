
from copy import deepcopy

from backend.app import verified_catalog


def sample_source():
    return {
        "id": "synthetic_source",
        "url": "https://example.org/requirements",
    }


def sample_target():
    return {
        "id": "synthetic_program",
        "program_name": "Synthetic MSc",
        "source_ids": ["synthetic_source"],
        "verification": {
            "requirements_complete": True,
            "eligibility_automation_ready": True,
        },
        "eligibility_rules": [
            {
                "field": "ielts",
                "operator": "minimum",
                "expected": 7.0,
                "verified": True,
                "evidence_reviewed": True,
                "evidence_excerpt": (
                    "Synthetic IELTS threshold for testing."
                ),
                "source_ids": ["synthetic_source"],
            }
        ],
    }


def test_source_ids_support_program_schema():
    target = {
        "verification": {
            "source_id": "synthetic_source",
        }
    }

    assert verified_catalog.source_ids_for_target(
        target
    ) == ["synthetic_source"]


def test_source_ids_are_unique():
    target = {
        "source_ids": [
            "synthetic_source",
            "synthetic_source",
        ],
        "verification": {
            "source_id": "synthetic_source",
        },
    }

    assert verified_catalog.source_ids_for_target(
        target
    ) == ["synthetic_source"]


def test_target_evidence_is_audited(monkeypatch):
    monkeypatch.setattr(
        verified_catalog,
        "get_verified_sources",
        lambda: [sample_source()],
    )

    result = verified_catalog.get_target_evidence_audit(
        sample_target()
    )

    assert result["evidence_status"] == "ready"
    assert result["reviewed_atomic_rules"] == 1
    assert result["availability_checked"] is False


def test_missing_evidence_is_not_ready(monkeypatch):
    monkeypatch.setattr(
        verified_catalog,
        "get_verified_sources",
        lambda: [sample_source()],
    )

    target = sample_target()
    target["eligibility_rules"][0][
        "evidence_reviewed"
    ] = False

    result = verified_catalog.get_target_evidence_audit(
        target
    )

    assert result["evidence_status"] == "needs_review"


def test_catalog_summary_does_not_remove_old_records(
    monkeypatch,
):
    old = sample_target()
    old["id"] = "old"
    old["application_deadline"] = "2020-01-01"
    old["application_status"] = "closed"

    new = deepcopy(old)
    new["id"] = "new"
    new["application_deadline"] = "2028-01-01"

    monkeypatch.setattr(
        verified_catalog,
        "get_verified_programs",
        lambda: [old],
    )

    monkeypatch.setattr(
        verified_catalog,
        "get_verified_scholarships",
        lambda: [new],
    )

    monkeypatch.setattr(
        verified_catalog,
        "get_verified_sources",
        lambda: [sample_source()],
    )

    report = (
        verified_catalog
        .get_verified_catalog_evidence_summary()
    )

    assert report["summary"]["total_targets"] == 2
    assert report["summary"]["ready"] == 2
    assert report["availability_checked"] is False


def test_sources_for_target(monkeypatch):
    monkeypatch.setattr(
        verified_catalog,
        "get_verified_sources",
        lambda: [sample_source()],
    )

    sources = verified_catalog.sources_for_target(
        sample_target()
    )

    assert len(sources) == 1
    assert sources[0]["id"] == "synthetic_source"


def test_discovery_does_not_filter_deadline(monkeypatch):
    old = {
        "id": "old",
        "country": "Germany",
        "degree_level": "master",
        "field": "computer_science",
        "application_status": "closed",
        "application_deadline": "2020-01-01",
    }

    monkeypatch.setattr(
        verified_catalog,
        "get_verified_programs",
        lambda: [old],
    )

    result = verified_catalog.search_verified_programs(
        countries="Germany",
        degree_level="master",
    )

    assert len(result) == 1
    assert result[0]["id"] == "old"


def test_1c4d59_all_54_staged_metadata_audited():
    import json
    from pathlib import Path
    from backend.app.knowledge_base_validator import validate_knowledge_base
    root = Path(__file__).resolve().parents[2]
    reviews = json.loads((root / 'reports/requirement_reviews.json').read_text())
    report = validate_knowledge_base(reviews=reviews)
    coverage = report['staged_evidence_coverage']
    assert coverage['total_scanned'] == len(coverage['status_by_scholarship']) == 54
    # Coverage evolves as cycle-verified rules are staged. Validate consistency
    # against actual review trees rather than freezing the old 1C.4d.59 count.
    expected_staged = sum(bool(review.get('requirements')) for review in reviews.values())
    assert coverage['staged_trees'] == expected_staged
    assert coverage['metadata_ready_partial'] == expected_staged
    assert coverage['metadata_blocked'] == 0
    assert coverage['no_staged_rules'] == 54 - expected_staged
    assert coverage['full_eligibility_verified'] == 0
    assert coverage['source_content_reverified_in_this_run'] is False
    assert report['valid'], report['errors']


def test_1c4d59_catalog_validator_rejects_missing_staged_excerpt():
    import copy
    import json
    from pathlib import Path
    from backend.app.knowledge_base_validator import validate_knowledge_base
    root = Path(__file__).resolve().parents[2]
    reviews = json.loads((root / 'reports/requirement_reviews.json').read_text())
    broken = copy.deepcopy(reviews)
    broken['daad_epos']['requirements'][0].pop('evidence_excerpt')
    report = validate_knowledge_base(reviews=broken)
    assert not report['valid']
    assert report['staged_evidence_coverage']['metadata_blocked'] == 1
    assert any('staged review daad_epos' in issue and 'missing evidence excerpt' in issue
               for issue in report['errors'])


def test_1c4d59_historical_expiry_is_not_staged_eligibility_failure():
    import copy
    import json
    from pathlib import Path
    from backend.app import verified_catalog
    from backend.app.knowledge_base_validator import audit_staged_review_coverage
    root = Path(__file__).resolve().parents[2]
    reviews = json.loads((root / 'reports/requirement_reviews.json').read_text())
    catalog = copy.deepcopy(verified_catalog.get_verified_scholarships())
    for item in catalog:
        if item['id'] == 'daad_epos':
            item['application_deadline'] = '2020-01-01'
            item['application_status'] = 'closed'
    coverage = audit_staged_review_coverage(catalog, verified_catalog.get_verified_sources(), reviews)
    assert coverage['status_by_scholarship']['daad_epos'] == 'metadata_ready_partial'
    assert coverage['availability_checked'] is False
    assert coverage['full_eligibility_verified'] == 0
