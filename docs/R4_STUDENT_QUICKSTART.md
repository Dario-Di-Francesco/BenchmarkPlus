# Benchmark+ — Student Quick Start

> **Documentation update — 14 December 2026 (R4.2).** This revision incorporates the acknowledged TRACE OFF correction in S03-H4/S04 ACTIVE and the S04 ACTIVE Statistics correction for sessions without FORCE. The reported functional test programme completed 295 native runs across two R4.2 candidates (223 on TRACE-only; 72 on TRACE + Statistics), 22 Statistics/Comparative analyses and one expected non-native refusal. The release packaging updates documentation and its integrity pins only. No official ACTIVE PASS or real-time qualification is implied.

**Goal:** start with no Benchmark+ installation, obtain the approved distribution, install it, verify your computer and run one introductory S01 scenario. You do not need to compile MARTe2, use the debugger, or read the whole manual first. The [complete student guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) covers every later operation.

## 1. Check your computer

Use a normal, authorized academic Ubuntu 22.04.5 LTS x86-64/amd64 workstation with Bash 5 and Python 3.10+. The runtime is bundled. You need compatible system libraries, GNU/Linux tools and sufficient free space. For charts/PDF later, NumPy and Matplotlib must be available to the menu Python; a PDF viewer is optional. See [requirements](R4_REQUIREMENTS.md) for all host and feature-specific checks.

Open a Bash terminal. From any directory, the following commands only read information: `cat` prints the operating system identification, `uname -m` the architecture, the two `--version` commands the interpreter versions, `df -h` the disk usage in human-readable units and `id -u` your user ID. Do not proceed as root (ID 0) or on an unsupported platform; no files are changed.

```bash
cat /etc/os-release
uname -m
python3 --version
bash --version
df -h "$HOME"
id -u
```

If dependencies are missing, have an authorized administrator install only the required tools. For the reference Ubuntu platform, from any directory, `sudo apt update` refreshes system package indexes over the network and modifies system state. Inspect all warnings, especially signature failures; do not continue on a repository verification error.

```bash
sudo apt update
```

After a satisfactory index update, an authorized administrator can run the following full-feature example from any directory. `sudo apt install` installs the listed missing packages and their dependencies after interactive consent; it can download software and modify the system. Omit unneeded packages (for example `curl` if you use the browser, or viewer packages if no viewer is needed). Do not use sudo to install or run Benchmark+ itself. Do not bypass repository signature checks.

```bash
sudo apt install curl unzip python3 python3-numpy python3-matplotlib iproute2 util-linux xdg-utils evince poppler-utils
```

## 2. Download the correct two files

Open the project's [GitHub Releases](https://github.com/Dario-Di-Francesco/BenchmarkPlus/releases) or [GitFerrari Releases](https://git.ferrarinas.it/dario/BenchmarkPlus/releases). Select `BENCHMARK_PLUS_R42_FINAL_CANDIDATE_20261214.zip` and its **matching ZIP SHA-256 receipt** from the maintainer-approved R4.2 release (planned tag `r4.2-final`). Do not download the automatically generated `Source code (zip)` as a substitute. The MARTe2 and MARTe Debug source companions remain optional for student inspection; you do not need them to install and run the benchmark. Stop if the approved matching pair is unavailable.

Keep the installation and evidence private. All relevant physical paths, including HOME, must satisfy F02 (ASCII letters, digits, spaces, dots, underscores and hyphens; no symlink aliases or unsafe path components). Use a fresh workspace for every new installation.

From any directory in the same Bash terminal, `umask 077` makes new files private by default in this shell. `mktemp -d` creates a unique directory under HOME and assigns its absolute path to `TEST_ROOT`; `mkdir` makes Downloads; `cd` enters it; `printf` prints the workspace path. `&&` stops on failure. These commands create only local directories and shell variables. Keep this terminal open.

```bash
umask 077
TEST_ROOT=$(mktemp -d "$HOME/BenchmarkPlus-Student-XXXXXX") &&
mkdir "$TEST_ROOT/Downloads" &&
cd "$TEST_ROOT/Downloads" &&
printf '%s\n' "$TEST_ROOT"
```

Save the two approved files in the newly created Downloads folder (inside the printed workspace). Do not rename them or overwrite another version.

## 3. Verify and extract

From Downloads, in the same terminal, `read -r -p` asks for the literal ZIP basename and stores it in `MAIN_ZIP`; the test requires a nonempty `.zip` filename without a directory or leading dash, naming an existing file. `cat --` prints the matching receipt. These are read-only apart from the variable. Use the exact downloaded filename (including `.zip`); do not type a placeholder. Inspect the receipt: it must contain the digest and that exact archive name as its sole archive entry. The example uses the normal accompanying `<archive>.zip.sha256` name. If the receipt has another name, consult the full guide before proceeding.

```bash
read -r -p 'Approved executable ZIP filename: ' MAIN_ZIP
[[ -n "$MAIN_ZIP" && "$MAIN_ZIP" == *.zip && "$MAIN_ZIP" != */* && "$MAIN_ZIP" != -* && -f "$MAIN_ZIP" ]] &&
cat -- "$MAIN_ZIP.sha256"
```

Still in Downloads, `sha256sum --check` reads the receipt and compares it with the downloaded archive. It does not modify anything. Require `OK` for the expected ZIP and exit status zero. Stop on any mismatch; a digest checks bytes, not a digital signature or permission to redistribute.

```bash
sha256sum --check -- "$MAIN_ZIP.sha256"
```

Only after success, `unzip -qn` extracts quietly without overwriting (`-n`) to a new Source directory (`-d`), `cd` enters the actual package root and `sha256sum --check --quiet` verifies its internal manifest. Run this from Downloads in the same shell. It creates a new source tree, then checks the recorded files without running them. No output from the quiet check is normal on success; any error means stop. Do not extract into an old tree or use an unverified ZIP.

```bash
unzip -qn "$MAIN_ZIP" -d "$TEST_ROOT/Source" &&
cd "$TEST_ROOT/Source/benchmark-plus-r4" &&
sha256sum --check --quiet SHA256SUMS.txt
```

## 4. Install once in a fresh location

From the authenticated extracted `benchmark-plus-r4` directory, assign new absolute `SUITE` and `RESULTS` paths inside your workspace. The assignments change only shell variables. `mkdir` creates an empty results directory (fails if it exists), `printf` shows its path, and `bash ./install.sh --prefix "$SUITE"` launches the authenticated installer with a fresh prefix. It verifies source/destination and writes a local installation only after consent. It does not fetch packages or start MARTe2. Stop on any error or unexpected destination.

```bash
SUITE="$TEST_ROOT/Benchmark Suite"
RESULTS="$TEST_ROOT/Benchmark Results"
mkdir "$RESULTS" &&
printf '%s\n' "$RESULTS" &&
bash ./install.sh --prefix "$SUITE"
```

**Important: the variable RESULTS does not configure the installer.** At `Results directory [...]`, type the actual absolute results path printed above, without quotes or the literal `$RESULTS`. Do not accept the previous/default directory if it is not your intended new empty folder. Review Source, Prefix and Results. Type the exact word `yes` to install, and press Enter or type `n` when offered to open the menu. The installer refuses a populated prefix. The source, installation and results directories must stay disjoint; do not delete, move or overwrite earlier evidence.

## 5. Verify the installation and open the menu

From any directory in the same shell, the quoted launcher path identifies this installed suite even when it contains spaces. `--verify-only` checks installed integrity; `--check-host` checks prerequisites without installing software or starting MARTe2. A host isolation probe may create a temporary private namespace with its own loopback; it does not change host networking. `&&` requires the integrity check to succeed first. Stop on any integrity or relevant feature-prerequisite failure.

```bash
"$SUITE/run-benchmark.sh" --verify-only &&
"$SUITE/run-benchmark.sh" --check-host
```

On the reference, integrity should report `R4_SUITE_INTEGRITY=PASS` and `MARTe2_EXECUTED=NO`; a fully ready static Host Check includes `HOST_CHECK_FULL_SUITE_STATIC_PREREQUISITES=YES` and `HOST_CHECK_REALTIME_QUALIFICATION=NO`. Per-module gates still apply. Do not interpret `CLEAR_AT_CHECK` or `PASS_WITH_MODULE_GATES_PENDING` as permission to start any scenario. Check the actual result even if the installer succeeded.

From any directory in the same terminal, the following opens the installed menu after startup verification. It does not start a simulation. Later menu choices can write local evidence or launch a confirmed native run.

```bash
"$SUITE/run-benchmark.sh"
```

## 6. Your first simulation — S01

The following is a menu walkthrough, not a shell command. On the 12 December reference, S01 is choice 1 and uses a fixed introductory workload. The five-second example was observed in the original 7 December local installation; it is not a new test or a universal PASS guarantee.

| Screen / prompt | Enter |
| --- | --- |
| Main menu selection | `1` (S01) |
| Simulation duration [seconds] | `5` |
| Review scenario and duration | Confirm they are correct |
| `Start execution? [y/N]:` | `y` only if you are ready |

Read the Counter and CycleTime console output. Find the final launcher result and the printed `RUN_DIR`. Open that directory in your file manager; it contains the run log and original validation/summary files. The observed S01 run produced `PASS_WITH_KNOWN_SHUTDOWN_ANOMALY` (launcher RC 10). That is not clean shutdown or qualified timing. If a gate refuses execution or closeout is unverified, preserve evidence and ask for authorized assistance; do not automatically retry. If the actual menu or verdict differs from the walkthrough, consult the guide for the installed revision rather than guessing.


## 7. Choose S05/S06 parameters inside the nominal prudential region

When you later move from the fixed introductory scenarios to **S05** or **S06**, Benchmark+ lets you choose the workload parameters `N`, `M`, `P`, `SEED`, `CONST_VALUE`, `FREQ` and `DURATION`.

For the operating-domain chart, the key derived quantity is the total number of recorded signals:

`S = (M + 1) × P + 3`

The extra 3 signals are **Counter**, **Time** and **CycleTime**.

The unchanged documentary prudential boundary is:

`f_max = 189.95 − (199/378) × S`

The exact implemented inside-region condition is:

`3780 × FREQ + 1990 × S ≤ 718011`

### How to use this simply

1. **Choose small `N`, `M` and `P` values first.** For example, N=M=P=5 is a small documented workload. M and P determine how many signals are recorded.
2. **Compute `S`.** Example: if `M=5` and `P=5`, then `S=(5+1)×5+3=33`.
3. **Choose `FREQ`.** For `S=33`, the prudential boundary is about **172.6 Hz**, so **20 Hz**, **22 Hz**, **55 Hz** and **100 Hz** are all inside the green region (the largest integer frequency inside at S=33 is 172 Hz).
4. **Remember that `N` is still important**, because it changes the workload, but it does **not** change the chart coordinate `S` used by this prudential model.
5. **Prefer the green region for learning.** The yellow region is a documentary margin. The grey region is more exploratory.
6. **Still read the actual run verdict.** Being inside the green region does not guarantee a PASS. Other technical or protocol issues can still stop a run.

### What the automatic recommendations mean

The S05/S06 ACTIVE workflows use the prudential geometry. In the 12 December reference, S05 ACTIVE can display historical recommendations; S06 ACTIVE refuses outside-region scenarios. Follow the actual menu and never bypass a refused plan.

- If your configuration is **inside** the prudential region, this means it is inside the documentary model. It is a **good starting point**, not a promise.
- If it is **outside**, the program may propose nearby historical examples or let you revise/cancel the configuration. This is an advisory aid only. It does **not** convert the configuration into an approved or guaranteed run.
- A **technical stop** such as DISCOVER refusal, metadata refusal, MONITOR incompleteness or closeout verification issues is a separate matter. It does not automatically mean that the operating-domain idea is wrong.

### Safe student advice

For first learning experiments, begin with Core and small values, then use a **MINIMAL** profile and a small observation plan for ACTIVE. One useful coordinate example is N=M=P=5 and FREQ=22 Hz (33 recorded signals). In the R4.1 follow-up, this coordinate was exercised successfully in eight specific ACTIVE runs (two S05 and six S06, across MINIMAL and TEST). The preceding R4 attempts at 22 Hz also included technical stops/refusals; the newer results do not erase them or guarantee other operation plans. The example is not an instruction to reproduce the full 33-signal native validation plan.

The R4.2 STRESS programme also completed both MINIMAL and TEST on S05 and S06 at 33 signals / 170 Hz and 171 signals / 99 Hz. S06 correctly refused 33 signals / 200 Hz without running MARTe2. Start with smaller workloads, keep the same admission rules, and do not infer real-time qualification from these results. CycleTime TRACE + VALUE was exercised; its MONITOR limitation remains.

Read the [operating-domain chart and interpretation](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md#nominal-operating-domain-prudential-region-and-temporal-feasibility) before designing your own ACTIVE experiment.

## 8. Learn the next features

| Goal | Main menu (12 December reference) |
| --- | --- |
| Record and validate binary/semantic signals | 2 S02, 3 S03 |
| Explore profiles and Debug modes | 4–6 S03-H3/H4 |
| Repeat fixed workloads | 7–9 S04 |
| Create one configurable workload | 10–12 S05 |
| Repeat a configurable workload | 13–15 S06 |
| Analyse eligible saved campaigns | 16 Statistics |
| Change the results root before incompatible private registrations | 17 (read full guide first) |
| Exit | 0 |

For an optional next learning exercise, read section 6 of the full guide. Main 7 → DEVELOPMENT (1) → MINIMAL (1) → confirm the displayed three-run, eight-second S04 Core campaign. This is the ordinary source-checked route, not a newly validated run for your machine. After an eligible completed campaign exists, open main 16 → source 1 S04 Core → select the correct campaign → whole campaign JSON + PDF (3, when rendering prerequisites are present) → confirm read-only analysis. Inspect the saved report location. S01 by itself does not populate this campaign selector. Statistics never starts a simulation; a listed campaign is not yet admitted. A published report is not a qualified performance measurement.

For later launches, use the actual absolute launcher path printed by the installer. The shell variables above are not persistent in a new terminal; see section 11 of the [complete guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md#11-results-directory-and-repeat-use). Do not move an installed suite. Keep the original ZIP/receipt, source, installation and results in their original locations.

**Next reading:** [Complete guide](BENCHMARK_PLUS_COMPLETE_USER_GUIDE.md) · [Requirements](R4_REQUIREMENTS.md) · [Known issues](R4_KNOWN_ISSUES.md) · [Statistics](STATISTICS_IN_MENU.md) · [Notices](R4_NOTICES.md).
