# S05 R0.7 Stage 3.3: isolated 20 Hz probe

The 100 Hz source is preserved. This test changes only the authenticated
scenario frequency from 100 Hz to 20 Hz (nominal period 50 ms), with N=2,
M=1, P=2, SEED=12345, duration=20 seconds, CONST_VALUE=1000, MINIMAL,
selected DDB_0/R_1 and DDB_1/S_1, and S_1 FORCE=2001.

The runtime gate accepts exactly this new 20 Hz/20 s setting or the original
100 Hz authorized setting; all other frequency settings remain blocked.
The academic S05 generator is untouched. `prepare_20hz_trial.py` creates
the native-authenticated scenario, checks it, registers a private results
location and writes a revalidated plan. No general-purpose FORCE path.

Live VALUE checks still require two exact readings. An extra diagnostic
`value_probe_evidence` array records phase, target, expected value, actual
readings and whether they matched even when the controller fails. No extra
reads or widened timing windows are introduced, so the comparison is fair.

Test remains non-RT-qualified and requires full native evidence and clean
shutdown for overall ACTIVE PASS. The known shutdown anomaly is open.
