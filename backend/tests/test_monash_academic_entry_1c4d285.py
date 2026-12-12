import shutil
import pytest
from backend.app import research_it_2027_initial_release as au


def profile(degree='phd', **overrides):
    route = au.POLICIES[au.MONASH] if degree == 'phd' else au.MASTER_ROUTES[au.MONASH]
    return dict({'degree_level': degree, 'research_entry_cycle': '2027',
                 'selected_verified_programme_id': route['programme_id'],
                 'monash_prior_degree_type': 'bachelor', 'monash_prior_degree_years': 4,
                 'monash_prior_relevant_discipline': True, 'monash_prior_research_project': True,
                 'monash_prior_honours_equivalence': 'H2A', 'monash_grc_equivalence_confirmed': False}, **overrides)


@pytest.mark.parametrize('degree,grades',[('phd',['H1','H2A']),('research_master',['H1','H2A','H2B_65_plus'])])
def test_rules_and_source(degree,grades,monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert sources == {au.MONASH_ACADEMIC_SOURCE_ID}
        tree=rules[0]; assert tree['operator']=='any'
        b,m,g=tree['rules']; assert b['operator']==m['operator']=='all'
        assert b['rules'][1]['expected']==4 and m['rules'][1]['expected']==.25
        assert b['rules'][-1]['expected']==m['rules'][-1]['expected']==grades
        assert g['field']=='monash_grc_equivalence_confirmed'
        assert resolver(facts,g) is False
        assert resolver(facts,b['rules'][1]) == 4
        return {'reasoning_engine':'swi_prolog','status':'satisfied','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_monash_it_academic_entry(profile(degree))
    assert out['status']=='satisfied' and out['overall_admission_eligibility']=='unknown'
    assert out['overall_scholarship_eligibility']=='unknown'


def test_malformed_and_no_gpa_equivalence(monkeypatch):
    def inspect(rules,facts,resolver,sources):
        assert facts['monash_prior_degree_years'] is None
        assert facts['monash_prior_honours_equivalence'] is None
        assert facts['monash_grc_equivalence_confirmed'] is None
        return {'reasoning_engine':'swi_prolog','status':'unknown','conditions':[{}]}
    monkeypatch.setattr(au,'evaluate_verified_tree',inspect)
    out=au.evaluate_monash_it_academic_entry(profile(monash_prior_degree_years=True,monash_prior_honours_equivalence='3.9/4',monash_grc_equivalence_confirmed='true',gpa=4))
    assert out['status']=='unknown'


@pytest.mark.parametrize('overrides',[{'research_entry_cycle':'2026'},{'target_degree_level':'bachelor'},{'selected_verified_programme_id':'unverified'}])
def test_scope(overrides,monkeypatch):
    monkeypatch.setattr(au,'evaluate_verified_tree',lambda *a,**k: pytest.fail('out-of-scope must not evaluate'))
    assert au.evaluate_monash_it_academic_entry(profile(**overrides))['status']=='unknown'


def test_source_fail_closed(monkeypatch):
    monkeypatch.setattr(au.verified_catalog,'get_verified_sources',lambda:[])
    monkeypatch.setattr(au,'evaluate_verified_tree',lambda *a,**k: pytest.fail('missing official source'))
    assert au.evaluate_monash_it_academic_entry(profile())['reason']=='unverified_academic_source'


@pytest.mark.skipif(shutil.which('swipl') is None, reason='Requires real SWI-Prolog')
@pytest.mark.parametrize('degree,overrides,expected',[
    ('phd',{},'satisfied'),
    ('phd',{'monash_prior_honours_equivalence':'H2B_65_plus'},'violated'),
    ('research_master',{'monash_prior_honours_equivalence':'H2B_65_plus'},'satisfied'),
    ('phd',{'monash_prior_degree_years':3},'violated'),
    ('phd',{'monash_prior_degree_years':3,'monash_grc_equivalence_confirmed':True},'satisfied'),
    ('phd',{'monash_prior_degree_years':3,'monash_grc_equivalence_confirmed':None},'unknown'),
    ('phd',{'monash_prior_degree_type':'master','monash_prior_research_fte_year_fraction':.25},'satisfied'),
    ('phd',{'monash_prior_degree_type':'master','monash_prior_research_fte_year_fraction':.24},'violated'),
    ('phd',{'monash_prior_degree_type':'master','monash_prior_research_fte_year_fraction':None},'unknown'),
])
def test_real_prolog(degree,overrides,expected):
    out=au.evaluate_monash_it_academic_entry(profile(degree,**overrides))
    assert out['status']==expected and out['reasoning_engine']=='swi_prolog'
    assert out['overall_admission_eligibility']=='unknown' and out['overall_scholarship_eligibility']=='unknown'
