#!/usr/bin/env bash
#
# run-tests.sh: run the module tests in Synapse's own test framework, at the Synapse tag the
# Dockerfile pins: inblock_directory (taken from inblockio/siwx-oidc at the commit the
# Dockerfile pins) and inblock_agent_marker (here, docs/agent-marker.md).
#
# WHY. The modules call a few Synapse internals (listed at the top of each module.py).
# They can change in any release, so these tests are a step of the Synapse bump procedure
# (patches/synapse/README.md, rule 4, risk R1): a bump is not merged while they are red.
# The agent marker also has a log-noise test (no new WARNING lines per event, spike limit L2).
#
# HOW. Fetches the directory module and its tests (fetch-directory-module.sh, checksum
# included), clones element-hq/synapse at the tag (shallow), makes a venv, installs Synapse
# with its test extras, and runs the tests with `trial` from the checkout, with both module
# folders on PYTHONPATH. Nothing is installed into the system Python and nothing is copied
# into the checkout. The first run builds Synapse's Rust extension (a minute or two); later
# runs reuse the venv.
#
# A run of all tests is green only when exactly the expected number ran and passed and every
# test file loaded. The numbers: `expected-tests` next to the directory tests in siwx-oidc,
# `expected-tests-agent-marker` here. Change a number together with its tests.
#
# Usage:
#   synapse-modules/run-tests.sh                  # all tests, on SQLite
#   synapse-modules/run-tests.sh --postgres       # the agent marker tests on Postgres (prod's database)
#   synapse-modules/run-tests.sh inblock_directory_tests.test_directory_module.DirectoryModuleTestCase.test_term_bounds
#                                                 # arguments replace the default target and go to trial
#   SYNAPSE_TAG=v1.164.0 synapse-modules/run-tests.sh   # a tag other than the Dockerfile's
#   synapse-modules/run-tests.sh --print-tag      # print the tag that would be tested and exit
#
# CI. .github/workflows/directory-module-tests.yml runs this script, unchanged, on pull
# requests and pushes that touch the module, the Synapse patches or the Dockerfile. It
# gets the tag from --print-tag (so the Dockerfile's FROM line stays the only place the
# Synapse version is written down), points SIWX_DIRECTORY_TESTS_DIR at a directory it
# caches by tag, and relies on the exit code: trial's, 2 for a setup problem.
#
# --postgres needs a reachable server and its login in SYNAPSE_POSTGRES_HOST, _PORT, _USER and
# _PASSWORD (Synapse's test harness creates and drops its own databases there; CI uses a
# service container). The script installs psycopg2-binary into the venv for it.
# GUEST_POLICY_MODULE_PATH (optional): the directory that CONTAINS the synapse_guest_policy
# package; when set, the module under test is loaded next to the guest policy module too.
#
# Needs: git, network on the first run, python3, a Rust toolchain (cargo) for the extension, and
# either `uv` (preferred) or python3.13 with venv. The image runs Python 3.13.
# Env:
#   SYNAPSE_TAG                tag to test against (default: the FROM line of dockerfiles/Dockerfile)
#   SIWX_DIRECTORY_TESTS_DIR   where the checkout, venv and trial output live, on disk and
#                              never tmpfs (default ~/.cache)
#
# Exit code: trial's if it is not 0; 1 if tests are missing, skipped or a file did not
# load; 2 for a setup problem.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

POSTGRES=0
[ "${1:-}" != "--postgres" ] || { POSTGRES=1; shift; }

case "${1:-}" in
  -h|--help) sed -n '2,/^$/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
esac

TAG="${SYNAPSE_TAG:-$(sed -n 's#^FROM matrixdotorg/synapse:\(v[0-9][0-9.]*\)@.*#\1#p' "${REPO_ROOT}/dockerfiles/Dockerfile" | head -n1)}"
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "cannot determine the Synapse tag (got '${TAG}')" >&2; exit 2; }

# Lets CI (and anyone) read the tag from the one place that parses it, with no clone.
if [ "${1:-}" = "--print-tag" ]; then echo "$TAG"; exit 0; fi

BASE="${SIWX_DIRECTORY_TESTS_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}}"
SRC="${BASE}/synapse-${TAG}"
VENV="${BASE}/synapse-${TAG}-venv"
STAMP="${VENV}/.inblock-directory-tests-installed"
TRIAL_TMP="${BASE}/synapse-${TAG}-trial-temp"

case "$BASE" in /tmp|/tmp/*) echo "refusing to build under /tmp (RAM-backed): set SIWX_DIRECTORY_TESTS_DIR" >&2; exit 2 ;; esac

pin() { sed -n "s/^ARG $1=\([0-9a-f]*\)\$/\1/p" "${REPO_ROOT}/dockerfiles/Dockerfile"; }
COMMIT="$(pin SIWX_OIDC_DIRECTORY_COMMIT)"
DIRECTORY="${BASE}/siwx-oidc-${COMMIT}"
bash "${REPO_ROOT}/synapse-modules/fetch-directory-module.sh" \
  "$COMMIT" "$(pin SIWX_OIDC_DIRECTORY_SHA256)" "$DIRECTORY"
DIRECTORY="${DIRECTORY}/synapse-modules"

# siwx-oidc tests the module at its own Synapse version. The run here is at this
# repository's, whatever that says; a difference is shown so that it does not go unnoticed.
THEIR_TAG="$(cat "${DIRECTORY}/synapse-version")"
if [ "$THEIR_TAG" != "$TAG" ]; then
  echo "${CI:+::warning::}run-tests.sh: siwx-oidc tests the directory module at ${THEIR_TAG}, this run is at ${TAG}" >&2
fi

if [ ! -d "${SRC}/.git" ]; then
  mkdir -p "$BASE"
  git clone -q --depth 1 --branch "$TAG" https://github.com/element-hq/synapse "$SRC"
fi
[ "$(git -C "$SRC" describe --tags --exact-match 2>/dev/null)" = "$TAG" ] \
  || { echo "${SRC} is not a checkout of ${TAG}" >&2; exit 2; }

# One line of context at the top of a CI log: which Synapse, where it lives.
[ -z "${CI:-}" ] || echo "run-tests.sh: Synapse ${TAG}, working directory ${BASE}" >&2

if [ ! -f "$STAMP" ]; then
  command -v cargo >/dev/null || { echo "need cargo (a Rust toolchain) to build Synapse's Rust extension" >&2; exit 2; }
  if command -v uv >/dev/null; then
    uv venv --clear --python 3.13 "$VENV"
    VIRTUAL_ENV="$VENV" uv pip install -e "${SRC}[test]"
  else
    command -v python3.13 >/dev/null || { echo "need uv or python3.13" >&2; exit 2; }
    python3.13 -m venv "$VENV"
    "${VENV}/bin/pip" install -e "${SRC}[test]"
  fi
  touch "$STAMP"
fi

if [ "$POSTGRES" = 1 ]; then
  for v in SYNAPSE_POSTGRES_HOST SYNAPSE_POSTGRES_USER SYNAPSE_POSTGRES_PASSWORD; do
    [ -n "${!v:-}" ] || { echo "--postgres needs ${v}" >&2; exit 2; }
  done
  export SYNAPSE_POSTGRES=1
  if ! "${VENV}/bin/python" -c 'import psycopg2' 2>/dev/null; then
    if command -v uv >/dev/null; then VIRTUAL_ENV="$VENV" uv pip install psycopg2-binary
    else "${VENV}/bin/pip" install psycopg2-binary; fi
  fi
  TRIAL_TMP="${TRIAL_TMP}-postgres"
fi

# trial runs from the checkout so that Synapse's `tests` package (the framework) imports.
cd "$SRC"
EXTRA_PATH="${GUEST_POLICY_MODULE_PATH:+:${GUEST_POLICY_MODULE_PATH}}"
export PYTHONPATH="${DIRECTORY}:${REPO_ROOT}/synapse-modules${EXTRA_PATH}${PYTHONPATH:+:${PYTHONPATH}}"

ALL=0
if [ "$#" -eq 0 ]; then
  ALL=1
  if [ "$POSTGRES" = 1 ]; then set -- inblock_agent_marker_tests
  else set -- inblock_directory_tests inblock_agent_marker_tests; fi
fi

# A test file that does not load is counted and named on its own.
NOT_LOADED=0
for file in "${DIRECTORY}"/inblock_directory_tests/test_*.py "${REPO_ROOT}"/synapse-modules/inblock_agent_marker_tests/test_*.py; do
  [ -e "$file" ] || continue
  name="$(basename "$(dirname "$file")").$(basename "$file" .py)"
  "${VENV}/bin/python" -c 'import importlib, sys; importlib.import_module(sys.argv[1])' "$name" \
    || { echo "run-tests.sh: NOT LOADED: ${name}" >&2; NOT_LOADED=$((NOT_LOADED + 1)); }
done

LOG="${TRIAL_TMP}.log"
RC=0
"${VENV}/bin/python" -m twisted.trial --temp-directory "$TRIAL_TMP" "$@" 2>&1 | tee "$LOG" || RC=$?

# trial's last lines: "Ran N tests in ...s" and "PASSED (successes=N)" or "FAILED (...)".
RAN="$(sed -n 's/^Ran \([0-9]*\) tests\{0,1\} in .*/\1/p' "$LOG" | tail -n1)"
RESULT="$(grep -E '^(PASSED|FAILED)' "$LOG" | tail -n1 || true)"
count() { local n; n="$(sed -n "s/.*[( ]$1=\([0-9]*\).*/\1/p" <<<"$RESULT")"; echo "${n:-0}"; }
PASSED="$(count successes)"
SUMMARY="ran ${RAN:-0}, passed ${PASSED}, failed $(count failures), errors $(count errors), skipped $(count skips), test files not loaded ${NOT_LOADED}"

if [ "$ALL" = 1 ]; then
  EXPECTED="$(cat "${REPO_ROOT}/synapse-modules/expected-tests-agent-marker")"
  [ "$POSTGRES" = 1 ] || EXPECTED=$((EXPECTED + $(cat "${DIRECTORY}/expected-tests")))
  SUMMARY="expected ${EXPECTED}, ${SUMMARY}"
  if [ "${RAN:-0}" != "$EXPECTED" ] || [ "$PASSED" != "$EXPECTED" ]; then
    [ "$RC" != 0 ] || RC=1
  fi
fi
[ "$NOT_LOADED" = 0 ] || [ "$RC" != 0 ] || RC=1

echo "run-tests.sh: Synapse ${TAG}: ${SUMMARY}"
exit "$RC"
