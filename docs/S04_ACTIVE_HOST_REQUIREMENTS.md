# Minimum host requirements — S04 R4.2-B ACTIVE addendum

**Candidate-level documentation, not an amendment to the frozen Benchmark+ installer requirements. The Human Authority and installer/Cleanup owner must approve any addition to a distributed student requirements contract.**

## Reference platform already declared by Benchmark+

- Ubuntu **22.04.5 LTS**, x86-64/amd64; Python **3.10 or newer** in the declared candidate scope (not a guarantee for every newer interpreter).
- Bash **5**, GNU coreutils, findutils, grep/sed/awk, tar/gzip, Linux `/proc`, POSIX file locking, required system C/C++ shared libraries. Highest imported GLIBC version reported by the reference installer: **2.34**.
- An **independently installed** and authenticated Benchmark+ suite with its own registered results directory, installed by the approved installer. The nine ELF runtime artifacts are bundled with that installer; no separate compiler, MARTe2 installation or network download is required by the existing candidate.
- **F02 physical ASCII paths:** HOME, extracted source, installed suite and results paths use only ASCII letters/digits/spaces/dots/underscores/hyphens; no symlink substitutes. Source, install and results must remain separate user-owned physical directories.
- The 2026-11-19 reference file is `benchmark-plus-r4/docs/R4_REQUIREMENTS.md` in `BENCHMARK_PLUS_R411_R5_2_ENGLISH_PORTABLE_STUDENT_INSTALLER_20261119(8).zip`.

## Additional essential requirement for R4.2-B ACTIVE

**R4.2-B needs an unprivileged user and network namespace, not merely Ubuntu 22.04.5.** The host must provide:

1. `unshare` (util-linux), `ip` (iproute2) and a POSIX `sh`.
2. Kernel policy and user-account permissions allowing `unshare -Urn` without `sudo`.
3. Permission to activate only the loopback interface (`ip link set lo up`) inside the new isolated namespace.
4. Linux `/proc/net/tcp` and `/proc/net/udp` for session and socket ownership checks.
5. An intact physical, user-owned install/results layout meeting the original runtime trust policy.

The launcher **fails closed** if the namespace cannot be created; it does not fall back to exposing DebugService's `0.0.0.0:8080` listener on the host network. The new `--check-host` mode probes this requirement in a short-lived namespace without starting MARTe2. It also checks the required GNU tools and reference Python/Bash environment. The existing installed Benchmark+ host check remains authoritative for its own dependency and ELF inspections.

**Important limit:** the November 19 installer requirements did not include the new unprivileged namespace capability. Thus compliance with the older listed Ubuntu/Python/Bash minimum **alone is not sufficient** to guarantee R4.2-B ACTIVE works. This addendum records the necessary condition; it does not silently change the approved minimum host contract.

## Statistics-related dependencies belong to Statistics, not this launcher

NumPy, Matplotlib, desktop PDF viewers and optional Poppler utilities are relevant to the **Statistics** charts, PDFs and previews as specified by the Statistics/installer contracts. They are **not introduced as new requirements for merely selecting a campaign in this S04 ACTIVE menu**. This bundle does not perform Statistics analysis or report rendering.

## Unresolved boundaries

No numeric RAM, storage or CPU-core minimum was found in the inspected reference installer requirements; do not invent one. This is not a fresh-PC qualification, a proof that every student account permits namespace creation or a real-time benchmark. Redistribution licensing and provenance obligations are not resolved by an English/path correction.
