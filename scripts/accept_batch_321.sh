#!/usr/bin/env bash
# Batch 321: fail closed on acceptance, preserve the initial-policy scope.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
for port in 8000 5173; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port occupied; stop the old server before running acceptance." >&2
    exit 1
  fi
done
command -v swipl >/dev/null || brew install swi-prolog
swipl --version
command -v npm >/dev/null
node --version
node -e 'const [a,b]=process.versions.node.split(".").map(Number); if(!((a===20&&b>=19)||(a===22&&b>=13)||a>=24)) console.warn("Unsupported Node version for existing ESLint dependencies; use a compatible LTS (e.g. Node 24).")'
test -x .venv/bin/python || python3 -m venv .venv
PY=.venv/bin/python
"$PY" -m pip install -r backend/requirements.txt
"$PY" -m pytest backend/tests/test_master_integration_321.py backend/tests/test_master_integration_320.py backend/tests/test_fact_integration_319.py -v
"$PY" -m pytest -q | tee reports/PYTEST_321_MAC.log
"$PY" -m backend.app.knowledge_base_validator | tee reports/KB_VALIDATOR_321_MAC.log
"$PY" -m scripts.audit_mvp_release_1c4d235 --output reports/MVP_AUDIT_321_MAC.json
"$PY" -m scripts.audit_final_traceability_304 --output reports/FINAL_TRACEABILITY_321_MAC.json
"$PY" -m scripts.demo_mvp_prolog_1c4d235 --acceptance --output reports/MVP_PROLOG_ACCEPTANCE_321_MAC.json
# Resolve advisories using the real registry, without force or fabricated hashes.
# The installed patch intentionally does not supply a speculative lockfile.
AUDIT=0
(
  cd frontend
  npm audit fix --package-lock-only --ignore-scripts > ../reports/NPM_FIX_321_MAC.log 2>&1 || cat ../reports/NPM_FIX_321_MAC.log
  npm ci
  npm ls cross-spawn minimatch --all | tee ../reports/NPM_VERSIONS_321_MAC.log
  if npm audit --json > ../reports/NPM_AUDIT_321_MAC.json; then
    echo 'Dependency audit: PASS' | tee ../reports/NPM_GATE_321_MAC.log
  else
    echo 'Dependency audit: NOT PASSED' | tee ../reports/NPM_GATE_321_MAC.log
    npm audit || true
  fi
  node --test tests/*.test.mjs | tee ../reports/FRONTEND_TESTS_321_MAC.log
  npm run build | tee ../reports/FRONTEND_BUILD_321_MAC.log
  npx playwright install chromium
)
if ! grep -qx 'Dependency audit: PASS' reports/NPM_GATE_321_MAC.log; then AUDIT=1; fi
"$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 > reports/BACKEND_321_LOCAL.log 2>&1 &
BP=$!
FP=''
trap 'kill "$BP" 2>/dev/null || true; if [[ -n "$FP" ]]; then kill "$FP" 2>/dev/null || true; fi' EXIT
(cd frontend; exec npm run dev -- --host 127.0.0.1 --port 5173 --strictPort) > reports/FRONTEND_321_LOCAL.log 2>&1 &
FP=$!
for i in {1..60}; do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1 && curl -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:8000/api/health | "$PY" -c 'import json,sys; d=json.load(sys.stdin); assert d["prolog_available"] is True,d; print(d)'
curl -fsS http://127.0.0.1:5173/ >/dev/null
BROWSER=0
(cd frontend; SCHOLARPATH_URL=http://127.0.0.1:5173 npx playwright test '.*\.browser\.spec\.mjs$' --workers=1 --max-failures=0 --reporter=list | tee ../reports/PLAYWRIGHT_321_MAC.log) || BROWSER=$?
SECURITY=0
if command -v gitleaks >/dev/null; then
  gitleaks dir . --redact --no-banner --report-path reports/GITLEAKS_321_MAC.json || SECURITY=$?
else
  echo 'Security gate NOT RUN: brew install gitleaks' >&2
  SECURITY=1
fi
printf 'Browser exit: %s; npm audit exit flag: %s; Gitleaks exit: %s\n' "$BROWSER" "$AUDIT" "$SECURITY" | tee reports/ACCEPTANCE_GATES_321_MAC.log
if [[ "$BROWSER" != 0 || "$AUDIT" != 0 || "$SECURITY" != 0 ]]; then
  echo 'Acceptance incomplete; review logs before release.' >&2
  exit 1
fi
echo 'Automated gates completed. Review evidence scope and final DoD separately.'
