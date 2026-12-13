"""Invoke SWI-Prolog without accepting arbitrary Prolog code from clients."""
import json, shutil, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'prolog' / 'core' / 'engine.pl'


def evaluate_requirements(requirements: list, profile: dict) -> dict:
    if not shutil.which('swipl'):
        # No Python eligibility fallback: fail closed with no decision.
        # The reference evaluator in engine.py is only for synthetic tests.
        checks = [
            {'id': rule.get('id', 'invalid_requirement') if isinstance(rule, dict)
             else 'invalid_requirement', 'status': 'unknown'}
            for rule in (requirements if isinstance(requirements, list) else [])
        ]
        return {
            'status': 'unknown',
            'checks': checks,
            'missing_or_failed': [check['id'] for check in checks],
            'reasoning_engine': 'unavailable',
            'reason': 'swi_prolog_not_installed',
        }
    try:
        payload = json.dumps({'requirements': requirements, 'profile': profile}, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('Prolog input must be finite JSON data') from exc
    try:
        result = subprocess.run(['swipl','-q','-s',str(SCRIPT),'-g','main','-t','halt'],input=payload,
                                text=True,capture_output=True,timeout=8,check=False)
    except (subprocess.TimeoutExpired, OSError, UnicodeError) as exc:
        raise RuntimeError('SWI-Prolog execution unavailable or timed out') from exc
    if result.returncode:
        raise RuntimeError('SWI-Prolog evaluation failed')
    try:
        reply = json.loads(result.stdout)
    except (ValueError, TypeError) as exc:
        raise RuntimeError('SWI-Prolog returned invalid JSON') from exc
    if not isinstance(reply, dict):
        raise RuntimeError('SWI-Prolog returned an invalid response envelope')
    return {**reply, 'reasoning_engine': 'swi_prolog'}
