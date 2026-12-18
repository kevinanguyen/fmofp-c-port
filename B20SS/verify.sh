#!/usr/bin/env bash
# verify.sh - the gate every change passes before it is pushed to port/cpp.
#
#   bash B20SS/verify.sh            # everything: lint icd cpp py load release
#   bash B20SS/verify.sh fast       # the same without the optimised build: lint icd cpp py load
#   bash B20SS/verify.sh icd py     # a subset, in this order
#
# Steps
#   lint  ruff over B20SS, as CI's Lint job runs it (its rules are pyproject.toml's): seconds,
#         and first. Without ruff here it is skipped and the last line says so: CI still runs
#         it (py -m pip install ruff)
#   icd   icd_tool.py check, then regenerate fmofp_bus/icd and ICD_TABLES.md and
#         say whether that changed anything (CI fails when generated files are stale,
#         so commit what this regenerates)
#   cpp   configure if needed, build under -Werror, ctest, the cppcheck target
#   py    the full Python suite in fmofp_bus/tests against the binaries just built
#         (unit tests, the oracle tests against the frozen Python, the end-to-end
#         runs over the real bus, the display feeds/render/e2e, the headless demo)
#   load  the bus controller's schedule for the full twenty-five-terminal aircraft; the
#         worst minor frame must stay under the 10000 us budget
#   release  the optimised preset (<preset>-release: -O2 -g), the one the demo flies:
#         configure if needed, build under -Werror, ctest, then the Python suite again
#         against those binaries (punch list C4; Alee, 2026-12-05). An optimised build can
#         warn where -O0 does not and can change floating-point results; and a stale one
#         beside new Python clients answered MALFORMED once (CLAUDE.md section 6).
#
# Works from Git Bash or an MSYS2 UCRT64 shell on Windows (MSYS2 at C:\msys64) and
# from any shell on Linux. PRESET=... overrides the CMake preset (windows-ucrt64 on
# Windows, linux-gcc elsewhere; linux-asan is what CI runs in addition).
#
# Python: PYTHON=... names the interpreter (for example PYTHON="py -3.10"). Otherwise the
# first of py (which honours PY_PYTHON), py -3.14 ... py -3.10, python3 that can import
# the requirements (PyQt6, numpy, scipy) is used, so a machine whose default `py` lacks
# them (a free-threaded or a bare 3.14) still runs the gate without a variable set.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # .../B20SS
OFP="$HERE/ofp"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WIN=1;; *) WIN=0;; esac

has_requirements() { $1 -c "import PyQt6.QtCore, numpy, scipy" >/dev/null 2>&1; }

pick_python() {
    if [ -n "${PYTHON:-}" ]; then
        echo "$PYTHON"
        return
    fi
    local candidates=()
    if command -v py >/dev/null 2>&1; then
        candidates+=("py" "py -3.14" "py -3.13" "py -3.12" "py -3.11" "py -3.10")
    fi
    candidates+=("python3")
    local cand
    for cand in "${candidates[@]}"; do
        if has_requirements "$cand"; then
            echo "$cand"
            return
        fi
    done
}

PY="$(pick_python)"
if [ -z "$PY" ]; then
    printf 'verify.sh: no Python here can import the requirements (PyQt6, numpy, scipy).\n'
    printf '  Install them (py -m pip install -r B20SS/requirements.txt) or name one: PYTHON="py -3.10" bash B20SS/verify.sh\n'
    exit 2
fi
printf 'verify: Python is %s (%s)\n' "$PY" "$($PY -c 'import sys; print(sys.version.split()[0])')"
if [ "$WIN" = 1 ]; then PRESET="${PRESET:-windows-ucrt64}"; else PRESET="${PRESET:-linux-gcc}"; fi
BUILD="$OFP/build/$PRESET"
export MSYS_NO_PATHCONV=1 PYTHONIOENCODING=utf-8 QT_QPA_PLATFORM=offscreen
[ "$WIN" = 1 ] && [ -d /c/msys64/ucrt64/bin ] && export PATH="/c/msys64/ucrt64/bin:$PATH"

steps="$*"
[ -z "$steps" ] && steps="all"
case " $steps " in
    *" all "*) steps="lint icd cpp py load release";;
    *" fast "*) steps="lint icd cpp py load";;
esac

say()  { printf '\n=== %s ===\n' "$1"; }
fail() { printf '\nverify: FAILED at %s\n' "$1"; exit 1; }

# Run a command line with the C++ toolchain available. On Windows outside an MSYS2
# shell that means the UCRT64 login shell (cmake, ninja, g++ and the DLLs live there).
tool() {
    if [ "$WIN" = 1 ] && [ "${MSYSTEM:-}" != "UCRT64" ]; then
        MSYSTEM=UCRT64 /c/msys64/usr/bin/bash.exe -lc "$1"
    else
        bash -c "$1"
    fi
}

skipped=""

step_lint() {
    say "lint (ruff)"
    local ruff
    if command -v ruff >/dev/null 2>&1; then
        ruff="ruff"
    elif $PY -m ruff --version >/dev/null 2>&1; then
        ruff="$PY -m ruff"
    else
        echo "SKIPPED: no ruff here ($PY -m pip install ruff); CI runs it and fails on a finding"
        skipped=" - lint SKIPPED, no ruff here"
        return
    fi
    # From the repository's root, with no flags: pyproject.toml is the one place for the rules.
    (cd "$HERE/.." && $ruff check B20SS) || fail lint
}

step_icd() {
    say "icd check"
    (cd "$HERE" && $PY icd/tools/icd_tool.py check) || fail icd
    (cd "$HERE" && $PY icd/tools/icd_tool.py gen-py >/dev/null && $PY icd/tools/icd_tool.py render >/dev/null) || fail "icd generators"
    changed="$(cd "$HERE" && git status --short -- icd/ICD_TABLES.md fmofp_bus/icd)"
    if [ -n "$changed" ]; then
        printf 'generated files changed when regenerated - commit them with your change:\n%s\n' "$changed"
    else
        echo "generated Python and ICD_TABLES.md are current"
    fi
}

# ctest for a preset, once more when it fails, saying which gtests failed the first time. The two real-time
# controller tests (BusControllerGate.RealTimeFrames..., BusController.AQueuedCommand...) fail now and then right
# after a full build on a busy machine and pass a moment later (CLAUDE.md section 6); the release step met one on
# its first run (2026-12-05). A failure that comes back fails the gate.
run_ctest() {
    local preset="$1" log
    log="$(mktemp)"
    if tool "cd \"$OFP\" && ctest --preset $preset" > "$log" 2>&1; then
        tail -n 4 "$log"
        rm -f "$log"
        return 0
    fi
    printf 'ctest (%s) failed once:\n' "$preset"
    grep -E '\[  FAILED  \] [A-Za-z]|tests FAILED|\*\*\*Failed' "$log" | sort -u | head -n 10
    rm -f "$log"
    echo "running it once more"
    tool "cd \"$OFP\" && ctest --preset $preset 2>&1 | tail -n 6; exit \${PIPESTATUS[0]}"
}

step_cpp() {
    if [ ! -d "$BUILD" ]; then
        say "cmake configure ($PRESET)"
        tool "cd \"$OFP\" && cmake --preset $PRESET" || fail configure
    fi
    say "build ($PRESET)"
    tool "cd \"$OFP\" && cmake --build --preset $PRESET 2>&1 | grep -v '^\[' | tail -n 30; exit \${PIPESTATUS[0]}" || fail build
    say "ctest"
    run_ctest "$PRESET" || fail ctest
    say "cppcheck"
    tool "cd \"$OFP\" && cmake --build build/$PRESET --target cppcheck 2>&1 | tail -n 6; exit \${PIPESTATUS[0]}" || fail cppcheck
}

export_binaries() {
    exe=""
    [ -f "$BUILD/bc/fmofp_bc.exe" ] && exe=".exe"
    [ -f "$BUILD/bc/fmofp_bc$exe" ] || fail "no binaries under $BUILD (run the cpp step first)"
    # Python's subprocess wants native paths on Windows (K:/..., not /k/...).
    WB="$(cygpath -m "$BUILD" 2>/dev/null || echo "$BUILD")"
    export FMOFP_BC="$WB/bc/fmofp_bc$exe"
    for p in fcs nav nav_tool fms radar radar_tool engine engine_tool mission mission_tool comms defensive defensive_tool sensor sensor_tool power power_tool surfaces surfaces_tool ecs hydraulics airframe fdm utilities_tool avionics avionics_tool cas cas_tool stores stores_tool; do
        export "FMOFP_$(echo "$p" | tr '[:lower:]' '[:upper:]')=$WB/partitions/fmofp_$p$exe"
    done
}

step_py() {
    export_binaries
    say "python suite (fmofp_bus/tests)"
    (cd "$HERE" && $PY -m unittest discover -s fmofp_bus/tests -t . 2>&1 \
        | grep -v ' - INFO - \| - DEBUG - \| - WARNING - \| - ERROR - \[WEATHER\]\|DeprecationWarning\|Root directory' \
        | tail -n 40; exit "${PIPESTATUS[0]}") || fail "python suite"
}

step_load() {
    export_binaries
    say "bus load, twenty-five terminals"
    "$FMOFP_BC" --schedule --rt 27 --rt 5 --rt 7 --rt 12 --rt 9 --rt 3 --rt 6 --rt 2 \
        --rt 11 --rt 13 --rt 14 --rt 15 --rt 16 --rt 17 --rt 22 --rt 10 --rt 8 --rt 21 --rt 4 --rt 19 --rt 20 --rt 23 --rt 1 --rt 26 --rt 28 2>&1 | grep -i 'scheduled messages\|budget\|refus\|error' | tail -n 4
    [ "${PIPESTATUS[0]}" -eq 0 ] || fail "bus load (the schedule does not fit the 10 ms budget)"
}

step_release() {
    case "$PRESET" in
        *-release|*asan*|coverage)
            say "release"
            echo "skipped: PRESET=$PRESET is not a plain debug preset"
            return;;
    esac
    local debug_build="$BUILD" rp="$PRESET-release"
    BUILD="$OFP/build/$rp"
    if [ ! -d "$BUILD" ]; then
        say "cmake configure ($rp)"
        tool "cd \"$OFP\" && cmake --preset $rp" || fail "configure ($rp)"
    fi
    say "build ($rp)"
    tool "cd \"$OFP\" && cmake --build --preset $rp 2>&1 | grep -v '^\[' | tail -n 30; exit \${PIPESTATUS[0]}" || fail "build ($rp)"
    say "ctest ($rp)"
    run_ctest "$rp" || fail "ctest ($rp)"
    step_py
    BUILD="$debug_build"
}

for s in $steps; do
    case "$s" in
        lint) step_lint;;
        icd)  step_icd;;
        cpp)  step_cpp;;
        py)   step_py;;
        load) step_load;;
        release) step_release;;
        *) echo "verify.sh: unknown step '$s' (lint icd cpp py load release, all, fast)"; exit 2;;
    esac
done
printf '\nverify: OK (%s)%s\n' "$steps" "$skipped"
