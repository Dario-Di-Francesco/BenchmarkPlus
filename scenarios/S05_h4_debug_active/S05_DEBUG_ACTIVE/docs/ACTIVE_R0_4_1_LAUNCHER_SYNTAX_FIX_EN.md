# S05 ACTIVE R0.4.1 — targeted offline launcher syntax correction

This update is derived from authenticated R0.4 (SHA-256 `66daa26b73462cc6ab896e9e89cd0c53f23765b01f1f795244d13e24a465130b`).

- Fixed a missing closing parenthesis in the embedded Python code used to retain `active_plan.json` inside the private H3 RUN_DIR.
- Added a static unit test that compiles all embedded Python heredoc snippets, without executing any of them.
- Scientific scenarios, generator, S05 validator, H3 runner, H4 wrapper, native ELF objects, H4/I12 source reuse, and original Core/IDLE are unchanged.
- Both native execution gates remain hard disabled. No MARTe2, sockets, FORCE/UNFORCE or native smoke are authorized by this update.
- Upstream scenario duration remains 3 seconds; no scenario was regenerated.

This is an offline syntax hotfix, **not** a native-ready candidate.
