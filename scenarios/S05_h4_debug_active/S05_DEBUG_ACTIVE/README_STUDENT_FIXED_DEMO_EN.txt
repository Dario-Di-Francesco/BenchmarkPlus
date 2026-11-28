S05 ACADEMIC — REUSE-FIRST STUDENT MENU CONSOLIDATION (2026-11-23)

STATUS: PRIVATE CANDIDATE / EXPLORATORY, NOT FINAL STUDENT RELEASE.

WHAT IS REUSED
- The exact D30P100 fixture (30 FORCE, 30 TRACE, 30 MONITOR, 100 ms),
  the existing controller, exact scenario/plan gate and SHA, TCP preflight,
  paced TCP transport, 30 VALUE restoration verifications, native runtime,
  logger, UDP decoder, launcher, and scientific validator: UNCHANGED.
- The 2026-11-23 Ubuntu result (8.16 s controller, all 30 restorations) and
  negative offline tests are prior evidence; the new menu route has NOT
  been tested natively on the student's Ubuntu.

MINIMAL MENU CHANGE
- start.py -> s05_student_flow.main_menu already exists.
- New menu option 5 delegates to the preexisting run_s05_d30p100.main([]).
- It performs the same static and runtime checks as the standalone script and
  still demands the precise RUN S05 D30P100 confirmation before native work.
- No new execution authority for other student-selected plans, no auto retry.
- Menu options 0..4 remain unmodified.
- All dynamically selected plans remain subject to their original native
  gate; a positive TCP preview cannot grant FORCE authorization.

INTENTIONAL LIMITED SCOPE
- This provides a guided *fixed demonstration*, NOT an arbitrary 30-signal
  student configurator. 30 is a tested target set, not a universal performance
  capacity guarantee. A custom 30-signal selection does not inherit authority.
- No correction was attempted for TRACE33/MONITOR30 UDP or shutdown RC124.
- 100-ms UDP was observed, not quantitatively timed/qualified.
- Scientific semantic FAIL from intentional FORCE remains separate.
- REAL/CODAC/Golden, sudo, install and modifications of originals forbidden.

CHECKS
- ZIP SHA-256 and all entries in SHA256SUMS.txt.
- Offline suite plus six focused menu checks.
- bash -n of bundled launchers and offline D30P100 --check.
- No native MARTe2 run in preparation of this candidate.

NEXT GATE
On a new private Ubuntu copy, start with static validation only. Any
native test should be ONE explicitly confirmed D30P100 demonstration with
complete log review, not a general student release or official ACTIVE PASS.
