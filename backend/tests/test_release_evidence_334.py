import copy
import pytest
from scripts.validate_release_evidence_334 import validate_browser_report


def sample():
    return {'stats': {'expected': 1, 'unexpected': 0, 'flaky': 0, 'skipped': 0}, 'errors': [],
            'suites': [{'suites': [{'specs': [{'tests': [{'expectedStatus': 'passed', 'status': 'expected', 'results': [{'status': 'passed'}]}]}]}]}]}


def test_valid_nested_browser_report():
    assert validate_browser_report(sample())['expected'] == 1


@pytest.mark.parametrize('key,value', [('expected',0),('expected',2),('expected',True),('skipped',1),('flaky',1),('unexpected',1)])
def test_bad_statistics(key,value):
    report=sample(); report['stats'][key]=value
    with pytest.raises(ValueError): validate_browser_report(report)


@pytest.mark.parametrize('change', [{'expectedStatus':'failed'}, {'status':'skipped'}, {'results':[]}, {'results':[{'status':'failed'}]}, {'results':[{'status':'failed'},{'status':'passed'}]}])
def test_expected_failure_skip_or_retry_cannot_pass(change):
    report=copy.deepcopy(sample()); report['suites'][0]['suites'][0]['specs'][0]['tests'][0].update(change)
    with pytest.raises(ValueError): validate_browser_report(report)


def test_research_output_comparison_is_descriptive_only():
    from backend.app.staged_what_if import research_publication_comparison
    before = {'degree_level':'phd','research_papers':[]}
    after = {**before,'research_papers':[{'title':'Hypothetical study','status':'accepted'}]}
    report=research_publication_comparison(before, after)
    assert report['baseline_counts']['research_papers_published_count']==0
    assert report['scenario_counts']['research_papers_accepted_count']==1
    assert report['scenario_counts']['research_papers_published_count']==0
    assert report['selection_determined'] is False and report['eligibility_inferred_from_counts'] is False
    assert before['research_papers']==[]
    assert research_publication_comparison(before,before) is None
    assert research_publication_comparison({**before,'degree_level':'bachelor'},{**after,'degree_level':'bachelor'}) is None


def test_research_output_conflicts_stay_unknown():
    from backend.app.staged_what_if import research_publication_comparison
    paper={'title':'Hypothetical paper','status':'published'}
    before={'degree_level':'research_master','research_papers':[paper]}
    after={**before,'research_papers':[paper,{**paper,'title':' hypothetical  paper '}]}
    report=research_publication_comparison(before,after)
    assert report['scenario_counts'] is None
    assert report['baseline_counts']['research_papers_published_count']==1


def test_node_tap_rejects_incomplete_or_ambiguous_execution():
    from scripts.validate_release_evidence_334 import validate_node_tap_report
    good = "TAP version 13\n1..86\n# tests 86\n# suites 0\n# pass 86\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n# duration_ms 100\n"
    assert validate_node_tap_report(good)['pass'] == 86
    for bad in (good.replace('# pass 86', '# pass 85'), good.replace('# skipped 0', '# skipped 1'),
                good.replace('# todo 0', '# todo 1'), good.replace('# cancelled 0', '# cancelled 1'),
                good.replace('# fail 0', '# fail 1'), good.replace('# tests 86', '# tests 0'),
                good.replace('# pass 86\n', ''), good + '# pass 86\n'):
        with pytest.raises(ValueError):
            validate_node_tap_report(bad)
