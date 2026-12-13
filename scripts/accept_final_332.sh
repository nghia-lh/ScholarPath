#!/usr/bin/env bash
# Final automated acceptance candidate. No policy modifications, no automatic commits.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
# Keep one acceptance workflow across release candidates; version the outputs.
BATCH=${1:-332}
[[ "$BATCH" =~ ^[0-9]+$ ]] || { echo 'Batch must be numeric.' >&2; exit 1; }
PY=.venv/bin/python
# Invalidate previous success even if preflight fails.
rm -f "reports/AUTOMATED_ACCEPTANCE_${BATCH}_MAC.json" "reports/PLAYWRIGHT_${BATCH}_MAC.json"
BROWSER_REPORT="$(pwd -P)/reports/PLAYWRIGHT_${BATCH}_MAC.json"
for tool in swipl node npm curl lsof gitleaks; do
  command -v "$tool" >/dev/null || { echo "Missing required tool: $tool" >&2; exit 1; }
done
test -x "$PY" || { echo 'Install backend dependencies in .venv as described in README.md.' >&2; exit 1; }
for port in 8000 5173; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port is occupied. Stop the old server before acceptance." >&2; exit 1
  fi
done
swipl --version
"$PY" --version
node --version
npm --version
"$PY" -m pip check
# Reuse the full regression instead of running its focused subset twice.
"$PY" -m pytest -q -rs --junitxml=reports/PYTEST_${BATCH}_MAC.xml | tee reports/PYTEST_${BATCH}_MAC.log
"$PY" - "reports/PYTEST_${BATCH}_MAC.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root=ET.parse(sys.argv[1]).getroot()
counts={key:sum(int(s.attrib.get(key,0)) for s in root.iter('testsuite')) for key in ('tests','failures','errors','skipped')}
print('Backend regression:',counts)
if not counts['tests'] or any(counts[k] for k in ('failures','errors','skipped')):
    raise SystemExit('Full Mac regression did not complete without failed/skipped tests.')
PY
"$PY" -m backend.app.knowledge_base_validator > reports/KB_VALIDATOR_${BATCH}_MAC.json
"$PY" -m scripts.audit_mvp_release_1c4d235 --output reports/MVP_AUDIT_${BATCH}_MAC.json
"$PY" -m scripts.audit_final_traceability_304 --output reports/FINAL_TRACEABILITY_${BATCH}_MAC.json
"$PY" - "reports/FINAL_TRACEABILITY_${BATCH}_MAC.json" <<'PY'
import json,sys
from backend.app.verified_catalog import final_submission_ids
with open(sys.argv[1],encoding='utf-8') as f:
    report=json.load(f)
if (report.get('scholarship_ids') != final_submission_ids()
        or report.get('recorded_initial_review_trace_complete') is not True
        or report.get('structural_errors') != []):
    raise SystemExit('Recorded initial-policy evidence trace is incomplete.')
print('Recorded initial-policy evidence: 10/10; live exhaustive source coverage NOT certified.')
PY
"$PY" -m scripts.demo_mvp_prolog_1c4d235 --acceptance --output reports/MVP_PROLOG_ACCEPTANCE_${BATCH}.json
# Install from the existing lockfile; never automatically rewrite dependencies.
(cd frontend; npm ci; node --test --test-reporter=tap tests/*.test.mjs | tee ../reports/FRONTEND_TESTS_${BATCH}_MAC.log; ../.venv/bin/python ../scripts/validate_release_evidence_334.py --node-tap ../reports/FRONTEND_TESTS_${BATCH}_MAC.log; npm run build | tee ../reports/FRONTEND_BUILD_${BATCH}_MAC.log; npx playwright install chromium)
AUDIT=0
(cd frontend; npm audit --json > ../reports/NPM_AUDIT_${BATCH}_MAC.json) || AUDIT=$?
BP=''; FP=''
cleanup() {
  if [[ -n "$FP" ]]; then kill "$FP" 2>/dev/null || true; fi
  if [[ -n "$BP" ]]; then kill "$BP" 2>/dev/null || true; fi
}
trap cleanup EXIT
"$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 > reports/BACKEND_${BATCH}_LOCAL.log 2>&1 &
BP=$!
# Launch Vite directly so cleanup terminates the actual listening process.
(cd frontend; exec node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort) > reports/FRONTEND_${BATCH}_LOCAL.log 2>&1 &
FP=$!
for i in {1..60}; do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1 && curl -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:8000/api/health | "$PY" -c 'import json,sys; d=json.load(sys.stdin); assert d["prolog_available"] is True,d; print(d)'
curl -fsS http://127.0.0.1:5173/ >/dev/null
BROWSER=0
(cd frontend; unset PLAYWRIGHT_JSON_ONLY_FAILURES; SCHOLARPATH_URL=http://127.0.0.1:5173 PLAYWRIGHT_JSON_OUTPUT_FILE="$BROWSER_REPORT" npx playwright test '.*\.browser\.spec\.mjs$' --workers=1 --max-failures=0 --reporter=list,json | tee ../reports/PLAYWRIGHT_${BATCH}_MAC.log) || BROWSER=$?
if [[ "$BROWSER" == 0 ]]; then
  "$PY" -m scripts.validate_release_evidence_334 "reports/PLAYWRIGHT_${BATCH}_MAC.json" || BROWSER=$?
fi
SECURITY=0
gitleaks dir . --redact --no-banner --report-path reports/GITLEAKS_${BATCH}_MAC.json || SECURITY=$?
if [[ "$SECURITY" != 0 ]]; then
  "$PY" - "reports/GITLEAKS_${BATCH}_MAC.json" <<'PYSEC'
import json, sys
from pathlib import Path
try:
    rows = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('invalid report')
    for row in rows:
        print('Finding:', json.dumps({k: row.get(k) for k in ('RuleID','File','StartLine')}, ensure_ascii=True))
except (OSError, ValueError, AttributeError):
    print('Gitleaks report unavailable or malformed; inspect scan failure.')
PYSEC
fi
printf 'Browser exit: %s; npm audit exit: %s; Gitleaks exit: %s\n' "$BROWSER" "$AUDIT" "$SECURITY" | tee reports/ACCEPTANCE_GATES_${BATCH}_MAC.log
if [[ "$BROWSER" != 0 || "$AUDIT" != 0 || "$SECURITY" != 0 ]]; then
  echo 'Final automated gates incomplete; inspect reports.' >&2; exit 1
fi
# Only write the success marker after every automated gate has actually passed.
"$PY" - "$BATCH" <<'PYREPORT'
import json, sys, subprocess
from pathlib import Path
from datetime import datetime, timezone
batch=sys.argv[1]
# A working-directory run is allowed, but only an unchanged Git commit can
# be associated with clean-clone evidence. Git-less exports remain unbound.
def git_output(*args):
    result=subprocess.run(['git', *args], text=True, capture_output=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None
try:
    revision=git_output('rev-parse','--verify','HEAD')
    clean=revision is not None and git_output('status','--porcelain','--untracked-files=all') == ''
except OSError:
    revision=None
    clean=False
report={"batch":batch,"automated_gates_passed":True,
        "completed_at_utc":datetime.now(timezone.utc).isoformat(),
        "source_revision":revision,"source_tree_clean":clean,
        "full_policy_coverage_certified":False,
        "paper_consistency_certified":False,
        "remote_delivery_certified":False}
Path(f"reports/AUTOMATED_ACCEPTANCE_{batch}_MAC.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
PYREPORT
echo "BATCH ${BATCH} AUTOMATED ACCEPTANCE: PASS"
echo 'Not a full policy-coverage certificate. Clean-clone verification, official policy scope review, paper/README consistency and GitHub delivery still require separate confirmation.'
