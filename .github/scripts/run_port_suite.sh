#!/usr/bin/env bash
# Runs the port's Python suite (fmofp_bus/tests) from B20SS/ with the given Python and arguments, and when it
# fails, turns each failing test and its error line into a GitHub annotation: the run's summary then says which
# test failed and why without anyone having to open the log (logs need a signed-in client; annotations do not).
#
#   bash .github/scripts/run_port_suite.sh PYTHON [ARGS ...]     (ARGS default: -m unittest discover ...)
set -uo pipefail
python="$1"
shift
if [ "$#" -eq 0 ]; then
    set -- -m unittest discover -s fmofp_bus/tests -t . -v
fi
log="${RUNNER_TEMP:-/tmp}/port-suite.log"
"$python" "$@" 2>&1 | tee "$log"
status=${PIPESTATUS[0]}
if [ "$status" -ne 0 ]; then
    awk '
        /^(FAIL|ERROR): / { test = $0; next }
        test != "" && /^[A-Za-z_.]*(Error|Exception|Exit)/ {
            line = $0; gsub(/%/, "%25", line); gsub(/\r/, "", line)
            print "::error title=port suite::" test " -- " substr(line, 1, 400)
            test = ""
        }
        /^(Ran|FAILED|OK)/ { print "::notice title=port suite::" $0 }
    ' "$log"
fi
exit "$status"
