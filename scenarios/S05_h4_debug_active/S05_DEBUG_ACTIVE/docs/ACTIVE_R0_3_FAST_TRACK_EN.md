# R0.3 FAST-TRACK — H4 I12 direct reuse, dormant native bridge

R0.3 extends R0.2 with a narrow, *not enabled* same-session runtime bridge.
It is an offline engineering candidate, not a student release or a completed
native ACTIVE smoke. No real MARTe2 or network test has been performed.

## Existing code reused unchanged

- Original S05 generator/scenarios, S05 scientific validator, H3 runner,
  H4 MARTeApp wrapper, IDLE derivation/evidence adapters and nine pinned ELF files.
- 12 identical definitions from S03-H4 I12 R1.4.1 in `h4_i12_reuse.py`:
  `TcpReplies`, I11 feature mapping, private session/process/port ownership,
  TCP peer attestation and shutdown helpers.
- Original H4 15 operation combinations and UDP frame structure with
  typed S05 decoding. R0.4 removes H4's inherited ten-pair selection cap;
  selection is bounded by authentic S05 catalog and a 2 MiB plan size.

## R0.3 targeted delta

- `s05_active_bridge.py`: pure, injectible protocol controller performing
  DISCOVER, exact type/ID checks, baseline VALUE, at-most-one terminal float64
  FORCE, two forced VALUE observations, TRACE -> TRACE OFF, MONITOR -> UNMONITOR,
  and UNFORCE with two restored VALUE observations. Preserves negative results.
- `s05_active_runtime.py`: revalidates selection plans against *authentic*
  archived scenario metadata; uses I12's `TcpReplies`, process/session pinning
  and loopback TCP ownership, together with the typed H4 UDP reader. Native
  execution is *hard disabled* in this candidate.
- `suite/launcher/s05_h4_debug_active_entry.sh`: derived in small deltas from
  S05 IDLE's authenticated launcher. H3 runner alone allocates/finalizes RUN_DIR,
  prepares the unchanged IDLE debug append in the empty run, then (only after
  future authorization) runs the unchanged H3 executor concurrently with the
  ACTIVE bridge. Stores `active_plan.json` and `active_session.txt` in the same
  final hash manifest. Original S05 validator remains unchanged.
- `tests/test_s05_active_bridge_offline.py`: synthetic cases for combined H4
  command selection, wrong DISCOVER type/ID, missing ownership, failed FORCE
  ACK, unverified UNFORCE restoration and native execution denial.
- Restored executable permission bits from the R1.1 authenticated archive;
  these do not alter file hashes.

## Safety and known limitations

- `S05_ACTIVE_NATIVE_ENABLED=NO` in the launcher and
  `NATIVE_EXECUTION_ENABLED=False` in the driver are *code-level deny gates*;
  environment overrides do not enable native execution in R0.3.
- Exact canonical S05 aliases, memory/stage, native float64 FORCE and loopback
  listener ownership are not verified by any S05 native run.
- The authenticated sample scenario has a 3-second duration; FORCE plans
  require at least 8 seconds (longer with TRACE/MONITOR). Do not modify the
  archived scenario; select a new separately approved scenario later.
- TRACE and MONITOR are distinguished by sequential phases rather than a
  claimed simultaneous or SAME_CYCLE observation. TCP ACK alone does not prove
  effect; UDP framing and phase logic are unverified on S05 runtime.
- Scientific FAIL under deliberately changed signal values remains scientific
  FAIL; it is not transformed into PASS. ACTIVE/UNFORCE, process shutdown and
  realtime timing are reported separately. No RT qualification is claimed.
- No direct student native run, installer or general-purpose arbitrary-force
  capability is provided. A future explicit Human GO, source-level assessment
  and a short private native smoke are prerequisites for enabling those gates.

## Offline verification

- 41/41 synthetic unit tests PASS; `bash -n` shell syntax PASS.
- All 23 pinned original source, scenario and runtime files match R1.1 digests.
- The source-only I12 R1.4.1 reference remains byte-identical and all 12
  reused function/class bodies remain exactly identical to the source.
- Package manifest and ZIP integrity verified. Native sessions: zero.
