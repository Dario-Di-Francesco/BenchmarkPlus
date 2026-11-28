# Portability and open release conditions

- New S05 requires physical ASCII-safe absolute paths, not Unicode. Spaces pass
  offline preparation. This is an explicit regression relative to the prior
  R1.1.13 Unicode preparation path; retain the upstream restriction pending a
  separate compatibility decision. No symlink alias or path sanitization bypass.
- Private result registration uses the actual install location; explicit
  relocation of a moved installation is supported, not relocation of original
  native evidence. Old copies and prior absolute metadata must remain intact.
- Operational paths are resolved from the physical installation and registered
  results. The DEV producer manifest pins the portable S04 helper derivative
  separately. Historical originals and the original producer manifest are
  retained with the Arbiter evidence. Bundled native objects may retain
  historical build-path strings in diagnostics.
- No new dependency on the user's prior installs; all native assets derive from
  the sibling authenticated S05 package and per-run private copies.
- The 30 ms/extended-window/ASCII contract requires Human Authority review
  before native testing. The known CycleTime MONITOR limitation, original MARTe2
  shutdown anomaly, Counter discontinuity history, exact intra-cycle uncertainty,
  resource-statistics completeness (90 s producer sampling cap), redistribution
  provenance/licensing, CPU/RAM requirements and second-host Ubuntu qualification
  remain open. No new native validation or RT qualification.
