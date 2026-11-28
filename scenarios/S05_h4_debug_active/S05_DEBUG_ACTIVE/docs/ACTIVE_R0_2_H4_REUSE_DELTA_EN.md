# S05 ACTIVE R0.2 — targeted reuse delta from S03-H4 I12.R1.4.1

Authority: 21 November 2026 user request to correct R0.1's insufficient H4 code reuse, under existing **offline-only** implementation authorization. No real runtime, network, FORCE, UNFORCE, release or change to frozen S05 Core authority is implied.

| Component | Reuse | Narrow S05 delta |
|---|---|---|
| `s05.py`, archived profiles, `validate_s05_binary.py` | Byte-identical upstream R1.1 | None |
| `marte_runner.sh`, `h4_marte_app_wrapper.sh`, `libDebugService.so` | Byte-identical upstream R1.1 | None |
| H4 `I11_OPERATION_MAP`, `i11_features` | Exact operation map and function body | Catalog now generated from authenticated S05 scenario model |
| H4 `TcpReplies`, JSON duplicate-key checker | Exact function/class bodies | New float64 VALUE decoder; never claim ACK equals observed effect |
| H4 I12 session/loopback/closeout functions | Ten further exact functions in common reusable module | Not invoked until a separate live session bridge and Human approval |
| H4 UDP HEADER/ENTRY framing | Same `&lt;IIQI` / `&lt;IQI` binary schema | Typed S05 `float64`/`uint32` size and value checks; synthetic only |
| H4 guided selection | Same bounded count, source point, per-signal combination semantics | `DDB_0..DDB_N`, `FileWriter` and profile-specific `Display` derived from S05; no sentinel names |
| H4 FORCE | Exact safety concept and historical two approved fixed trials | One terminal S05 scalar may be previewed, no native target/alias is qualified |

The original H4 I12 source is included verbatim as `docs/reference/S03H4_I12_R1_4_1_TRIAL_ONLY_REFERENCE.txt` (not an executable program). The historical I12 TWO-SMOKE restrictions are not edited, circumvented or promoted as permanent authorization.

**Unimplemented by design:** no TCP connection code, no MARTe2 subprocess orchestration, no real FORCE, no replacement scientific validator. R0.2 selection and packet tests demonstrate planning/parsing only. The future bridge should reuse the copied I12 attestation functions, not build a new process engine.
