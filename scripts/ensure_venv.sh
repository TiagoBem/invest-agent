#!/usr/bin/env bash
# Self-heal the project Python venv (D-170, K19/K21: box restores have wiped .venv twice, on 23 Oct and 22 Nov 2026).
# Usage: scripts/ensure_venv.sh           # create .venv if missing/broken, install requirements.txt, verify imports
#        scripts/ensure_venv.sh --check   # verify only; exit 3 if the venv is missing or broken, install nothing
# Exit codes: 0 venv usable, 3 venv missing/broken (or repair failed). Prints no secrets; needs network only to repair.
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 3
CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1
PY="$REPO/.venv/bin/python"
[ -x "$PY" ] || PY="$REPO/.venv/bin/python3"
probe() {
  [ -x "$PY" ] && "$PY" -c "import sklearn, xgboost, openpyxl, isal" >/dev/null 2>&1
}
if probe; then
  echo "ensure_venv: OK ($("$PY" --version 2>&1))"
  exit 0
fi
if [ "$CHECK" = 1 ]; then
  echo "ensure_venv: venv missing or incomplete at $REPO/.venv (run scripts/ensure_venv.sh to repair)" >&2
  exit 3
fi
echo "ensure_venv: repairing $REPO/.venv" >&2
command -v python3 >/dev/null 2>&1 || { echo "ensure_venv: no system python3" >&2; exit 3; }
python3 -m venv "$REPO/.venv" || { echo "ensure_venv: python3 -m venv failed" >&2; exit 3; }
PY="$REPO/.venv/bin/python"
"$PY" -m pip install --quiet --disable-pip-version-check -r "$REPO/requirements.txt" \
  || { echo "ensure_venv: pip install -r requirements.txt failed" >&2; exit 3; }
if probe; then
  echo "ensure_venv: repaired ($("$PY" --version 2>&1))" >&2
  exit 0
fi
echo "ensure_venv: venv created but imports still fail" >&2
exit 3
