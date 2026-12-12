# Benchmark+ — Host platform and prerequisites (R4 Licensed, consolidated technical revision)

For the ordinary workflow and current examples see the [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md).

## Declared host platform

- **Reference platform:** Ubuntu **22.04.5 LTS**, x86-64/amd64; no other OS or
  CPU architecture has been qualified for this prebuilt runtime.
- **Python:** 3.10 or newer in the declared candidate scope; the verified local
  reference was **3.10.12**. Availability on all newer Python releases is **not**
  guaranteed by this claim.
- **Shell:** Bash 5. Required Linux utilities include GNU coreutils
  (`sha256sum`, `cut`, `tee`, `date`, `stat`, `timeout`, `realpath`, `readlink`,
  `mkdir`, `cp`, `cat`, `sort`, `wc`, `head`, `tail`), findutils, GNU
  grep/sed/awk, tar, gzip, Linux `/proc`, and POSIX file locking.
- **Extraction:** a ZIP extraction tool such as `unzip` for the distribution.
  `file` and binutils `readelf` are used for optional read-only binary/dependency
  inspection; they are **not** required for S04 mathematical calculations.
- **System runtime libraries (from static inspection):** `libc.so.6`,
  `libm.so.6`, `libstdc++.so.6`, `libgcc_s.so.1`, the
  `/lib64/ld-linux-x86-64.so.2` ELF interpreter, and supported versions of
  those APIs. Highest observed imported GLIBC version: **2.34**.
  Static dependency inspection does not prove a fresh target has all libraries.

## Included in the distribution — no separate MARTe2 installation

Five independently installed runtime trees contain nine authenticated ELF64 files each (45 paths). The main runtime includes: `MARTeApp.ex`, `MARTe2.so`,
`ConstantGAM.so`, `IOGAM.so`, `LinuxTimer.so`, `FileDataSource.so`,
`LoggerDataSource.so`, `libDebugService.so`, and `libTcpLogger.so`.
The other trees are used by S05 Debug Idle, S05 Debug ACTIVE, S06 Debug Idle
and S06 Debug ACTIVE. All 45 ELF files are byte-identical to the controlling
R4 baseline. The archive also includes the launchers, validators, six individual
Statistics sources and Comparative Statistics. No compiler or global MARTe2
installation is required.

## Statistics dependency table

| Capability | Additional dependencies | If absent |
| --- | --- | --- |
| Benchmark+ menu and bundled MARTe2 scenarios | Host prerequisites above | Host may not run the suite |
| Statistics eligibility checks and JSON-only descriptive analysis | Python standard library | JSON-only path remains available |
| Statistics RUN/CAMPAIGN rendered charts | **NumPy**, **Matplotlib** and suitable display/backend for interactive charts | Rendering may fail; JSON path may remain available |
| Statistics CAMPAIGN PDF (menu 16, mode 3) | **NumPy**, **Matplotlib**; headless PDF uses `MPLBACKEND=Agg` | PDF export cannot succeed; no automatic installation |
| Comparative Concise (16 → 7) | Standard library for the terminal table. Matplotlib and a usable interactive desktop backend for the table window | The same rows are shown in the terminal |
| Comparative Extended (16 → 7) | NumPy and Matplotlib visible to the menu's Python interpreter | Bundle rendering requires these packages |
| Automatically displaying a successfully generated PDF | GUI desktop session, executable **`/usr/bin/xdg-open`** (commonly `xdg-utils`) and a configured PDF viewer | PDF is still saved; auto-open is skipped/unsuccessful |
| Debug Idle mode 2 campaign/run previews | Optional `/usr/bin/pdftotext` and `/usr/bin/pdftoppm` (`poppler-utils`), `/usr/bin/xdg-open`, GUI and TTY | Native JSON analysis remains available; no automatic installation |

The reference Ubuntu Python package versions in the successful local test were
**NumPy 1.21.5** and **Matplotlib 3.5.1**. These are **verified reference
versions**, not a blanket compatibility promise for every different combination.

The installer **checks** host prerequisites after installation but does **not**
install Python packages, a PDF viewer, system tools or OS libraries; it does not use sudo or network access. A student/operator must
prepare the host prerequisites through approved system administration channels.
Main menu **16** opens Statistics. Options **1–6** analyze one source and
option **7** compares three existing campaigns for S04 or S06. The Core and S04
paths use the central registration. S06 Debug Idle and Debug ACTIVE Statistics
authenticate and resolve their dedicated producer registrations automatically.
The existing standalone Statistics CLI offers `--check-dependencies`.

## Feature-specific readiness — check before native execution

The base reference OS alone is **not** a guarantee that all features work.
The new host checker keeps installer success separate from operational
readiness and reports explicit `HOST_CHECK_*` fields. It returns code **2**
when any required static prerequisite for the *full suite* is missing, or
when the host is outside the tested reference. This **does not prevent** an
authenticated, offline installation. A code **0** means only that the checked
static/host prerequisites are present, **not** that every native campaign
has been validated.

| Menu path | Required beyond the reference OS and base utilities | Scope of check |
| --- | --- | --- |
| 1–4, 7, 10, 13 | Bundled MARTe2 ELF dependencies, writable separate local folders | Static ELF lookup; native tests remain necessary |
| 5, 8 | DebugService and local ports TCP 8080 / UDP 8081 as required by the module | A ready host cannot guarantee ports will still be free at execution |
| 6 and 9 — S03/S04 Debug ACTIVE | `unshare`, `ip`, `sh`, `/proc/net/tcp`, `/proc/net/udp`; rootless `unshare -Urn`, private loopback only | Mandatory no-host-network fallback; separate module gate remains authoritative |
| 11 — S05 Debug IDLE | `ss` (iproute2), original S05 producer and its separate runtime/pins | Original `start.py --check` is required as a further admission |
| 14 — S06 Debug IDLE | `ss`, embedded authenticated producer/runtime, safe private storage | Original S06 and embedded S05 producer gates remain authoritative |
| 16 — Statistics JSON and Concise terminal | Python 3.10+ standard library, admitted authentic source campaigns | An empty list is not PASS |
| 16 — Statistics charts/PDF and Comparative Extended | Importable NumPy and Matplotlib; `MPLBACKEND=Agg` for headless PDF | An import probe is not evidence authentication or scientific qualification |
| 12 — S05 Debug ACTIVE | Independent runtime, non-root user, readable procfs and free host Debug ports | Original module gates remain in force |
| 15 — S06 Debug ACTIVE | Independent runtime, non-root Ubuntu 22.04 user, `/usr/bin/python3` (3.10+) and tools on `/usr/bin:/bin`; readable `/proc/self/stat`, `/proc/net/tcp`, `/proc/net/udp` and writable private module state | Original read-only and native gates remain in force |
| Optional PDF open | GUI, `xdg-open` or compatible viewer, configured PDF handler | Viewer request may be asynchronous; closure-to-return is not guaranteed |

The rootless namespace check can temporarily enable `lo` **only inside a
new, unprivileged namespace**; it does not modify host networking, install
packages or use sudo. If the kernel refuses isolation, S04 ACTIVE must
stop rather than fall back to host TCP/UDP networking. Rootless namespace
support is an **additional feature requirement** not yet formally adopted
as a replacement for the frozen original minimum host contract. Refer to
`S04_ACTIVE_HOST_REQUIREMENTS.md`.

No general CPU core count, CPU model, clock frequency or RAM threshold has
been established. Installation space is estimated from the authenticated
payload and registration, rounded to the intended filesystems' blocks with
directory allowance. The installer checks capacity before writing payload
bytes. The installation makes one on-disk copy. Results and reports grow
according to the selected scenario, duration, run count and retained outputs.
An account with a non-ASCII physical HOME is outside the existing F02
path policy. The installer does not fetch or install missing prerequisites.

## Paths and storage

Source extraction, install prefix, and results root must be **three separate,
physical, user-owned locations**, with no symbolic-link substitution. The
installer enforces an **F02 ASCII path policy**: path components can contain
letters, digits, spaces, dots, underscores and hyphens; no control characters,
shell punctuation or non-ASCII characters. The entire physical HOME prefix is
subject to this policy even when an alternate prefix or XDG destination is
chosen. Every applicable source, suite, results, campaign and report directory
must satisfy its feature's physical-path and ownership checks. The installer
shows canonical destinations before consent. It does not accept a symbolic-link
substitution during copying, launch or evidence admission. Some otherwise compatible machines with non-ASCII user
names are therefore outside the candidate's current supported path scope.

The installer registers the chosen absolute results path in the installed
`common/runs_root.path`. **Re-run installation from the source ZIP on each PC;
do not transport a previously installed tree** to another user/computer. S04 Core and H4 Debug Idle campaigns are read-only inputs in the locally
registered results root. The H4 branch requires a completed Standalone V2
campaign with matching recorded suite/root, uses unchanged H4 V2 native science
validation, and repeats validation after sample acquisition. There are no
private-copy prerequisites. Reports stay outside sources in
`~/Benchmark Statistics Reports Debug Idle` (H4) or
`~/Benchmark Statistics Reports P4` (Core). No original evidence writes.

No loader RPATH/RUNPATH is pinned to the build machine. Historical compilation
paths in the unchanged ELF bytes can appear in diagnostics. Static inspection
found no developer-specific loader paths. Source language and complete runtime
reachability of stored strings remain unverified. A separate clean Ubuntu machine test is still required.

## Qualification and redistribution limits

The reference PC passed selected local S04 Core/Statistics functional tests;
**fresh-target portability and real-time timing are not qualified**.
Known shutdown anomalies remain. Distribution license/source obligations remain
open; read `R4_NOTICES.md`. GitHub download was observed on 7 December; that does not establish formal redistribution clearance.

## Integrated installer and host diagnostics

The installer checks host prerequisites after completing an authenticated copy.
On a default installation, rerun that diagnostic from any directory with the quoted launcher and `--check-host` (checks host readiness without installing software or launching MARTe2; the temporary private loopback probe does not alter host networking). Stop if the needed feature is refused:

```bash
"$HOME/Benchmark Suite/run-benchmark.sh" --check-host
```

Use the quoted path printed by the installer when you chose a custom prefix.
Readiness is reported per feature. The checker probes the menu's PATH Python
with user-site packages disabled for rendering, the optional absolute
`STATISTICS_H4_PYTHON` override for S04 Debug Idle, and the fixed system Python
for S06 Debug ACTIVE. It checks loader resolution separately for each of the
five authenticated runtime trees. It reports current host TCP 8080 / UDP 8081
occupancy when `ss` is available. The isolated S03/S04 ACTIVE feature checks
its own private namespace and does not use those host ports. Optional graphical
capabilities are verified at display time. These checks neither start payload
binaries for native runs nor qualify performance.

New installations default to `~/Benchmark Suite` and `~/Benchmark Results`. For each fresh installation select a distinct empty results folder explicitly; do not reuse an old producer registration.
The installer does not fetch or install Python packages, libraries, or viewers.

## Separate S05 Debug IDLE R1.2.1 host gate

Menu option 11 runs an independent S05 Debug IDLE R1.2.1 candidate under
Python 3.10+ with its own pinned MARTe2, Components, DebugService and TCPLogger
ELF binaries. A writable, physical ASCII-safe final installation path is
mandatory (no symlink or post-start relocation). Runtime tools include
`ss` from iproute2, Bash, GNU `sha256sum` and `timeout`; local Debug ports
TCP 8080 and UDP 8081 must be available and access checks must not be bypassed.
S05 Debug IDLE writes run data under the private external
`<RESULTS_ROOT>/S05_DEBUG_IDLE` directory. Its registration and scenario
archives stay in the installed producer. Each run requires explicit
confirmation. R1.2.1 has standalone DIAGNOSTIC scientific evidence with known
shutdown anomaly. The 7 December integrated DIAGNOSTIC run also reported functional/semantic PASS and DEBUG_IDLE_RESULT_VERIFICATION=PASS after a new results root was selected. Other profiles and RT qualification are not established by that observation; formal redistribution clearance is separate.
