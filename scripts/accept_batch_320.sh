#!/usr/bin/env bash
# Run from the repository root after installing the cumulative patch.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reports
command -v swipl >/dev/null || brew install swi-prolog
swipl --version
command -v python3 >/dev/null
command -v npm >/dev/null
test -x .venv/bin/python || python3 -m venv .venv
PY=.venv/bin/python
"$PY" -m pip install -r backend/requirements.txt
"$PY" -m pytest backend/tests/test_master_integration_320.py backend/tests/test_fact_integration_319.py -v
"$PY" -m pytest -q | tee reports/PYTEST_320_MAC.log
"$PY" -m backend.app.knowledge_base_validator | tee reports/KB_VALIDATOR_320_MAC.log
"$PY" -m scripts.audit_mvp_release_1c4d235 --output reports/MVP_AUDIT_320_MAC.json
"$PY" -m scripts.audit_final_traceability_304 --output reports/FINAL_TRACEABILITY_320_MAC.json
"$PY" -m scripts.demo_mvp_prolog_1c4d235 --acceptance --output reports/MVP_PROLOG_ACCEPTANCE_320_MAC.json
(cd frontend; npm ci; node --test tests/*.test.mjs | tee ../reports/FRONTEND_TESTS_320_MAC.log; npm run build | tee ../reports/FRONTEND_BUILD_320_MAC.log; npx playwright install chromium)
# Refuse to test against another running instance.
for port in 8000 5173; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $port already occupied; stop the existing process and rerun." >&2; exit 1
  fi
done
"$PY" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 > reports/BACKEND_320_LOCAL.log 2>&1 &
BP=$!
FP=''
trap 'kill "$BP" 2>/dev/null || true; if [[ -n "$FP" ]]; then kill "$FP" 2>/dev/null || true; fi' EXIT
(cd frontend; exec npm run dev -- --host 127.0.0.1 --port 5173 --strictPort) > reports/FRONTEND_320_LOCAL.log 2>&1 &
FP=$!
for i in {1..60}; do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1 && curl -fsS http://127.0.0.1:5173/ >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:8000/api/health | "$PY" -c 'import json,sys; d=json.load(sys.stdin); assert d["prolog_available"] is True,d; print(d)'
curl -fsS http://127.0.0.1:5173/ >/dev/null
(cd frontend; SCHOLARPATH_URL=http://127.0.0.1:5173 npx playwright test tests --workers=1 | tee ../reports/PLAYWRIGHT_320_MAC.log)
# Keep scanner output redacted; a nonzero status requires review, not auto-whitelisting.
if command -v gitleaks >/dev/null; then
  gitleaks dir . --redact --no-banner --report-path reports/GITLEAKS_320_MAC.json
else
  echo 'Security gate NOT run: install gitleaks (brew install gitleaks) and rerun scanner.' >&2
fi
echo 'Commands completed. Review skips, audit reports, browser results and remaining DoD gates before release.'
