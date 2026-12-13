"""Source-gated reference thresholds, and actual partial IELTS rule inputs."""
import shutil
import pytest
from backend.app import scholarship_academic_readiness as s

@pytest.mark.parametrize('code', s.COURSES)
def test_reference_and_partial_score_operands(code, monkeypatch):
    degree, awards, source, _, _ = s.COURSES[code]
    calls = []
    def capture(rules, facts, resolver, sources):
        calls.append((rules, facts, sources))
        return {'status':'unknown','reasoning_engine':'swi_prolog','conditions':[]}
    monkeypatch.setattr(s,'evaluate_verified_tree',capture)
    profile={'degree_level':degree,'language_certificates':[{'certificate':'IELTS Academic','score':'7.0'}]}
    result=s.evaluate_academic_readiness(sorted(awards)[0],profile,code)
    ref=result['ielts_academic_reference']
    assert ref['scope']=='reference_only_not_a_declared_certificate'
    assert source in ref['source_ids']
    assert ref['thresholds']==dict(zip(s.FIELDS,(6,)*5 if code=='deakin_cs' else (6.5,6,6,6,6)))
    rules,facts,_=calls[0]
    assert facts=={'language_report_1_score':7.0,**{f'language_report_1_{k}':None for k in s.FIELDS[1:]}}
    assert rules[0]['operator']=='any' and rules[0]['rules'][0]['operator']=='all'
    assert result['scholarship_verdict_changed'] is False
    assert result['overall_admission_eligibility']=='unknown'
    assert profile['language_certificates']==[{'certificate':'IELTS Academic','score':'7.0'}]

@pytest.mark.parametrize('certs',[[],[{'certificate':'IELTS General Training','score':9}]])
def test_reference_never_invents_a_certificate(certs,monkeypatch):
    calls=[]
    def capture(rules,facts,resolver,sources):
        calls.append(facts)
        return {'status':'unknown','reasoning_engine':'swi_prolog','conditions':[]}
    monkeypatch.setattr(s,'evaluate_verified_tree',capture)
    out=s.evaluate_academic_readiness('griffith_international_academic_merit',{'degree_level':'bachelor','language_certificates':certs},'1534')
    assert calls[0]=={'language_comparable_report':None}
    assert out['ielts_academic_reference']['thresholds']['score']==6.5
    assert out['language_score_component']['status']=='unknown'

@pytest.mark.skipif(not shutil.which('swipl'),reason='Real SWI-Prolog required')
@pytest.mark.parametrize('scores,expected,overall', [({'score':7},'unknown','satisfied'),({'score':5},'violated','violated'),({'score':7,'listening':7,'reading':7,'writing':7,'speaking':7},'satisfied','satisfied'),({'score':7,'listening':8,'reading':8,'writing':5,'speaking':7},'violated','satisfied')])
def test_real_partial_ielts(scores,expected,overall):
    out=s.evaluate_academic_readiness('griffith_international_academic_merit',{'degree_level':'bachelor','language_certificates':[{'certificate':'IELTS Academic',**scores}]},'1534')
    component=out['language_score_component']
    assert component['reasoning_engine']=='swi_prolog' and component['status']==expected
    def leaves(rows):
        for row in rows:
            if row.get('children'): yield from leaves(row['children'])
            else: yield row
    row=next(row for row in leaves(component['conditions']) if row['field']=='language_report_1_score')
    assert row['status']==overall
    assert out['scholarship_verdict_changed'] is False
