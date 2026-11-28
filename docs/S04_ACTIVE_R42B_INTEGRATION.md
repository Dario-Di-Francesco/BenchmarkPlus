# S04 MARTe Debug ACTIVE R4.2-B / R1 — integrated development candidate

This is a separate academic S04 campaign module, not a replacement for
S03-H4 MARTe Debug ACTIVE single-session mode (menu option 6), S04 Core or S04 Debug IDLE.

## Student menu and deployment

- Main Benchmark+ menu option 9 opens the original S04 R1 campaign selector.
- AD_HOC_TEST supports 1–100 sequential native sessions; DEVELOPMENT 3;
  ACCEPTANCE 10. Choosing 0 cancels without starting MARTe2.
- After an explicit campaign selection, the original guided H4 menu collects
  signal and operation choices and asks for separate native consent.
- The whole authenticated R4.2-B candidate (23 pinned entries and its own
  SHA256SUMS.txt) remains under `scenarios/S04_h4_debug_active/`, keeping its
  original relative controller/validator layout. The isolated option 6 now also
  reuses that existing controller/validator pair, without using S04 campaigns.
- The installed suite prefix is passed via `--suite-root`; the normal registered
  results root remains authoritative, without developer-specific paths.
- The parent menu deliberately does NOT infer campaign PASS from exit status 0:
  cancellation may also return zero. Inspect the fresh campaign receipts and
  official R4.2-B ACTIVE evidence before a PASS claim.

## Mandatory network security

S04 R4.2-B is permitted to accept a wildcard TCP listener ONLY within a newly
created rootless user+network namespace with loopback up. The unchanged R1
student launcher uses `unshare -Urn` and `ip link set lo up` and never falls
back to normal host networking. Option 6 now uses the same mandatory isolation; the original FORCE target,
peer ownership, restoration and closeout requirements remain in force. Serial runs and strict restoration are mandatory.

The extra namespace capability is NOT included in the historical general R4
host minimum. Read `docs/S04_ACTIVE_HOST_REQUIREMENTS.md` and check the new
module's host readiness separately. Failure to create the namespace is a safe
refusal; it must not be bypassed or retried with elevated privileges.

## Evidence and outstanding release gates

Historical native S04 R4.2-B engine evidence: 14/14 functional PASS on one
isolated Ubuntu host (1 AD_HOC_TEST, 3 DEVELOPMENT, 10 ACCEPTANCE), BEFORE
this R1 student menu revision. R1 menu: 26/26 declared offline tests only.
No student-menu native R1 qualification, clean second-PC test, independent raw
scientific binary replay or real-time performance qualification is claimed.
Original legacy H4 NO_PASS diagnostics are not the authoritative ACTIVE verdict.
Known MARTe2 shutdown anomalies and licensing/provenance gates remain open.

This package is an isolated offline integration candidate, NOT a student release.
Do not execute FORCE, change host networking or install over an existing suite
as part of static verification. Installation must use a fresh private prefix.
