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
    payload = json.dumps({'requirements':requirements,'profile':profile})
    result = subprocess.run(['swipl','-q','-s',str(SCRIPT),'-g','main','-t','halt'],input=payload,
                            text=True,capture_output=True,timeout=8,check=False)
    if result.returncode:
        raise RuntimeError('SWI-Prolog evaluation failed: '+result.stderr[-800:])
    return {**json.loads(result.stdout),'reasoning_engine':'swi_prolog'}
