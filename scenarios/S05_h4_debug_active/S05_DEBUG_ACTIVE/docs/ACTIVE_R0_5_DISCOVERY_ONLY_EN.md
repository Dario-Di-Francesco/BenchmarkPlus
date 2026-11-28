# R0.5 focused private DISCOVER-only implementation

New permitted operation: one explicitly requested private native DISCOVER without FORCE.

- `suite/launcher/s05_h4_debug_active_entry.sh`: now requires the seventh, exact argument `--discover-only`; uses the unchanged H3 runner, H4 wrapper, P0 package pins and private session identity.
- `s05_active_runtime.py`: adds `--discover-only`, original H4 TCP framing/ownership and bounded discovery evidence. `--execute` is hard-blocked by the unchanged `NATIVE_EXECUTION_ENABLED=False` in `s05_active_bridge.py`.
- `tests/test_s05_discovery_only_offline.py`: six additional synthetic tests, including a fake protocol ensuring only `DISCOVER` is transmitted, never FORCE/UNFORCE.

The first real Ubuntu discovery is NOT yet verified by this package's offline tests. DISCOVER might return aliases other than the provisional `HelloWorldApp.Data.DDB_i.Signal` strings; all mismatches remain `NOT_VERIFIED`. No claim is made about float64 FORCE, restoration, clean shutdown or real-time timing.

User-provided 12-second scenario and static plan are kept separate from bundled archived three-second reference scenario. The user must copy their own authenticated scenario/plan into a new private extraction.
