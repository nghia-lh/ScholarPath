"""Review 2027 GUPRS/GUIPRS scope and funding without creating eligibility.

Primary source: Griffith University official GUPRS/GUIPRS 2027 Conditions
and Griffith's packaged fee-offset application guidance.
"""
import copy
import json
from pathlib import Path

import pytest

from backend.app.requirement_normalizer import normalize_review
from scripts.report_mvp_readiness import summarize

ROOT = Path(__file__).resolve().parents[2]
GUPRS = 'griffith_guprs'
GUIPRS = 'griffith_guiprs'


def load():
    get = lambda filename: json.loads((ROOT / filename).read_text(encoding='utf8'))
    return ({x['id']: x for x in get('data/verified/scholarships.json')},
            get('reports/requirement_reviews.json'), get('data/verified/sources.json'))


def leaves(nodes):
    for node in nodes:
        op = node.get('operator')
        if op in ('all', 'any', 'at_least'):
            yield from leaves(node['rules'])
        elif op in ('not', 'conditional'):
            if op == 'conditional':
                yield from leaves([node['condition']])
            yield from leaves([node['rule']])
        else:
            yield node


def test_standard_2027_griffith_umbrella_hdr_routes_reviewed_but_special_allocations_block_release():
    awards, reviews, sources = load()
    for sid in (GUIPRS, GUPRS):
        r = reviews[sid]
        assert r['programme_routes_reviewed'] is True
        assert r['mandatory_requirements_exhaustive'] is True
        assert r['automated_eligibility_allowed'] is True
        assert awards[sid]['eligibility_rules']
        assert awards[sid]['verification']['eligibility_automation_ready'] is True
        assert not r['unresolved_mandatory_requirements']
        normalized = normalize_review(awards[sid], r, sources)
        assert normalized['status'] == 'ready_for_human_release_review'
        assert normalized['eligibility_blocking_finding_count'] == 0
        assert normalized['proposed_eligibility_rules']
    ready = summarize()
    assert ready['groups']['primary']['fully_verified'] == 10
    for sid in (GUIPRS, GUPRS):
        row = next(x for x in ready['groups']['primary']['per_scholarship'] if x['id'] == sid)
        assert row['findings'] == 0
        assert row['remaining_release_gates'] == []


def test_guprs_2027_all_mandatory_policy_observations_link_existing_source_reviewed_leaves():
    awards, reviews, sources = load()
    r = reviews[GUPRS]
    rule_by_id = {x['id']: x for x in leaves(r['requirements'])}
    reviewed_ids = set()
    for finding in r['research_findings']:
        if finding['kind'] != 'mandatory':
            continue
        assert finding['mapping_status'] == 'mapped_to_reviewed_rule'
        assert finding['requirement_id'] in finding['mapped_requirement_ids']
        assert finding['source_ids'] == ['src_griffith_guprs']
        for rid in finding['mapped_requirement_ids']:
            leaf = rule_by_id[rid]  # Every OR alternative must exist.
            assert leaf['source_ids'] == finding['source_ids']
            assert leaf['evidence_reviewed'] is True
            assert leaf['evidence_locator'] and leaf['evidence_excerpt']
            reviewed_ids.add(rid)
    assert len(reviewed_ids) >= 11
    normalized = normalize_review(awards[GUPRS], r, sources)
    assert not any(link['eligibility_blocking'] for link in normalized['finding_links'])
    assert normalized['status'] == 'ready_for_human_release_review'  # Still not a release.


def test_guprs_applicant_language_documents_not_promoted_to_hard_eligibility():
    _, reviews, _ = load()
    r = reviews[GUPRS]
    app = next(x for x in r['research_findings'] if 'English-language proficiency' in x['statement'])
    assert app['kind'] == 'application_route'
    assert 'does not request an uploaded document' in app['statement'].lower()
    assert all('upload' not in str(x.get('field', '')).lower() for x in leaves(r['requirements']))


def test_guprs_2027_source_scope_cannot_be_faked_by_mapping_status():
    awards, reviews, sources = load()
    modified = copy.deepcopy(reviews[GUPRS])
    mandatory = next(x for x in modified['research_findings'] if x['kind'] == 'mandatory')
    mandatory['source_ids'] = ['src_griffith_guiprs']
    result = normalize_review(awards[GUPRS], modified, sources)
    matching = result['finding_links'][0]
    assert matching['eligibility_blocking'] is True
    assert 'finding_claim_source_mismatch' in matching['problems']
    assert result['status'] == 'incomplete_review'


def test_packaged_guiprs_funding_route_is_not_automatic_combination():
    awards, reviews, sources = load()
    official = next(x['url'] for x in sources if x['id'] == 'src_griffith_guprs')
    assert official == 'https://www.griffith.edu.au/research-study/scholarships/guprs'
    for sid in (GUIPRS, GUPRS):
        f = awards[sid]['funding_details']
        package = f['packaged_guiprs_application_route']
        assert package['official_source_id'] == 'src_griffith_guprs'
        assert package['minimum_independent_living_support_aud_per_year'] == 39000
        assert package['griffith_guprs_stipend_2027_aud_per_year'] == 38500
        assert package['automatic_package_eligibility'] is False
        assert package['not_universal_guiprs_eligibility'] is True
        assert package['requires_actual_approved_sponsorship_and_eligibility_review'] is True
        note = reviews[sid]['policy_family_reviews']['griffith_2027_packaged_guiprs_funding_guard_1c4d180']
        assert note['source_id'] == 'src_griffith_guprs'
        assert note['official_url'] == official
        assert note['do_not_auto_combine_or_auto_reject'] is True
    assert awards[GUPRS]['funding_details']['tuition']['coverage'] == 'not_covered_by_this_award'
    assert awards[GUIPRS]['funding_details']['living_support']['coverage'] == 'not_included_in_this_award'
    assert 38500 < 39000


@pytest.mark.parametrize('sid', [GUPRS, GUIPRS])
def test_only_standard_nonreleased_rules_are_staged(sid):
    awards, reviews, sources = load()
    normalized = normalize_review(awards[sid], reviews[sid], sources)
    assert awards[sid]['eligibility_rules']
    assert normalized['proposed_eligibility_rules']
    assert normalized['status'] == 'ready_for_human_release_review'
