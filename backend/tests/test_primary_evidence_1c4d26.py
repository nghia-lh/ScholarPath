"""Primary-source data must remain a staged, source-scoped subset, not award eligibility."""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from scripts.validate_primary_evidence_1c4d26 import validate
from backend.app.verified_tree_bridge import evaluate_verified_tree
from backend.app.source_evidence import audit_target_evidence

ROOT = Path(__file__).resolve().parents[2]


def fixtures():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    return (
        read('data/verified/scholarships.json'),
        read('data/verified/sources.json'),
        read('reports/requirement_reviews.json'),
        read('data/review/official_requirement_evidence_1c4d26.json'),
    )


def test_whole_catalog_accounted_for_but_not_misrepresented_as_verified():
    report = validate(*fixtures())
    assert report['catalog_scholarships'] == 54
    assert report['all_scholarship_ids_accounted_for']
    assert report['individually_primary_crosschecked'] == 2
    assert len(report['not_yet_primary_crosschecked_in_this_batch']) == 52
    assert report['primary_source_observations'] == 15
    assert report['full_eligibility_release_count'] == 0
    assert not report['eligibility_automation_activated']


def test_deterministic_and_does_not_mutate_catalog():
    args = fixtures()
    untouched = copy.deepcopy(args)
    assert validate(*args) == validate(*args)
    assert args == untouched


def test_unknown_or_duplicate_scholarship_refused():
    args = list(fixtures())
    args[3]['records'][0]['scholarship_id'] = 'made_up_award'
    with pytest.raises(ValueError):
        validate(*args)
    args = list(fixtures())
    args[3]['records'].append(copy.deepcopy(args[3]['records'][0]))
    with pytest.raises(ValueError):
        validate(*args)


def test_orphan_review_and_duplicate_catalog_fail_closed():
    args = list(fixtures())
    args[2]['orphan_id'] = {}
    with pytest.raises(ValueError):
        validate(*args)
    args = list(fixtures())
    args[0].append(copy.deepcopy(args[0][0]))
    with pytest.raises(ValueError):
        validate(*args)


def test_source_domain_or_ownership_tampering_fails_closed():
    args = list(fixtures())
    args[3]['records'][0]['official_url'] = 'https://scholarship-fake.example.com'
    with pytest.raises(ValueError):
        validate(*args)
    args = list(fixtures())
    args[3]['records'][0]['source_id'] = 'src_daad_epos'
    with pytest.raises(ValueError):
        validate(*args)


def test_missing_cycle_and_invalid_observation_fails_closed():
    args = list(fixtures())
    args[3]['records'][1]['application_cycle'] = ''
    with pytest.raises(ValueError):
        validate(*args)
    args = list(fixtures())
    args[3]['records'][0]['observations'][0]['kind'] = 'invented_rule'
    with pytest.raises(ValueError):
        validate(*args)


def test_staged_rule_does_not_change_any_catalog_release_flags():
    catalog, sources, reviews, evidence = fixtures()
    proposed = evidence['staged_atomic_rules'][0]
    assert proposed['scholarship_id'] == 'daad_epos'
    assert 'ONLY' in proposed['scope_status']
    assert not next(x for x in catalog if x['id'] == 'daad_epos')['verification']['eligibility_automation_ready']
    assert not evidence['automatic_eligibility_released']
    # Metadata gate may accept a single reviewed atom; that is NOT full-policy release.
    metadata = audit_target_evidence({'id': 'synthetic_single_atom', 'verification': {'requirements_complete': True, 'eligibility_automation_ready': True}, 'eligibility_rules': [proposed]}, sources)
    assert metadata['evidence_status'] == 'ready'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog is not installed here')
@pytest.mark.parametrize('value,expected', [(10,'satisfied'), (18,'violated'), (None,'unknown')])
def test_prolog_evaluates_official_staged_residence_atom_only(value, expected):
    catalog, sources, reviews, evidence = fixtures()
    proposed = evidence['staged_atomic_rules'][0]
    # The resolver only supplies the precomputed residence duration; Prolog performs
    # all rule comparisons. This is a staged atomic example, never overall eligibility.
    result = evaluate_verified_tree([proposed], {'germany_residence_months_at_application_deadline': value}, lambda p, rule: p.get(rule['field']), {'src_daad_epos'})
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
