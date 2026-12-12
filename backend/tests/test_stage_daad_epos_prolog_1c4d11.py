"""Source-based atomic rule regression tests; no fabricated scholarship eligibility."""
import copy
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from stage_daad_epos_prolog_1c4d11 import CLAIM, TARGET, stage, preview
from backend.app.requirement_normalizer import normalize_all


def _data():
    return [json.loads((ROOT / path).read_text(encoding='utf-8')) for path in (
        'data/verified/scholarships.json', 'data/verified/sources.json',
        'reports/requirement_reviews.json')]


def test_catalog_preserved_and_one_claim_staged():
    c, s, r = _data()
    out, changed = stage(c, s, r)
    assert len(out) == len(c) == 54
    assert all(out[k] == r[k] for k in r if k != TARGET)
    assert [x for x in out[TARGET]['requirements'] if x['id'] == CLAIM['id']] == [CLAIM]
    assert not out[TARGET]['automated_eligibility_allowed']


def test_staging_idempotent():
    c, s, r = _data()
    one, _ = stage(c, s, r)
    two, changed = stage(c, s, one)
    assert not changed and one == two


def test_normalized_proposal_still_incomplete():
    c, s, r = _data()
    out, _ = stage(c, s, r)
    normalized = normalize_all(c, s, out)
    assert normalized['status_counts'] == {'incomplete_review': 44, 'ready_for_human_release_review': 10}
    item = next(x for x in normalized['scholarships'] if x['scholarship_id'] == TARGET)
    assert item['status'] == 'incomplete_review'
    assert len(item['proposed_eligibility_rules']) == 1
    assert not item['eligibility_automation_activated']
    assert item['proposed_eligibility_rules'][0]['field'] == 'professional_experience_years'


def test_partial_rule_calls_prolog_but_does_not_promote_overall_status():
    c, s, r = _data()
    out, _ = stage(c, s, r)
    with patch('stage_daad_epos_prolog_1c4d11.evaluate_verified_tree', return_value={
        'status': 'satisfied', 'conditions': [], 'reasoning_engine': 'swi_prolog'
    }) as mocked:
        result = preview(c, s, out, {'bachelor_completion_date': '2020-06-01'})
    assert mocked.called
    assert result['atomic_result']['status'] == 'satisfied'
    assert result['overall_scholarship_eligibility'] == 'unknown'
    assert result['eligibility_automation_activated'] is False


def test_missing_history_is_not_invented():
    from backend.app.profile_evaluator import get_actual_value
    assert get_actual_value({}, {'field': 'professional_experience_years'}) is None


def test_broken_provenance_rejected():
    c, s, r = _data()
    c = copy.deepcopy(c)
    next(x for x in c if x['id'] == TARGET)['source_ids'] = ['invented']
    with pytest.raises(ValueError, match='official source'):
        stage(c, s, r)


def test_existing_different_claim_rejected():
    c, s, r = _data()
    r = copy.deepcopy(r)
    r[TARGET]['requirements'].append({**CLAIM, 'expected': 3})
    with pytest.raises(ValueError, match='differs'):
        stage(c, s, r)
