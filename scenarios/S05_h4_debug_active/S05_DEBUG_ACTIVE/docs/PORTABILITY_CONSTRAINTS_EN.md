# S05 Academic — Portability status and path requirements

## Current portability claim

This is a **private functional baseline** with bundled MARTe2 Core v1.10.4,
MARTe Debug and native Linux x86-64 artifacts. Offline validation supports
its static packaging and narrow private experiment entry points; the package
has **not** been natively exercised on a second independently configured PC.
Do not label this package universally portable or real-time-qualified.

## Environment

Reference target: Ubuntu 22.04.5 LTS x86-64, Python 3.10+, Bash and
standard ELF runtime dependencies. Preserve executable bits and allow local
TCP 8080 / UDP 8081 for Debug runs. The source archive includes its required
MARTe2 and DebugService libraries; no path to a developer's installation
is a runtime requirement. Exact native compatibility also depends on system
libraries, device permissions, mount options, port ownership and isolation.

## Known restriction: physical ASCII-only paths (OPEN)

The original H3 shared F02 contract, reused by the scientific S05 generator,
runner and Debug launchers, restricts **every component** of the absolute
installation and results path to `[A-Za-z0-9._ -]+`, forbids empty, `.` and
`..` components and rejects symlinked physical paths. An otherwise valid
Ubuntu installation under a Unicode directory or symlink may fail before the
menu or a native launch. The restriction is applied in `start.py`,
`suite/scenarios/S05_academic/s05.py`, `suite/common/paths.sh` and
`suite/common/marte_runner.sh`. It cannot safely be eliminated solely by
changing a text label: registration, config materialization and pinned source
identity depend on the same contract.

**User workaround:** extract to a genuinely physical, private, executable
ASCII-only absolute path. If the home path violates these conditions, obtain
an appropriate directory from your lab administrator. Never bypass the path,
symlink or integrity checks; a symlink to an ASCII-looking location does not
solve this restriction. It is NOT resolved for arbitrary international user
paths in this candidate.

## Historical build paths within binaries

Some bundled ELF binary strings contain source/build directory names from
the machine used to compile the binaries. None of the nine ELF objects has
an RPATH/RUNPATH pointing to that machine. These paths have not been found
to be runtime loading dependencies, but their removal requires a controlled
rebuild or verified symbol-stripping procedure. The binaries are
**byte-identical** to the previously tested functional candidate; do not
patch them directly. The .pyc caches containing temporary build paths
were removed in this distribution.

## Qualifying a future international release

1. Independently test static integrity and a native, bounded smoke on a clean
   Ubuntu 22.04.5 x86-64 host using Python 3.10.
2. Confirm the host can load all ELF dependencies; verify port/process
   ownership, FORCE restoration and native shutdown results separately.
3. If unrestricted Unicode paths are a requirement, propose a separately
   reviewed, coordinated F02-policy revision including source identity,
   directory registration, runner, evidence and negative tests.
4. If embedded ELF build paths must be absent, rebuild artifacts from
   authenticated sources and requalify the resulting binaries.

No second-host native test or real-time certification is asserted here.
