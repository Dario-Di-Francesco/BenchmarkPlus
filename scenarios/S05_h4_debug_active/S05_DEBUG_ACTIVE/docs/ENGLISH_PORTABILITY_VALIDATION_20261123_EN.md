# S05 English/portability packaging validation — 2026-11-23

## Source and scope

Source ZIP: `S05_ACADEMIC_100HZ_SINGLE_FORCE_REUSE_PRIVATE_20261123.zip`
SHA-256: `6a906d77d6342332ce6f04659f8ac880991f96bcf06babb5fd0a68b5681047a0`
Source archive CRC verified and original internal hash manifest authenticated.
Changes were made in a **separate private extracted copy**; the original ZIP
and its checksum remain untouched. Runtime changes: **none**.

## Static and offline checks

- Updated archive's manifest independently verified against every packaged
  file; integrity check `python3 -B start.py --check` returned PASS.
- All nine native ELF artifacts have the exact SHA-256 bytes of the source ZIP.
- All 55 original Python source files and seven existing shell launchers/
  helpers remain byte-identical to the source ZIP. One new Python test file
  was added; no S05 scientific algorithm, Debug controller, runner or
  compiled library was changed.
- Prior 267 offline tests still PASS; seven additional language/packaging,
  fixed-binary and manifest regressions PASS; total **274/274 PASS**.
- English-language root entry, current student Quick Start, translated
  D30P100 and TCP preflight guides, normalized fixed-demo filename, and
  archive/history separation are present.
- The five precompiled CPython 3.13 `.pyc` files have been removed.
- A personal home path in a historical command example was replaced.
- Existing shell syntax and Python 3.10 grammar checks were included in
  the independent validation process.

## Deliberate non-changes and limitations

- The inherited H3 F02 ASCII-only/no-symlink absolute-path policy remains
  in effect. A user with Unicode home/parent directory components requires
  an alternative private physical ASCII-safe extraction path.
- Eight of the nine ELF objects retain historical debug build-path strings;
  no RPATH/RUNPATH dependency on those paths was observed in the source audit.
  Byte-preserving this functional native baseline takes priority over
  unreviewed ELF changes.
- The original D30P100/100-Hz private experiment native gates, scientific
  semantic checks, shutdown handling and 30-ms pacing are unchanged.
- No MARTe2 run, live FORCE, independent second-PC smoke or real-time
  performance certification was performed while preparing this update.

**Status:** English-facing documentation correction completed, original
runtime preserved; Unicode path generalization and independent host
qualification still open. Not a fully portable or public qualified release.
