"""Validate source-grounded staged evidence against the entire ScholarPath catalog.

This script NEVER updates data/verified or reports/requirement_reviews.json,
never releases eligibility, and never decides a student's eligibility.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {"nationality", "gpa", "admission", "intake", "programme_scope", "funding", "maintenance", "work_experience", "residence", "degree", "language", "documents", "competitive"}
KINDS = {"mandatory", "mandatory_exception", "exclusion", "conditional", "post_award", "award_term", "selection"}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate(catalog, sources, reviews, evidence):
    if not isinstance(catalog, list) or not isinstance(sources, list) or not isinstance(reviews, dict):
        raise ValueError("Invalid catalog/source/reviews containers")
    ids = [x.get("id") for x in catalog]
    source_ids = [x.get("id") for x in sources]
    if any(not isinstance(x, str) or not x for x in ids + source_ids):
        raise ValueError("Invalid catalog/source ID")
    if len(ids) != len(set(ids)) or len(source_ids) != len(set(source_ids)):
        raise ValueError("Duplicate catalog/source ID")
    if set(reviews) != set(ids):
        raise ValueError("Review coverage is incomplete or contains orphan records")
    indexed = {x["id"]: x for x in catalog}
    source_map = {x["id"]: x for x in sources}
    recs = evidence.get("records")
    if not isinstance(recs, list):
        raise ValueError("Evidence records must be a list")
    seen_scholarships, seen_observations = set(), set()
    observations = 0
    covered = set()
    for rec in recs:
        sid = rec.get("scholarship_id")
        if sid not in indexed or sid in seen_scholarships:
            raise ValueError("Unknown/duplicate scholarship evidence")
        seen_scholarships.add(sid)
        source_id = rec.get("source_id")
        if source_id not in indexed[sid].get("source_ids", []):
            raise ValueError("Source not owned by scholarship")
        source = source_map.get(source_id)
        if not source:
            raise ValueError("Source is not in source catalog")
        url = rec.get("official_url")
        parsed = urlparse(url or "")
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Invalid official URL")
        # A previously cataloged link can point to a redirect, but evidence
        # must cite the canonical primary publisher domain, not a random site.
        source_url = urlparse(source.get("url") or "")
        if not source_url.hostname or parsed.hostname.lower() != source_url.hostname.lower():
            raise ValueError("Primary domain differs from registered source")
        if not isinstance(rec.get("application_cycle"), str) or not rec["application_cycle"].strip():
            raise ValueError("Missing cycle context")
        items = rec.get("observations")
        if not isinstance(items, list) or not items:
            raise ValueError("No observations")
        for item in items:
            oid = item.get("id")
            if not isinstance(oid, str) or not oid or oid in seen_observations:
                raise ValueError("Duplicate/missing observation ID")
            seen_observations.add(oid)
            if item.get("category") not in CATEGORIES or item.get("kind") not in KINDS:
                raise ValueError("Unclassified observation")
            if any(not isinstance(item.get(k), str) or not item[k].strip() for k in ("section", "fact", "mapping")):
                raise ValueError("Observation lacks source section/fact/mapping")
            observations += 1
        covered.add(sid)
    for proposed in evidence.get("staged_atomic_rules", []):
        if proposed.get("scholarship_id") not in covered:
            raise ValueError("Rule proposal lacks primary evidence record")
        if proposed.get("source_ids") != [next(r["source_id"] for r in recs if r["scholarship_id"] == proposed["scholarship_id"])]:
            raise ValueError("Rule proposal source does not match evidence")
        if not proposed.get("evidence_reviewed") or not proposed.get("evidence_excerpt"):
            raise ValueError("Rule proposal missing evidence")
        if "ONLY" not in proposed.get("scope_status", ""):
            raise ValueError("Rule proposal might imply complete eligibility")
    return {
        "catalog_scholarships": len(ids),
        "all_scholarship_ids_accounted_for": len(ids) == len(reviews),
        "individually_primary_crosschecked": len(covered),
        "not_yet_primary_crosschecked_in_this_batch": sorted(set(ids) - covered),
        "primary_source_observations": observations,
        "staged_atomic_rule_count": len(evidence.get("staged_atomic_rules", [])),
        "eligibility_automation_activated": False,
        "full_eligibility_release_count": 0,
        "warning": "Primary-page observations are not full scholarship requirements; manual cycle/programme reconciliation remains necessary."
    }


def main():
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = p.parse_args()
    result = validate(
        load(ROOT / "data/verified/scholarships.json"),
        load(ROOT / "data/verified/sources.json"),
        load(ROOT / "reports/requirement_reviews.json"),
        load(ROOT / "data/review/official_requirement_evidence_1c4d26.json"),
    )
    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        path = ROOT / "reports/primary_source_coverage_1c4d26.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Report written: {path}")
        print(f"Catalog: {result['catalog_scholarships']}; primary-crosschecked: {result['individually_primary_crosschecked']}; observations: {result['primary_source_observations']}")


if __name__ == "__main__":
    main()
