"""Official 2026/27 Griffith nationality exclusion is a Prolog rule, not Python eligibility."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.profile_evaluator import get_actual_value, validate_rule
from backend.app.verified_tree_bridge import canonicalize_nationality_label
from backend.app.verified_partial_preview import preview_staged_requirements

ROOT = Path(__file__).resolve().parents[2]
SID = 'griffith_vice_chancellor_international'
RID = 'griffith_vc_exclude_au_nz_2026_2027'


def fixture():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding='utf8'))
    return (read('data/verified/scholarships.json'),
            read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'))


def test_official_exclusion_is_sourced_and_release_remains_closed():
    catalog, sources, reviews = fixture()
    assert len(catalog) == len(reviews) == 54
    rule = next(x for x in reviews[SID]['requirements'] if x.get('operator') == 'not'
                and x.get('rule', {}).get('id') == RID)
    child = rule['rule']
    assert child['operator'] == 'one_of'
    assert child['field'] == 'nationality'
    assert child['expected'] == ['Australia', 'New Zealand']
    assert child['source_ids'] == ['src_griffith_vice_chancellor_international']
    assert child['evidence_reviewed'] is True
    validate_rule({**child, 'verified': True})
    assert get_actual_value({'nationality': 'Vietnam'}, child) == 'Vietnam'
    assert get_actual_value({}, child) is None
    assert reviews[SID]['automated_eligibility_allowed'] is True
    assert reviews[SID]['mandatory_requirements_exhaustive'] is True


@pytest.mark.parametrize('raw,canonical', [
    ('AU', 'Australia'), ('australia', 'Australia'), ('AUS', 'Australia'),
    ('NZ', 'New Zealand'), ('new zealand', 'New Zealand'), ('NZL', 'New Zealand'),
    ('Viet Nam', 'Vietnam')])
def test_country_aliases_are_canonicalized_not_eligibility_in_python(raw, canonical):
    assert canonicalize_nationality_label(raw) == canonical


@pytest.mark.skipif(shutil.which('swipl') is None, reason='SWI-Prolog required')
@pytest.mark.parametrize('country,expected', [
    ('Vietnam', 'satisfied'), ('Australia', 'violated'),
    ('au', 'violated'), ('NZ', 'violated'), (None, 'unknown'),
])
def test_actual_swi_prolog_decides_citizenship_not_and_missing(country, expected):
    catalog, sources, reviews = fixture()
    profile = {'nationality': country, 'degree_level': 'bachelor',
               'gpa': 6.5, 'gpa_scale': '7.0', 'is_full_time_study': True,
               'is_international_fee_paying': True,
               'meets_programme_entry_requirements': True,
               'is_griffith_excluded_programme': False,
               'has_programme_offer_by_deadline': True,
               'griffith_commencement_intake': '2027-T1',
               'is_new_commencing_student': True,
               'institutional_claims': {'griffith': {'has_griffith_vc_au_nz_citizenship': False}}}
    from backend.app.verified_evaluation_service import evaluate_documented_target
    released = next(a for a in catalog if a['id'] == SID)
    result = evaluate_documented_target(released, profile, 'scholarship', sources=sources)
    assert result['reasoning_engine'] == 'swi_prolog'
    assert result['status'] == expected
    assert result['evaluation_performed'] is True
    assert result['availability_checked'] is False


def test_no_duplicate_top_level_mandatory_predicates_across_full_catalog():
    """Keep AND/NOT policy conditions unique; nested conditional reuse is valid."""
    _, _, reviews = fixture()
    for scholarship_id, review in reviews.items():
        seen = {}
        for rule in review['requirements']:
            negate = rule.get('operator') == 'not'
            leaf = rule.get('rule') if negate else rule
            if not isinstance(leaf, dict) or leaf.get('operator') not in {
                    'equals', 'one_of', 'minimum', 'maximum'}:
                continue
            signature = (negate, leaf.get('field'), leaf.get('operator'),
                         json.dumps(leaf.get('expected'), sort_keys=True),
                         str(leaf.get('scale')))
            assert signature not in seen, (
                f"{scholarship_id}: duplicate mandatory fact "
                f"{seen.get(signature)} / {leaf.get('id')}")
            seen[signature] = leaf.get('id')
