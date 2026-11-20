"""Invoke SWI-Prolog without accepting arbitrary Prolog code from clients."""
import json, shutil, subprocess
from pathlib import Path
from .engine import evaluate_set
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'prolog' / 'core' / 'engine.pl'


def evaluate_requirements(requirements: list, profile: dict) -> dict:
    if not shutil.which('swipl'):
        return {**evaluate_set(requirements, profile), 'reasoning_engine':'python_reference_fallback'}
    payload = json.dumps({'requirements':requirements,'profile':profile})
    result = subprocess.run(['swipl','-q','-s',str(SCRIPT),'-g','main','-t','halt'],input=payload,
                            text=True,capture_output=True,timeout=8,check=False)
    if result.returncode:
        raise RuntimeError('SWI-Prolog evaluation failed: '+result.stderr[-800:])
    return {**json.loads(result.stdout),'reasoning_engine':'swi_prolog'}
