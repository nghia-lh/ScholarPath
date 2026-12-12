"""NUS admission must send comparable declared scores, not invented conversions."""
import pytest
from backend.app import nus_computing_admission_preview as m
from backend.tests.test_nus_computing_admission_scope_1c4d230 import data, CS

@pytest.mark.parametrize('field,values,expected', [
    ('ielts_overall',[99, 6.5],6.5),
    ('ielts_overall',[9.5, 6.25],None),
    ('toefl_ibt',[150, 90, 4.5],90),
    ('toefl_ibt',[4.5, 121, 90.5],None),
])
def test_comparable_certificate_facts(monkeypatch,field,values,expected):
    _, programmes, sources, _ = data()
    def capture(rules, facts, resolve, trusted):
        assert resolve(facts, {'field':field}) == expected
        return {'status':'unknown','conditions':[], 'reasoning_engine':'swi_prolog'}
    monkeypatch.setattr(m,'evaluate_verified_tree',capture)
    test = 'IELTS Academic' if field=='ielts_overall' else 'TOEFL iBT'
    result=m.preview_nus_computing_admission({'selected_verified_programme_id':CS,'language_certificates':[{'certificate':test,'score':v} for v in values]}, programmes,sources)
    assert result['overall_scholarship_eligibility']=='unknown'

@pytest.mark.parametrize('field,value', [('ielts_overall',10),('toefl_ibt',121),('toefl_ibt',4.5)])
def test_invalid_scalar_not_sent_to_prolog(monkeypatch,field,value):
    _, programmes, sources, _ = data()
    def capture(rules,facts,resolve,trusted):
        assert resolve(facts,{'field':field}) is None
        return {'status':'unknown','conditions':[],'reasoning_engine':'swi_prolog'}
    monkeypatch.setattr(m,'evaluate_verified_tree',capture)
    m.preview_nus_computing_admission({'selected_verified_programme_id':CS,field:value},programmes,sources)
