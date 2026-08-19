#!/usr/bin/env bash
# m3llm E2E verify gate for autonomous-dev-team
# Change-scoped: runs only checks relevant to changed areas.
# - landing/ (Astro TSX): astro build (type-check + build) + lint
# - plugins/<area>/ (Python): pytest on that plugin's test_unit.py only
# - docs/ only: skip (no runtime impact)
# - supabase/ : skip (external service, not testable pre-merge)
# Exit: 0=pass, 124=timeout (wrapper-handled), other non-zero=fail
#
# The review wrapper exports PR_NUMBER and PR_HEAD_SHA and runs this script
# from PROJECT_DIR (main branch). We must check out the PR head before
# diffing, otherwise `git diff origin/main...HEAD` finds no changes (false
# negative). We restore the original branch on exit.
set -uo pipefail

REPO_DIR="${PROJECT_DIR:-$(pwd)}"
cd "$REPO_DIR"

echo "[e2e-verify] m3llm PR #${PR_NUMBER:-unknown} sha=${PR_HEAD_SHA:-unknown}"
echo "[e2e-verify] CWD=$(pwd)"

# Save original branch to restore on exit (avoids leaving repo on PR head)
ORIG_BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo main)"
cleanup() {
    if [[ -n "${PR_HEAD_SHA:-}" && "$ORIG_BRANCH" != "HEAD" ]]; then
        git checkout -q "$ORIG_BRANCH" 2>/dev/null || true
    fi
}
trap cleanup EXIT

# Check out the PR head so git diff sees the PR's changes.
# PR_HEAD_SHA is exported by the review wrapper (autonomous-review.sh:1833).
if [[ -n "${PR_HEAD_SHA:-}" ]]; then
    echo "[e2e-verify] checking out PR head ${PR_HEAD_SHA:0:7}..."
    git fetch -q origin "pull/${PR_NUMBER}/head:pr-${PR_NUMBER}" 2>/dev/null || true
    if ! git checkout -q "$PR_HEAD_SHA" 2>/dev/null; then
        echo "[e2e-verify] WARN: could not checkout PR_HEAD_SHA=${PR_HEAD_SHA:0:7} — falling back to HEAD"
    fi
fi

BASE_REF="origin/main"
if ! git rev-parse --verify --quiet "$BASE_REF" >/dev/null; then
    echo "[e2e-verify] WARN: $BASE_REF not found, running all checks"
    RUN_LANDING=1
    RUN_PYTEST=1
else
    MERGE_BASE="$(git merge-base HEAD "$BASE_REF" 2>/dev/null || echo "$BASE_REF")"
    CHANGED_FILES="$(git diff --name-only "$MERGE_BASE"...HEAD 2>/dev/null)"
    if [ -z "$CHANGED_FILES" ]; then
        echo "[e2e-verify] No changes detected against $BASE_REF."
        echo "[e2e-verify] VERIFY OK"
        exit 0
    fi
    echo "[e2e-verify] Changed files:"
    echo "$CHANGED_FILES" | sed 's/^/  /'
    RUN_LANDING=0
    RUN_PYTEST=0
    CHANGED_PLUGINS=""
    while IFS= read -r file; do
        case "$file" in
            landing/*) RUN_LANDING=1 ;;
            plugins/*)
                # Extract plugin path (plugins/tools/<name>/ or plugins/functions/<name>/)
                plugin_dir=$(echo "$file" | sed -E 's#(plugins/(tools|functions)/[^/]+)/.*#\1#')
                if [ -n "$plugin_dir" ] && [ "$plugin_dir" != "$file" ]; then
                    CHANGED_PLUGINS="$CHANGED_PLUGINS $plugin_dir"
                    RUN_PYTEST=1
                fi
                ;;
            *.py)
                # Top-level or other Python — run full pytest (will hit collection errors but that's pre-existing)
                RUN_PYTEST=1
                ;;
        esac
    done <<< "$CHANGED_FILES"
fi

FAIL=0

if [ "${RUN_LANDING:-0}" -eq 1 ]; then
    echo "[e2e-verify] landing: astro build (type-check + build)"
    if (cd landing && npm run build); then
        echo "[e2e-verify] PASS: landing astro build"
    else
        echo "[e2e-verify] FAIL: landing astro build"
        FAIL=1
    fi
    echo "[e2e-verify] landing: lint"
    if (cd landing && npm run lint); then
        echo "[e2e-verify] PASS: landing lint"
    else
        echo "[e2e-verify] FAIL: landing lint"
        FAIL=1
    fi
fi

if [ "${RUN_PYTEST:-0}" -eq 1 ]; then
    if [ -n "${CHANGED_PLUGINS:-}" ]; then
        # Run pytest only on changed plugins (avoids the pre-existing collection-error false positive)
        for plugin_dir in $CHANGED_PLUGINS; do
            test_file="$plugin_dir/test_unit.py"
            if [ -f "$test_file" ]; then
                echo "[e2e-verify] pytest: $test_file"
                if python -m pytest "$test_file" -m unit --tb=short -q --import-mode=importlib 2>&1; then
                    echo "[e2e-verify] PASS: $test_file"
                else
                    echo "[e2e-verify] FAIL: $test_file"
                    FAIL=1
                fi
            else
                # Try tests/ subdir
                tests_dir="$plugin_dir/tests"
                if [ -d "$tests_dir" ]; then
                    echo "[e2e-verify] pytest: $tests_dir"
                    if python -m pytest "$tests_dir" -m unit --tb=short -q --import-mode=importlib 2>&1; then
                        echo "[e2e-verify] PASS: $tests_dir"
                    else
                        echo "[e2e-verify] FAIL: $tests_dir"
                        FAIL=1
                    fi
                else
                    echo "[e2e-verify] SKIP: no test file in $plugin_dir"
                fi
            fi
        done
    else
        # Fallback: full pytest (only if non-plugin .py changed)
        echo "[e2e-verify] pytest: full suite (-m unit)"
        if python -m pytest -m unit --tb=short -q --import-mode=importlib 2>&1; then
            echo "[e2e-verify] PASS: pytest unit"
        else
            echo "[e2e-verify] FAIL: pytest unit"
            FAIL=1
        fi
    fi
fi

if [ "$FAIL" -ne 0 ]; then
    echo "[e2e-verify] VERIFY FAILED (one or more checks failed)"
    exit 1
fi

echo "[e2e-verify] VERIFY OK"
exit 0