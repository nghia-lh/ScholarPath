#!/usr/bin/env bash
# Verify the committed snapshot in an isolated fresh clone. No push, no lockfile
# edits, no reuse of the original .venv, node_modules, images or local reports.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd -P)
BATCH=${1:-336}
MODE=${2:-local}
[[ "$MODE" == local || "$MODE" == origin ]] || { echo "Usage: $0 BATCH [local|origin]" >&2; exit 1; }
[[ $# -le 2 ]] || { echo "Too many arguments" >&2; exit 1; }
[[ "$BATCH" =~ ^[0-9]+$ ]] || { echo 'Batch must be numeric.' >&2; exit 1; }
for tool in git swipl node npm curl lsof gitleaks; do
  command -v "$tool" >/dev/null || { echo "Missing required tool: $tool" >&2; exit 1; }
done
PYTHON_BIN=${PYTHON_BIN:-python3}
command -v "$PYTHON_BIN" >/dev/null || { echo 'Python executable not found.' >&2; exit 1; }
if [[ -n $(git status --porcelain --untracked-files=all) ]]; then
  echo 'Commit the intended release files first. Refusing to certify a different or incomplete snapshot.' >&2; exit 1
fi
REV=$(git rev-parse --verify HEAD)
mkdir -p reports
OUT=$(mktemp -d "$ROOT/reports/CLEAN_ACCEPTANCE_${BATCH}_${REV:0:12}_XXXXXX")
SCRATCH=$(mktemp -d "${TMPDIR:-/tmp}/scholarpath-release.XXXXXX")
CLONE="$SCRATCH/repository"
cleanup() {
  local rc=$?
  trap - EXIT
  set +e
  if [[ -d "$CLONE/reports" ]]; then
    # All generated results are local. Do not copy the versioned review database.
    for f in "$CLONE"/reports/*; do
      [[ -f "$f" && "${f##*/}" != requirement_reviews.json ]] || continue
      cp "$f" "$OUT/" || rc=1
    done
  fi
  printf '%s\n' "$rc" > "$OUT/exit_code.txt" || rc=1
  rm -rf "$SCRATCH" || rc=1
  echo "Clean acceptance evidence: $OUT"
  exit "$rc"
}
trap cleanup EXIT
printf '%s\n' "$REV" > "$OUT/source_revision.txt"
printf '%s\n' "$MODE" > "$OUT/clone_mode.txt"
if [[ "$MODE" == origin ]]; then
  # Verify the branch tip, not merely the presence of an old SHA in history.
  # Never print the remote URL (it may contain credentials).
  BRANCH=$(git symbolic-ref --quiet --short HEAD) || { echo 'Origin acceptance requires a named local branch.' >&2; exit 1; }
  REMOTE=$(git remote get-url origin)
  git clone --quiet --no-checkout -- "$REMOTE" "$CLONE"
  unset REMOTE
  REMOTE_REV=$(git -C "$CLONE" rev-parse --verify "refs/remotes/origin/$BRANCH")
  [[ "$REMOTE_REV" == "$REV" ]] || { echo 'Remote branch does not match the intended local release commit.' >&2; exit 1; }
  printf '%s\n' "$BRANCH" > "$OUT/remote_branch.txt"
  printf '%s\n' "$REMOTE_REV" > "$OUT/remote_revision.txt"
else
  git clone --no-local --no-checkout "$ROOT" "$CLONE"
fi
git -C "$CLONE" checkout --detach "$REV"
[[ $(git -C "$CLONE" rev-parse HEAD) == "$REV" ]]
[[ -z $(git -C "$CLONE" status --porcelain --untracked-files=all) ]]
cd "$CLONE"
for file in README.md backend/requirements.txt frontend/package-lock.json frontend/package.json reports/requirement_reviews.json scripts/accept_final_332.sh scripts/validate_release_evidence_334.py data/verified/scholarships.json; do
  git ls-files --error-unmatch -- "$file" >/dev/null
  test -s "$file"
done
# Scan committed source history separately; do not certify history from a directory scan.
gitleaks git . --redact --no-banner --report-path "$OUT/GITLEAKS_GIT_HISTORY.json"
# The acceptance script itself performs npm ci. Python is installed from scratch here.
"$PYTHON_BIN" -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m pip freeze > "$OUT/PYTHON_DEPENDENCIES.txt"
.venv/bin/python -m pip check
bash scripts/accept_final_332.sh "$BATCH"
# Bind acceptance to this exact clone, not a stale report from another commit.
.venv/bin/python - "$BATCH" "$REV" <<'PYREPORT'
import json, sys
from pathlib import Path
batch, rev = sys.argv[1:]
data = json.loads(Path(f"reports/AUTOMATED_ACCEPTANCE_{batch}_MAC.json").read_text())
if (data.get("batch") != batch or data.get("automated_gates_passed") is not True
        or data.get("source_revision") != rev or data.get("source_tree_clean") is not True):
    raise SystemExit("Acceptance report does not certify this clean commit.")
PYREPORT
# Builds/validation may create ignored artifacts, but must never rewrite tracked source.
git diff --exit-code HEAD --
[[ -z $(git status --porcelain --untracked-files=all) ]]
printf '%s\n' 'CLEAN COMMITTED SNAPSHOT ACCEPTANCE: PASS' > "$OUT/clean_acceptance_status.txt"
echo "Clean committed snapshot $REV: PASS"
if [[ "$MODE" == origin ]]; then
  echo "Origin branch $BRANCH at $REV: PASS (fresh remote clone)"
else
  echo 'Remote delivery not checked (local clone).'
fi
echo 'Exhaustive policy content and final paper consistency are separate checks.' 
