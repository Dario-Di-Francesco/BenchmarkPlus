# R0.6 — S05 ACTIVE private one-shot contract

This candidate is for one isolated academic trial, not a general-purpose
debugger authorization. It reuses S03-H4 I12 TCP framing, monitor/trace command
semantics, the process-group and loopback-connection attestation and the
unchanged S05 H3 runner / H4 wrapper / scientific validator.

Supported real commands in the private path: DISCOVER, VALUE, FORCE, UNFORCE,
TRACE on/off, MONITOR and UNMONITOR, limited by exact S05 source/type/ID
selection and the originally documented I11 operation combinations.

The scenario must be MINIMAL with N=2 M=1 P=2 SEED=12345 FREQ=100
CONST_VALUE=1000 and a duration between 12 and 30 seconds. Exactly one FORCE
on the terminal output DDB_1/S_1 to the fixed value 2001 is allowed, baseline
1001. DDB_0/R_1 may be observed. For simultaneous TRACE+VALUE+MONITOR+FORCE
choose a newly generated **private** scenario with duration at least 15s.

No commands are transmitted to another process: only a private setsid session
with original I12 listener/accepted socket proof at 127.0.0.1:8080 qualifies.
The first DISCOVER response is untrusted until session ownership has been
proven. Invalid identity, name, type, size, value, ACK, effect, restoration,
UDP framing or lifecycle state fails closed. After an attempted force, the
closeout attempts UNFORCE only while owner identity can still be proven.
No backup or original scenario is changed. The old scientific validator is
unchanged: its scientific FAIL under deliberate forcing is not rewritten.
Shutdown anomaly is still open and timing is NOT_QUALIFIED.

No real native execution has occurred for this candidate yet.
