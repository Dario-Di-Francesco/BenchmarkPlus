#!/usr/bin/env bash
# H4-I0 private wrapper. Not authorized to run until separate H4-V0 mandate.
set -Eeuo pipefail
if [ -n "${LD_PRELOAD:-}" ]; then
    printf 'H4 refusing inherited LD_PRELOAD\n' >&2
    exit 73
fi
for key in H4_REAL_MARTE_APP H4_DEBUGSERVICE_SO H4_TCPLOGGER_SO; do
    if [ -z "${!key:-}" ]; then
        printf 'H4 missing %s\n' "$key" >&2
        exit 73
    fi
    case "${!key}" in
        /*) ;; *) printf 'H4 expects absolute path for %s\n' "$key" >&2; exit 73 ;;
    esac
done
[ -x "$H4_REAL_MARTE_APP" ] || exit 73
[ -f "$H4_DEBUGSERVICE_SO" ] && [ -r "$H4_DEBUGSERVICE_SO" ] || exit 73
[ -f "$H4_TCPLOGGER_SO" ] && [ -r "$H4_TCPLOGGER_SO" ] || exit 73
# Loader paths in LD_PRELOAD are split on whitespace even inside one assignment.
# Use fixed basenames via the search path: F02 permits spaces in suite paths.
# The native H4 launcher authenticates these two exact files before invoking us.
[ "${H4_DEBUGSERVICE_SO##*/}" = "libDebugService.so" ] || exit 73
[ "${H4_TCPLOGGER_SO##*/}" = "libTcpLogger.so" ] || exit 73
if [ -n "${LD_AUDIT:-}" ]; then
    printf 'H4 refusing inherited LD_AUDIT\n' >&2
    exit 73
fi
h4_debug_dir="${H4_DEBUGSERVICE_SO%/*}"
h4_logger_dir="${H4_TCPLOGGER_SO%/*}"
# The first directory must not shadow the second requested preload basename.
# A regular file, symlink or dangling link here would bypass the pinned logger.
if [ "$h4_debug_dir" != "$h4_logger_dir" ] &&
   { [ -e "$h4_debug_dir/libTcpLogger.so" ] || [ -L "$h4_debug_dir/libTcpLogger.so" ]; }; then
    printf 'H4 refusing cross-directory libTcpLogger.so shadowing\n' >&2
    exit 73
fi
# Expected library directories precede inherited search locations.
# Retain the existing MARTe2/Components search path from the verified launcher.
# exec keeps timeout's signal targeting unchanged.
exec env \
    LD_LIBRARY_PATH="${h4_debug_dir}:${h4_logger_dir}${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}" \
    LD_PRELOAD="libDebugService.so:libTcpLogger.so" \
    "$H4_REAL_MARTE_APP" "$@"
