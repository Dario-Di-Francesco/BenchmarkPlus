# S04 R4.2-B — isolated TCP wildcard-listener acceptance CANDIDATE

Date: 2026-11-22. **NOT INSTALLED; NOT NATIVELY VALIDATED; NO FORCE PERFORMED**.

## What changed (only the local controller/validator policy and S04 source pins)

S03-H4's `i12_attest_force_tcp_owner()` now admits exactly ONE IPv4 listener
on TCP 8080, bound to EITHER `127.0.0.1` OR `0.0.0.0`, while requiring that
(1) the actual controller/DebugService TCP connection endpoints remain 127.0.0.1,
(2) the accepted TCP connection uniquely matches that local peer,
(3) both listener and accepted socket inodes belong to the authenticated
private MARTe2 process/session/UID, and (4) preflight, per-FORCE re-attestation,
UNFORCE/restoration, clean closeout and all scientific signal checks remain.

The original validator's TCP proof condition is extended to accept only the
matching pair `(OWNED_WILDCARD_TCP_LOCAL_PEER_ESTABLISHED, 0.0.0.0:8080)`
or its existing loopback-only pair. The S04 owner and re-validator pin the NEW
hashes. This is NOT the byte-identical original R4.2, nor a certified PASS.

**Security risk:** `0.0.0.0` means DebugService can listen on all IPv4 interfaces.
The attached source does NOT establish authenticated remote command access.
Only permit a future native trial on a verified isolated academic host where
other machines cannot access TCP 8080 (e.g. isolated network/verified firewall),
with no REAL/CODAC/Golden hardware. The candidate DOES NOT configure firewall
rules, change the OS network, or silently authorize native FORCE.

## Scope of B

- S04 orchestration/3-10-N, serial execution, one interactive approval, stop-on-fail:
  same behavior as source R4.2, apart from authenticated candidate source labels.
- All five signals and 15 operation selections remain; same DDB1-only FORCE
  targets, data/UNFORCE/restoration scientific contract.
- R4.2 original source ZIP and installed Benchmark+ are untouched.
- No MARTe2/Core/DebugService `.so` rebuild, replacement or host commands.
- Before an authorized native trial, verify network access control and ensure
  no concurrent TCP 8080/UDP 8081 process. Never bypass source SHA pins.
- An actual native run may still fail other checks; no PASS is claimed here.

## Provenance

`PROVENANCE_R42B.json` records baseline source SHA and candidate source SHA.
`SHA256SUMS.txt` lists candidate file hashes. The original S04 readme/test
report are retained under `REFERENCE_ONLY_...` and do not qualify this variant.
