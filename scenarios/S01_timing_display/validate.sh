#!/usr/bin/env bash
set -u

if [ "$#" -ne 1 ]; then
    printf "Usage: %s <run.log>\n" "$0" >&2
    exit 2
fi

RUN_LOG="$1"

if [ ! -f "$RUN_LOG" ]; then
    printf "LOG MISSING: %s\n" "$RUN_LOG" >&2
    exit 3
fi

START_LINES="$(
    grep -Ec \
        '^\[Information - RealTimeLoader\.cpp:[0-9]+\]: Started application in state State1[[:space:]]*$' \
        "$RUN_LOG" || true
)"

COUNTER_SAMPLES="$(
    grep -Ec \
        '^\[Information - LoggerBroker\.cpp:[0-9]+\]: Counter \[0:0\]:[0-9]+[[:space:]]*$' \
        "$RUN_LOG" || true
)"

CYCLE_TIME_SAMPLES="$(
    grep -Ec \
        '^\[Information - LoggerBroker\.cpp:[0-9]+\]: State1_Thread1_CycleTime \[0:0\]:[0-9]+[[:space:]]*$' \
        "$RUN_LOG" || true
)"

SIGINT_LINES="$(
    grep -Ec \
        '^\[Information - Bootstrap\.cpp:[0-9]+\]: Application recieved SIGINT\.[[:space:]]*$' \
        "$RUN_LOG" || true
)"

STOP_OK_LINES="$(
    grep -Ec \
        '^\[Information - Bootstrap\.cpp:[0-9]+\]: Application successfully stopped\.[[:space:]]*$' \
        "$RUN_LOG" || true
)"

FATAL_ERROR_LINES="$(
    grep -Ec '^\[FatalError - ' "$RUN_LOG" || true
)"

ERROR_LINES="$(
    grep -Ec '^\[Error - ' "$RUN_LOG" || true
)"

NO_ERROR_LINES="$(
    grep -Ec '^\[NoError - ' "$RUN_LOG" || true
)"

DOUBLE_STOP_LINES="$(
    grep -Fc \
        'Could not stop the RealTimeApplication. Was it ever started?' \
        "$RUN_LOG" || true
)"

LAST_COUNTER="$(
    grep -E \
        '^\[Information - LoggerBroker\.cpp:[0-9]+\]: Counter \[0:0\]:[0-9]+[[:space:]]*$' \
        "$RUN_LOG" |
    tail -n 1 |
    awk -F: '{gsub(/[[:space:]]/, "", $NF); print $NF}'
)"

printf "============================================================\n"
printf "PRECISE S01 VALIDATION\n"
printf "============================================================\n"
printf "Log:                         %s\n" "$RUN_LOG"
printf "State1 starts:             %s\n" "$START_LINES"
printf "Actual counter samples:      %s\n" "$COUNTER_SAMPLES"
printf "Last counter:              %s\n" "${LAST_COUNTER:-not available}"
printf "Actual CycleTime samples:    %s\n" "$CYCLE_TIME_SAMPLES"
printf "SIGINT received:             %s\n" "$SIGINT_LINES"
printf "Successful stops:               %s\n" "$STOP_OK_LINES"
printf "Actual FatalError lines:      %s\n" "$FATAL_ERROR_LINES"
printf "Actual Error lines:           %s\n" "$ERROR_LINES"
printf "NoError lines:               %s\n" "$NO_ERROR_LINES"
printf "Double-stop anomalies:     %s\n" "$DOUBLE_STOP_LINES"

FUNCTIONAL_OK=0

if [ "$START_LINES" -ge 1 ] &&
   [ "$COUNTER_SAMPLES" -ge 50 ] &&
   [ "$CYCLE_TIME_SAMPLES" -ge 50 ]; then
    FUNCTIONAL_OK=1
fi

printf "\n============================================================\n"
printf "CLASSIFICATION\n"
printf "============================================================\n"

if [ "$FUNCTIONAL_OK" -eq 1 ]; then
    printf "[VERIFIED] S01 operation and signal production.\n"
else
    printf "[NOT DEMONSTRATED] S01 operation is not sufficiently demonstrated.\n"
    exit 20
fi

if [ "$SIGINT_LINES" -ge 1 ] &&
   [ "$STOP_OK_LINES" -ge 1 ] &&
   [ "$FATAL_ERROR_LINES" -eq 0 ] &&
   [ "$ERROR_LINES" -eq 0 ]; then
    printf "[VERIFIED] Shutdown without Error or FatalError.\n"
    exit 0
fi

printf "[TO BE VERIFIED] Functionality succeeded, with a shutdown anomaly.\n"
exit 10
