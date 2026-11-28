#!/usr/bin/env python3
"""S06 Core student UI: reuse S05 archive and S04 serial campaign backend.

No additional runner, scientific validator or retry mechanism is created.
"""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys


class MenuAbort(Exception):
    pass


def load_s05():
    path = Path(__file__).absolute().parent.parent / "S05_academic" / "s05.py"
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("S05 module not present at the expected suite location")
    spec = importlib.util.spec_from_file_location("s05_original_module", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load S05 module")
    s05 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s05)
    return s05


def ask(prompt):
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise MenuAbort() from exc


def create_scenario(s05):
    print("\n=== Create S05 scenario ===")
    request = {}
    print("Press Enter for a default, or c to cancel.")
    for field in s05.PARAMETERS:
        answer = ask(f"{field} [{s05.DEFAULTS[field]}]: ")
        if answer.lower() == "c":
            print("CANCELLED: no scenario created")
            return
        request[field] = answer if answer else s05.DEFAULTS[field]
    params = s05.normalized_params(request)
    print("Parameters:", ", ".join(f"{field}={params[field]}" for field in s05.PARAMETERS))
    if ask("Create scenario? [y/N]: ").lower() != "y":
        print("CANCELLED: no scenario created")
        return
    s05.show_result(*s05.generate(params))


def select_scenario(s05):
    while True:
        print("\n=== S06 Core — Select scenario ===")
        available = s05.saved_scenarios()
        if not available:
            print("No archived scenarios. Create a scenario first.")
            return None
        for i, name in enumerate(available, 1):
            print(f"{i}) {name}")
        print("0) Back")
        raw = ask("Select scenario: ")
        if raw == "0":
            return None
        if not re.fullmatch(r"[0-9]+", raw) or int(raw) not in range(1, len(available)+1):
            print("Invalid scenario selection.")
            continue
        identifier = available[int(raw)-1]
        info = s05.verify(identifier)  # Read-only SHA and semantic checks.
        params = info["params"]
        print("\nScenario:", identifier)
        print("Parameters:", ", ".join(f"{key}={params[key]}" for key in s05.PARAMETERS))
        print("Archived profiles: MINIMAL, TEST, DIAGNOSTIC")
        if ask("Use this scenario? [y/N]: ").lower() == "y":
            return identifier, info
        print("Scenario not confirmed.")


def choose_mode():
    while True:
        print("\n=== S06 Core — Run mode ===")
        print("1) DEVELOPMENT — 3 runs")
        print("2) ACCEPTANCE — 10 runs")
        print("3) AD_HOC_TEST — Custom runs")
        print("4) Back")
        choice = ask("Selection: ")
        if choice == "4":
            return None
        if choice in ("1", "2"):
            return ("DEVELOPMENT", 3) if choice == "1" else ("ACCEPTANCE", 10)
        if choice == "3":
            raw = ask("Number of serial runs (positive integer, 0 to cancel): ")
            if raw == "0":
                continue
            if not re.fullmatch(r"[0-9]+", raw) or int(raw) < 1:
                print("Invalid number of runs.")
                continue
            return "AD_HOC_TEST", int(raw)
        print("Invalid run mode.")


def choose_profile():
    while True:
        print("\n=== S06 Core — Select profile ===")
        print("1) MINIMAL")
        print("2) TEST")
        print("3) DIAGNOSTIC")
        print("4) Back")
        choice = ask("Selection: ")
        if choice == "4":
            return None
        profile = {"1": "MINIMAL", "2": "TEST", "3": "DIAGNOSTIC"}.get(choice)
        if profile:
            return profile
        print("Invalid profile.")


def execute_campaign(scenario, profile, purpose, runs):
    """Delegate the serial campaign to the existing S04 orchestrator only."""
    path = Path(__file__).absolute().parent.parent / "S04_academic" / "orchestrate_s04.sh"
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("The S04 orchestrator is missing from the active suite")
    command = ["bash", str(path), "--scenario", scenario,
               "--purpose", purpose, "--profile", profile]
    if purpose == "AD_HOC_TEST":
        command += ["--runs", str(runs)]
    result = subprocess.run(command, stdin=subprocess.DEVNULL, check=False)
    print("S06_ORCHESTRATOR_RC=" + str(result.returncode))
    if result.returncode:
        print("S06: campaign could not be fully completed/verified; inspect retained evidence.")
    print("MEASUREMENT_ELIGIBILITY=NO")


def run_simulation(s05):
    selected = select_scenario(s05)
    if selected is None:
        return
    identifier, info = selected
    while True:
        mode = choose_mode()
        if mode is None:
            return
        purpose, runs = mode
        while True:
            profile = choose_profile()
            if profile is None:
                break  # Back to run mode, not to main menu.
            # Reverify immediately before the final request: never render or overwrite.
            fresh = s05.verify(identifier)
            if fresh["profiles"][profile] != info["profiles"][profile] or fresh["params"] != info["params"]:
                raise s05.ScenarioError("Archived scenario changed after selection")
            print("\n=== S06 Core — Confirm campaign ===")
            print("Scenario:", identifier)
            print("Purpose:", purpose)
            print("Profile:", profile)
            print("Runs:", runs)
            print("Duration per run:", info["params"]["DURATION"], "seconds")
            print("Archived configuration SHA-256:", info["profiles"][profile]["sha256"])
            print("No scenario regeneration; RT qualification: NOT_QUALIFIED")
            if ask("Start benchmark? [y/N]: ").lower() == "y":
                execute_campaign(identifier, profile, purpose, runs)
                return
            print("CANCELLED: no campaign started")
            return


def main():
    # S06-created S05 archives must meet the suite's private permissions contract.
    os.umask(0o077)
    try:
        s05 = load_s05()
    except (OSError, RuntimeError) as exc:
        print(f"S06_STARTUP_ERROR={exc}", file=sys.stderr)
        return 2
    while True:
        print("\n============================================================")
        print("MARTe2 Benchmark Suite — S06 Core")
        print("============================================================")
        print("1) Create scenario")
        print("2) Run simulation")
        print("3) Help")
        print("4) Exit")
        try:
            choice = ask("Selection: ")
            if choice == "4":
                return 0
            if choice == "1":
                create_scenario(s05)
            elif choice == "2":
                run_simulation(s05)
            elif choice == "3":
                print("S06 repeats an unchanged archived S05 scenario/profile.")
                print("Create uses the S05 generator; execution is serial (not parameter sweep).")
                print("DEVELOPMENT=3 runs, ACCEPTANCE=10 runs, AD_HOC_TEST=custom runs.")
                print("Each run uses the independent S05 scientific validator.")
                print("Campaigns require the suite-authorized S04 orchestrator and S05 runtime.")
            else:
                print("Invalid selection.")
        except MenuAbort:
            print("\nCANCELLED: no execution attempted")
            return 0
        except (s05.ScenarioError, OSError, UnicodeError, ValueError, RuntimeError) as exc:
            print(f"ERROR: {exc}")
            print("LAUNCHER_EXECUTED=NO")


if __name__ == "__main__":
    sys.exit(main())
