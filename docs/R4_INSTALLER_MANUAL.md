# Benchmark+ — Installer manual (R4 Licensed, consolidated technical revision)

For the full, source-checked student workflow and fresh-directory examples see the [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md). Use the suite only in authorized local academic scope. Public asset access does not establish formal release clearance or qualification. Use only a maintainer-approved matching executable ZIP and receipt; the consolidated revision has no verified public asset names yet. Do not overlay this revision on an earlier installation.

## 1. Prepare the host

Use Ubuntu 22.04.5 LTS amd64 with the operating system, Python, Bash and GNU
utility prerequisites described in `R4_REQUIREMENTS.md`. For full Statistics
charts/PDF capability, ensure Python can import **NumPy** and **Matplotlib**.
For automatic PDF display, prepare `/usr/bin/xdg-open`, a graphical desktop
session and a configured PDF viewer. The bundled MARTe2 runtime is already
included. **No dependencies are fetched or installed by this installer.**

## 2. Check source integrity (no installation)

From the authenticated extracted `benchmark-plus-r4` source directory, `sha256sum --check SHA256SUMS.txt` reads the listed files and checks their digests; `bash ./install.sh --help` prints help and does not install. Verify the external ZIP digest first. These commands do not write files or launch MARTe2; stop on a hash failure:

```bash
sha256sum --check SHA256SUMS.txt
bash ./install.sh --help
```

File hashes attest byte integrity against the supplied digest; they are not
signatures or licensing approval.

## 3. Install in a fresh prefix

The next command **writes files** into a new, empty user-owned directory; it
must not point to an existing populated installation. Run it from the same
extracted source directory: `bash` executes the installer and `--prefix` sets its destination. Before confirmation choose a separate empty results directory for this installation, not an old default:

```bash
bash ./install.sh --prefix "$HOME/Benchmark Suite P4 Student Test"
```

The installer asks for the results directory and prints Source, Prefix and
Results. Enter the actual absolute path of a distinct empty results folder, then inspect each location before typing the exact word **`yes`**. A shell variable called RESULTS does not change the prompt. The installer may accept a disjoint populated results folder, but this can block later private producer registration; do not reuse it for a new installation. The installer checks available space on the chosen
filesystems before copying the payload or writing the registration. No MARTe2
process starts during installation. After the files are installed,
it runs `host_check.py` in read-only diagnostic mode and asks whether to open
the main menu (default No); a simulation still requires separate confirmation.

Defaults: installation under `$HOME/Benchmark Suite` and results under
`$HOME/Benchmark Results`; these names are dynamically resolved for the
current student and contain no developer-specific path. If
`MARTE_ACADEMIC_RUNS_ROOT` is set, it proposes that existing results root.
An advanced user can specify `--prefix ABS_PATH` or use XDG locations explicitly.
The installer requires private user-space paths beneath HOME or an allowed
explicit XDG location. Components must satisfy the F02 ASCII restrictions in
`R4_REQUIREMENTS.md`; legal **spaces** are supported. The installer presents canonical paths before
consent and opens those paths without following links during copying. It refuses
non-ASCII components, ambiguous `.`/`..`, and unsafe ownership or permissions.
An alternate prefix cannot bypass an unsupported physical HOME.

Source, prefix and results must remain pairwise physically disjoint. A
populated prefix is refused, **not repaired or overwritten**. Existing results
are preserved; the installer writes the newly selected runs-root registration
to `common/runs_root.path` within the new prefix. Do not copy that absolute-path
registration from one computer to another.

## 4. Start, verify and diagnose the host (no simulation required)

From any directory, run these commands in order. The first quoted launcher with `--verify-only` checks installed bytes, the second with `--check-host` checks host readiness without installing software, and the third opens the interactive menu. Each runs without starting a simulation. Stop on integrity or relevant host-check failure before continuing:

```bash
"$HOME/Benchmark Suite P4 Student Test/run-benchmark.sh" --verify-only
"$HOME/Benchmark Suite P4 Student Test/run-benchmark.sh" --check-host
"$HOME/Benchmark Suite P4 Student Test/run-benchmark.sh"
```

Expected from the first command (the second checks optional host prerequisites):

```text
R4_SUITE_INTEGRITY=PASS
MARTe2_EXECUTED=NO
```

Python `-B` disables bytecode cache writes. Opening the menu does not run a
simulation. Simulation launch and Statistics output creation require their own
explicit confirmation. Option **13** opens S06 Core. Option **14** opens
the separate S06 MARTe Debug IDLE producer, and **15** opens S06 Debug ACTIVE.
Option **16 — Statistics** offers **1 S04 Core**, **2 S04 Debug IDLE**,
**3 S04 Debug ACTIVE**, **4 S06 Core**, **5 S06 Debug IDLE**,
**6 S06 Debug ACTIVE**, and **7 Comparative Statistics**. The S06 Debug
branches resolve their respective authenticated external results roots.
Option **17** changes the central results directory before any S05/S06
Debug IDLE or ACTIVE producer registers its own results. Existing results
stay at their original paths. Each Statistics validator makes its own
admission decision. Listing a campaign does not establish scientific PASS.

**Host-check status:** an authenticated installation may finish even if
`HOST_CHECK_FULL_SUITE_STATIC_PREREQUISITES=NO`. In that case
The quoted launcher command with `--check-host` exits with code `2` and the installer warns
that the environment is not fully ready. This is **not an installer integrity
failure** and is **not permission** to start an unsupported module. The check
can briefly create a private, unprivileged loopback-only namespace to assess
S04 ACTIVE support. It never changes the host's network configuration or
starts MARTe2. See `R4_REQUIREMENTS.md` for feature-specific gates.

## 5. What the installer does not do

- It does not install NumPy, Matplotlib, system libraries, a PDF viewer or GUI.
- It does not launch MARTe2, run real-time tests, contact a network or use sudo.
- It does not erase, migrate, modify or repair old results.
- It does not register a system-wide program or reuse another user's paths.
- It does not qualify a new computer or authorize publication to students.

If the installed verifier admits startup and no S05/S06 Debug IDLE or
ACTIVE results registration exists, menu option **17** can register an
existing safe folder as the central results directory. To retry an interrupted install, use a **different new
prefix**; preserve any partial prefix for investigation rather than deleting
it. On integrity or path validation failure, stop and examine the source.

Statistics entry **7** offers Concise and Extended for S04 and S06.

For Statistics usage and report handling, see `STATISTICS_IN_MENU.md`; for
known MARTe2 anomalies and licensing restrictions, see `R4_KNOWN_ISSUES.md`
and `R4_NOTICES.md`.

## S05 MARTe Debug IDLE R1.2.1 (menu option 11)

The installer adds the authenticated integrated S05 R1.2.1 producer to a
separate subdirectory of the new suite. Its native runtime and compiled
ELF SHA-256 identity pins differ from both Benchmark+ Core and the older
producer bundled by S06 Debug IDLE R0.4.1. No binaries are substituted.
The installed prefix must be a physical, writable, ASCII-safe final path.
At first normal launch, the S05 producer registers the private external
`<RESULTS_ROOT>/S05_DEBUG_IDLE` directory. Its `suite/common/runs_root.path`
registration is stored in the installed producer. Do not relocate the installed suite
thereafter or copy another user's results registration. The parent menu
launches this S05 in foreground and clears only inherited Core-specific
runtime overrides in the S05 child; other menu branches remain unchanged.
Earlier standalone DIAGNOSTIC and the 7 December integrated DIAGNOSTIC run have local data PASS with a known shutdown anomaly. A prior results-root collision was resolved by selecting a fresh root before private registration; no other data were migrated. The complete guide gives exact markers and the current limitations.
