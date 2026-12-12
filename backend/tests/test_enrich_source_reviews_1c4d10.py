import copy
import json
from pathlib import Path
import sys
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from enrich_source_reviews_1c4d10 import update
from backend.app.requirement_normalizer import normalize_all


def fixtures():
    def read(path): return json.loads((ROOT / path).read_text(encoding='utf-8'))
    return (read('data/verified/scholarships.json'), read('data/verified/sources.json'),
            read('reports/requirement_reviews.json'), read('data/review/provider_findings_1c4d10.json'))


def test_all54_preserved():
    c, s, r, e = fixtures()
    out, _ = update(c, s, r, e)
    assert set(out) == {x['id'] for x in c}
    assert len(out) == 54


def test_all_unchanged_except_explicit_targets():
    c, s, r, e = fixtures()
    out, _ = update(c, s, r, e)
    assert all(out[sid] == record for sid, record in r.items() if sid not in e['scholarships'])


def test_idempotent():
    c, s, r, e = fixtures()
    once, _ = update(c, s, r, e)
    twice, changed = update(c, s, once, e)
    assert once == twice and changed == []


def test_no_auto_activation_even_after_normalization():
    c, s, r, e = fixtures()
    out, _ = update(c, s, r, e)
    normalized = normalize_all(c, s, out)
    assert normalized['status_counts'] == {'incomplete_review': 44, 'ready_for_human_release_review': 10}
    assert all(not x['eligibility_automation_activated'] for x in normalized['scholarships'])
    assert all(not out[sid]['automated_eligibility_allowed'] for sid in e['scholarships'])


def test_deakin_exception_is_not_fabricated_conversion():
    c, s, r, e = fixtures()
    out, _ = update(c, s, r, e)
    d = out['deakin_international_20_merit']
    assert any('60%' in x['statement'] and 'India' in x['statement'] for x in d['research_findings'])
    # Undergraduate and Indian-resident postgraduate alternatives are staged,
    # but the scholarship is not released and scale conversion remains forbidden.
    branches=[x for x in d['requirements'] if x['operator']=='conditional']
    assert len(branches)==2
    assert branches[0]['condition']['expected']=='bachelor'
    assert branches[0]['rule']['expected']==65
    assert branches[1]['rule']['operator']=='any'
    assert not d['mandatory_requirements_exhaustive']
    assert any('conversion' in x['statement'] for x in d['research_findings'])


def test_bad_id_rejected():
    c, s, r, e = fixtures()
    e = copy.deepcopy(e)
    e['scholarships']['invented'] = e['scholarships'].pop('oxford_reach_undergraduate')
    with pytest.raises(ValueError, match='Unrecognized scholarship'):
        update(c, s, r, e)


def test_signed_off_rejected():
    c, s, r, e = fixtures()
    r = copy.deepcopy(r)
    r['oxford_reach_undergraduate']['mandatory_requirements_exhaustive'] = True
    with pytest.raises(ValueError, match='signed-off'):
        update(c, s, r, e)
