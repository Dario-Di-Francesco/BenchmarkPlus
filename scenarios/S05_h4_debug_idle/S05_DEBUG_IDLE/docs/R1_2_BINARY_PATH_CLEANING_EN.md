# S05 MARTe Debug IDLE R1.2 — ELF build-path sanitation

Date: 2026-11-23. Parent: R1.1 standalone ZIP SHA-256
`5599cde598272804dbf45794a19864b4b6e39178286f0d255663748291ab00e1`.

Scope: an **isolated binary-path cleanup candidate**, not a source rebuild and
not a student release. R1.1 remains unchanged and separately authenticated.

## Minimal changes

- Eight runtime ELF artifacts containing developer-home build paths were
  modified with GNU objcopy `--strip-debug` to discard non-runtime DWARF data.
- Five full source paths in `.rodata` C++ `ReferenceT.h` diagnostic strings
  were replaced with `MARTe2/Source/Core/BareMetal/L2Objects/ReferenceT.h`.
  Their original byte ranges were NUL-padded; no section addresses moved.
- One native ELF without these references (`libDebugService.so`) was untouched.
- All preexisting Python, Bash, scenario definitions and scientific validator
  bytes were preserved. No runtime, network, installer or scientific redesign.
- `SOURCE_PROVENANCE.json` retains upstream ELF hashes separately as
  `upstream_sha256`, with updated installed candidate `sha256` identities.
- Package-level hash manifest and English documentation were updated.

## Verified offline before packaging

- ZIP parent hash and source manifest, 33/33: PASS.
- Exact 102 old build-path occurrences in eight ELF artifacts: identified.
- Candidate contains no original personal-build-directory reference: PASS.
- ELF `PT_LOAD` layouts, dynamic linking metadata and exported symbols:
  unchanged for every transformed binary; all differences in loaded segment
  bytes are restricted to the five diagnostic string regions and
  ELF section-header metadata fields (which are not runtime code): PASS.
- Native code execution has NOT been tested for this modified ELF candidate.
  Successful R1.1 native Ubuntu tests must not be relabeled as R1.2 tests.

## Limitations

No build-from-source reproducibility claim is made; GNU build IDs may still
identify the upstream code build although diagnostic path strings have been
sanitized. Full upstream source provenance and license/redistribution approval
remain pending. Fresh Ubuntu 22.04.5 x86-64 one-shot regression of MINIMAL,
TEST and DIAGNOSTIC is required before any candidate promotion. Scientific
PASS with shutdown anomaly is not a clean shutdown or real-time qualification.
Physical ASCII-safe paths, no symlinks, no move-after-first-start, a fresh
results registration and available debug ports remain mandatory.
