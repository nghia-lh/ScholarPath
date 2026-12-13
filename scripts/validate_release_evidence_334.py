"""Validate the Playwright JSON report, without inventing a successful run."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def validate_browser_report(report: object) -> dict[str, int]:
    if not isinstance(report, dict) or not isinstance(report.get('stats'), dict):
        raise ValueError('Missing Playwright statistics')
    stats = report['stats']
    keys = ('expected', 'unexpected', 'flaky', 'skipped')
    if any(type(stats.get(key)) is not int or stats[key] < 0 for key in keys):
        raise ValueError('Invalid Playwright test counts')
    if stats['expected'] == 0 or any(stats[key] for key in keys[1:]):
        raise ValueError('Browser acceptance requires executed tests, no failures, skips or flaky results')
    if report.get('errors') != []:
        raise ValueError('Playwright reported errors or omitted error summary')
    # An expected failure is not a passing end-to-end test. Validate each test,
    # including nested describe blocks, and reconcile it against the totals.
    def visit(suites):
        if not isinstance(suites, list):
            raise ValueError('Invalid Playwright suites')
        for suite in suites:
            if not isinstance(suite, dict):
                raise ValueError('Invalid Playwright suite')
            specs = suite.get('specs', [])
            if not isinstance(specs, list):
                raise ValueError('Invalid Playwright specs')
            for spec in specs:
                if not isinstance(spec, dict) or not isinstance(spec.get('tests'), list) or not spec['tests']:
                    raise ValueError('Invalid Playwright spec tests')
                for test in spec['tests']:
                    if not isinstance(test, dict) or test.get('expectedStatus') != 'passed' or test.get('status') != 'expected':
                        raise ValueError('A browser case did not pass normally')
                    runs = test.get('results')
                    if not isinstance(runs, list) or len(runs) != 1 or not isinstance(runs[0], dict) or runs[0].get('status') != 'passed':
                        raise ValueError('A browser case was not executed successfully exactly once')
                    yield 1
            yield from visit(suite.get('suites', []))
    if sum(visit(report.get('suites'))) != stats['expected']:
        raise ValueError('Browser counts do not match executed test records')
    return {key: stats[key] for key in keys}


def validate_node_tap_report(report: str) -> dict[str, int]:
    # Node's TAP reporter emits top-level summaries as unindented '# key N'.
    # Nested diagnostic text is not accepted as the final summary.
    fields = ('tests', 'pass', 'fail', 'cancelled', 'skipped', 'todo')
    counts = {}
    for key in fields:
        matches = re.findall(r'^# ' + key + r' ([0-9]+)\s*$', report, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError(f'Missing or ambiguous Node TAP count: {key}')
        counts[key] = int(matches[0])
    if counts['tests'] <= 0 or counts['pass'] != counts['tests'] or any(counts[k] for k in fields[2:]):
        raise ValueError('Frontend acceptance requires all Node tests to pass without skips, todos or cancellations')
    return counts


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == '--node-tap':
        try:
            counts = validate_node_tap_report(Path(sys.argv[2]).read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            print(f'Frontend evidence rejected: {exc}', file=sys.stderr)
            return 1
        print('Executed frontend unit tests:', counts)
        return 0
    if len(sys.argv) != 2:
        print('Usage: python -m scripts.validate_release_evidence_334 REPORT.json', file=sys.stderr)
        return 2
    try:
        counts = validate_browser_report(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
    except (OSError, ValueError) as exc:
        print(f'Browser evidence rejected: {exc}', file=sys.stderr)
        return 1
    print('Executed browser tests:', counts)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
