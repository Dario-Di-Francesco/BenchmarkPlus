# S03-H4 MARTe Debug ACTIVE — R4.2-B isolated interactive DDB1 reuse (DEV)

Benchmark+ menu option 6 reuses the byte-identical R4.2-B controller and its adjacent
primary validator already authenticated in the S04 candidate subtree. It retains a
single foreground terminal session and the installed R5.2 profile, not an S04
campaign. The original R4.2 controller remains untouched. The S03-H4 MARTe
Debug IDLE option 5 remains separate and unchanged.

The student selects one to five signals and independent TRACE, VALUE, MONITOR,
and eligible FORCE operations. Direct FORCE is restricted to DDB1 uint32
SentinelScalarA and SentinelScalarB. FileWriter is a recorder, never a direct
FORCE target. The complete execution plan needs explicit confirmation.

The official result is `h4_active_result.json` with schema
`H4_ACTIVE_SINGLE_VERDICT_V2`. The controller itself evaluates and displays
the authoritative PASS/FAIL after checking binary data, restoration, integrity
and clean closeout. Exit 0 is a completed PASS; exit 1 a completed FAIL;
other codes, including cancellation, are not PASS. The main menu does not
reinterpret the historical H4 validator result or start a second experiment.

Use menu option 6; the launcher rechecks suite integrity, then uses the same
`unshare -Urn` / loopback-up isolation as option 9 before the R4.2-B controller
is entered. No fallback to host networking, sudo or alternate test-suite
override is permitted. The original single-session consent and DDB1-only FORCE
restrictions remain. Never invoke the wildcard-admitting controller directly
on host networking. Results use `common/runs_root.path` and the original
external evidence layout. See `docs/S04_ACTIVE_HOST_REQUIREMENTS.md` for the
namespace prerequisite (also applicable to option 6).

**Qualification boundary:** R4.2 offline checks and a separate private-R13
native experiment do not establish installed-R5.2 functional qualification,
Ubuntu student-machine release eligibility or real-time performance. A new supervised R5.2 trial of the option-6 route, including FORCE/UNFORCE
and closeout, is required before student release. The S04 native evidence does
not qualify this new menu route. Do not modify pinned binaries or bypass safety admissions.
