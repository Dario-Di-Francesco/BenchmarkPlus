# ACTIVE R0.1 — exact offline scope and provenance

Human authorization: 21 November 2026, permission for the **offline implementation phase only**, following the conditional S05 Arbiter micro-design. No native run, network test, real FORCE/UNFORCE or public/student deployment.

## Input authorities (SHA-256)

- IDLE R1.1 complete: `5599cde598272804dbf45794a19864b4b6e39178286f0d255663748291ab00e1`
- S03-H4 I12 R1.4.1 light: `f3c577c9cc5f6a0197331f104dbe7af5fc0c70027ce013327af8836d95c26986`
- Arbiter reuse handoff: `7ae3843a1ff52670b0fa325394e40de20e3e789a39eeb84b9d2c0866b86aadec`
- S05 frozen SPEC adoption: `5b43c45a32a4d2bdd73a4efb79f96c6b543eb3bfb2e9cec8f4b8f779ed962655`
- Frozen SPEC bytes: `76ed663226ac8ed4de72bd1375ae4adbee29d1007eae4ca69b4e77c5f3988fde`

## Minimal changes

- Changed: `start.py`, `README.md`, `SOURCE_PROVENANCE.json`, `TEST_REPORT.md`, `docs/STUDENT_QUICK_START_EN.md` and the package SHA manifest. All changes are confined to the new ACTIVE directory.
- New: `debug_active_menu.py`, `s05_debug_active_session.py`, `suite/launcher/s05_h4_debug_active_entry.sh`, `tests/test_s05_active_offline.py`, and this delta note.
- Omitted: executable IDLE `debug_idle_menu.py` and `suite/launcher/s05_h4_debug_idle_entry.sh` to prevent accidental use of legacy live paths. The original IDLE archive is untouched. Historical IDLE report and Cleanup document were moved under `docs/UPSTREAM_IDLE_*`; they do not become ACTIVE operating contracts.
- Byte-identical: generator `s05.py`, its six scenario files, scientific validator, debug append adapter, debug evidence parser, H3 runner, H4 wrapper, paths/environment and nine bundled ELF files.

## Limitations

The I12 trial coordinator only supports selected H4 `uint32` sentinels, and cannot be used unchanged for S05 `float64`. R0.1 reuses its *protocol design* (bounded line frames, exact DISCOVER, ACK vs observed effect, explicit UNFORCE), not its trial-only Human permissions. It uses no runtime transport. DebugService C++ was reviewed statically but cannot yet be asserted to match the precise distributed ELF implementation byte-for-byte. The `S_1` mapping/stage remains unverified on a live S05 application.

The original H3 runner runs synchronously, and finalizes its evidence only after execution. Integrating a live ACTIVE controller and evidence into that lifecycle is **not implemented** in R0.1; no alternative runner is introduced. This gap must be reviewed before any native smoke.

Student readiness: NO. Offline synthetic readiness: pending automated verification in this candidate. Real-time qualification: NO.
