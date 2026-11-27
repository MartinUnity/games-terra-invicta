#!/usr/bin/env bash
# lint.sh -- flake8 with a ratchet, not a wall.
#
# The repo carried 1358 pre-existing PEP8 violations when the style rules
# were first made executable. Fixing them all at once would be one huge
# diff touching nearly every file, which is exactly the kind of change
# nobody can review. So instead: the count may go DOWN, never UP. New
# code (tests/, any new file) is expected clean on arrival.
#
#   tools/lint.sh              ratchet check: fail only if count rose
#   tools/lint.sh --strict     fail on ANY violation (use on tests/)
#   tools/lint.sh --update     lower the recorded baseline (never raise it)
#   tools/lint.sh --report     print the worst files, change nothing
#
# Exit: 0 ok, 1 regression (or violations in --strict), 2 misuse.

set -u

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT" || exit 2
BASELINE_FILE="tools/lint_baseline.txt"
PY="./.venv/bin/python"
[ -x "$PY" ] || PY="python3"

run_flake8() { "$PY" -m flake8 "$@" 2>/dev/null; }

case "${1:-}" in
    --strict)
        run_flake8 tests/
        rc=$?
        if [ "$rc" -eq 0 ]; then
            echo "lint: ok (tests/ clean)"
            exit 0
        fi
        echo "lint: FAIL (tests/ must be clean)"
        exit 1
        ;;
    --report)
        run_flake8 --count --statistics . | tail -25
        echo
        run_flake8 --count --statistics --format='%(path)s' . 2>/dev/null \
            | sort | uniq -c | sort -rn | head -15
        exit 0
        ;;
esac

current=$(run_flake8 --count . | tail -1)
if [ -z "$current" ]; then
    echo "lint: flake8 produced no count; is it installed?"
    exit 2
fi

if [ "${1:-}" = "--update" ]; then
    old=$(cat "$BASELINE_FILE" 2>/dev/null || echo "999999999")
    if [ "$current" -gt "$old" ]; then
        echo "lint: refusing to raise baseline ${old} -> ${current}"
        echo "      fix the new violations instead."
        exit 1
    fi
    echo "$current" > "$BASELINE_FILE"
    echo "lint: baseline ${old} -> ${current}"
    exit 0
fi

baseline=$(cat "$BASELINE_FILE" 2>/dev/null || echo "")
if [ -z "$baseline" ]; then
    echo "$current" > "$BASELINE_FILE"
    echo "lint: no baseline found; recorded ${current}. Re-run to check."
    exit 0
fi

if [ "$current" -gt "$baseline" ]; then
    echo "lint: FAIL ${current} violations, baseline ${baseline} (+$((current - baseline)))"
    echo "      New code introduced style violations. Run the offenders:"
    run_flake8 . | head -20
    exit 1
fi

if [ "$current" -lt "$baseline" ]; then
    echo "lint: ok ${current} violations, baseline ${baseline} (-$((baseline - current)))"
    echo "      Lower the baseline to lock in the gain: tools/lint.sh --update"
    exit 0
fi

echo "lint: ok (${current} violations, at baseline)"
exit 0
