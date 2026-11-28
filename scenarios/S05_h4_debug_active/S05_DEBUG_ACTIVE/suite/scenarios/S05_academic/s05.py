#!/usr/bin/env python3
"""S05 Academic Standalone: scenario generator, H3 runner and student menu."""

import argparse
import hashlib
import os
import json
from pathlib import Path
import random
import re
import sys
import subprocess
from datetime import datetime

ALGORITHM_ID = "S05-POOL-PYRANDOM-ALLSIGNALS-PROFILES-2"
PARAMETERS = ("N", "M", "P", "SEED", "FREQ", "DURATION", "CONST_VALUE")
DEFAULTS = dict(N=2, M=1, P=2, SEED=12345, FREQ=10, DURATION=3, CONST_VALUE=1000)
ARCHIVE_FILES = ("scenario.marte", "scenario_TEST.marte", "scenario_DIAGNOSTIC.marte",
                 "scenario.json", "wiring.txt", "SHA256SUMS.txt")
PROFILE_FILES = dict(MINIMAL="scenario.marte", TEST="scenario_TEST.marte",
                     DIAGNOSTIC="scenario_DIAGNOSTIC.marte")
MAX_FLOAT_EXACT_INT = 2**53
RUN_PLACEHOLDER = "__MARTE_RUN_DIR__"
SCENARIOS = Path(__file__).absolute().parent / "scenarios"


LEGACY_SCENARIO = re.compile(r"S05_[0-9a-f]{12}", re.ASCII)
# Student-readable names include every S05 input and creation local DDMMYYYYHHMM.
NAMED_SCENARIO = re.compile(
    r"S05_DEBUG_ACTIVE_N(?P<N>[0-9]+)_M(?P<M>[0-9]+)_P(?P<P>[0-9]+)"
    r"_SEED(?P<SEED>[0-9]+)_C(?P<CONST_VALUE>-?[0-9]+)"
    r"_F(?P<FREQ>[0-9]+)_D(?P<DURATION>[0-9]+)"
    r"_(?P<stamp>[0-9]{12})(?:_(?P<suffix>0[1-9]|[1-9][0-9]{1,3}))?",
    re.ASCII,
)


def valid_scenario_name(name):
    return isinstance(name, str) and (LEGACY_SCENARIO.fullmatch(name) is not None or
                                      NAMED_SCENARIO.fullmatch(name) is not None)


def new_scenario_name(params, stamp):
    return (f"S05_DEBUG_ACTIVE_N{params['N']}_M{params['M']}_P{params['P']}"
            f"_SEED{params['SEED']}_C{params['CONST_VALUE']}"
            f"_F{params['FREQ']}_D{params['DURATION']}_{stamp}")


class ScenarioError(ValueError):
    """A readable user-facing problem with a scenario."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()

def sha256_file(path):
    """Hash a run output in bounded memory (a stress test may be large)."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized_params(values):
    params = {}
    for name in PARAMETERS:
        value = values[name]
        if isinstance(value, bool):
            raise ScenarioError(f"{name} must be an integer")
        if isinstance(value, int):
            params[name] = value
        elif isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]+", value.strip()):
            params[name] = int(value.strip())
        else:
            raise ScenarioError(f"{name} must be an integer")
    n, m, p = params["N"], params["M"], params["P"]
    for field, minimum in (("N", 2), ("M", 1), ("P", 2), ("SEED", 0), ("FREQ", 1), ("DURATION", 1)):
        if params[field] < minimum:
            raise ScenarioError(f"{field} must be at least {minimum}")
    if m * p < n - 1:
        raise ScenarioError("N is too large for M*P: each downstream DDB needs an output")
    if params["FREQ"] > 1_000_000:
        raise ScenarioError("FREQ gives a nominal timer period of zero microseconds")
    # Only the root values (not the base itself) must be exact, nonzero float64 integers.
    base = params["CONST_VALUE"]
    for j in range(1, p + 1):
        value = base + j
        if not value or abs(value) > MAX_FLOAT_EXACT_INT:
            raise ScenarioError(f"CONST_VALUE + {j} must be nonzero and within +/-2^53")
    if len(f"R_{p}") > 31 or len(f"S_{m*p}") > 31:
        raise ScenarioError("Signal names must fit the FileWriter 31-character limit")
    return params


def canonical_request(params):
    return json.dumps({**params, "algorithm_id": ALGORITHM_ID},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def scenario_id(params):
    return sha256(canonical_request(params))[:12]


def make_model(params):
    """One Random instance, exactly one sample per copy IOGAM; no extra RNG draws."""
    rng = random.Random(params["SEED"])
    pool = []
    roots = []
    for j in range(1, params["P"] + 1):
        root = dict(name=f"R_{j}", source="DDB_0", value=params["CONST_VALUE"] + j,
                    value_class=j, producer="ConstantGAM")
        roots.append(root)
        pool.append(root)
    copies, outputs = [], []
    for i in range(1, params["M"] + 1):
        selection = rng.sample(pool, params["P"])
        selection.sort(key=lambda signal: pool.index(signal))
        ins, outs = [], []
        for source in selection:
            ins.append(dict(name=source["name"], source=source["source"],
                            value=source["value"], value_class=source["value_class"]))
        for k, source in enumerate(selection):
            g = (i - 1) * params["P"] + k
            output = dict(name=f"S_{g+1}", source=f"DDB_{1 + g % (params['N']-1)}",
                          value=source["value"], value_class=source["value_class"],
                          producer=f"G_{i}", from_signal=source["name"])
            outs.append(output)
            outputs.append(output)
        copies.append(dict(gam=f"G_{i}", inputs=ins, outputs=outs))
        pool.extend(outs)
    used_by_copies = {signal["name"] for copy in copies for signal in copy["inputs"]}
    unread_outputs = [signal["name"] for signal in outputs if signal["name"] not in used_by_copies]
    writer = [dict(name=name, source="DDB_0" if name != "State1_Thread1_CycleTime" else "Timings",
                   type="uint32") for name in ("Counter", "Time", "State1_Thread1_CycleTime")]
    writer += [dict(name=s["name"], source=s["source"], type="float64", value=s["value"])
               for s in roots + outputs]
    return dict(roots=roots, copies=copies, outputs=outputs,
                unread_outputs=unread_outputs, writer_signals=writer)


def file_size_estimate(params):
    total_float = (params["M"] + 1) * params["P"]
    total_signals = total_float + 3
    return (4 + 38 * total_signals) + params["FREQ"] * params["DURATION"] * (12 + 8 * total_float)


def render_config(params, model, profile="MINIMAL"):
    if profile not in PROFILE_FILES:
        raise ScenarioError("Unknown execution profile")
    lines = []
    def put(level, content):
        lines.append("    " * level + content)
    def signal(level, name, source, type_, extra=None):
        put(level, f"{name} = {{")
        put(level+1, f"DataSource = {source}")
        put(level+1, f"Type = {type_}")
        if extra:
            for item in extra:
                put(level+1, item)
        put(level, "}")

    put(0, "$HelloWorldApp = {")
    put(1, "Class = RealTimeApplication")
    put(1, "+Functions = {")
    put(2, "Class = ReferenceContainer")
    put(2, "+GAMTimer = {")
    put(3, "Class = IOGAM")
    put(3, "InputSignals = {")
    signal(4, "Counter", "Timer", "uint32")
    signal(4, "Time", "Timer", "uint32", [f"Frequency = {params['FREQ']}"])
    put(3, "}")
    put(3, "OutputSignals = {")
    for name in ("Counter", "Time"):
        signal(4, name, "DDB_0", "uint32")
    put(3, "}")
    put(2, "}")

    put(2, "+ConstantGAM = {")
    put(3, "Class = ConstantGAM")
    put(3, "OutputSignals = {")
    for root in model["roots"]:
        signal(4, root["name"], "DDB_0", "float64",
               ["NumberOfElements = 1", f"Default = {root['value']}"])
    put(3, "}")
    put(2, "}")

    for copy in model["copies"]:
        put(2, f"+{copy['gam']} = {{")
        put(3, "Class = IOGAM")
        put(3, "InputSignals = {")
        for source in copy["inputs"]:
            signal(4, source["name"], source["source"], "float64", ["NumberOfElements = 1"])
        put(3, "}")
        put(3, "OutputSignals = {")
        for dest in copy["outputs"]:
            signal(4, dest["name"], dest["source"], "float64", ["NumberOfElements = 1"])
        put(3, "}")
        put(2, "}")

    # S03-H3 profile contract: TEST and DIAGNOSTIC add a real IOGAM.
    # The same produced signals are observed, without changing the copy workload.
    if profile != "MINIMAL":
        put(2, "+GAMDisplay = {")
        put(3, "Class = IOGAM")
        put(3, "InputSignals = {")
        for item in model["writer_signals"]:
            extra = (["Alias = State1.Thread1_CycleTime"]
                     if item["name"] == "State1_Thread1_CycleTime" else [])
            if item["type"] == "float64":
                extra.append("NumberOfElements = 1")
            signal(4, item["name"], item["source"], item["type"], extra)
        put(3, "}")
        put(3, "OutputSignals = {")
        for item in model["writer_signals"]:
            signal(4, item["name"], "Display", item["type"],
                   ["NumberOfElements = 1"] if item["type"] == "float64" else None)
        put(3, "}")
        put(2, "}")

    put(2, "+IOGAM_Writer = {")
    put(3, "Class = IOGAM")
    put(3, "InputSignals = {")
    for item in model["writer_signals"]:
        extra = (["Alias = State1.Thread1_CycleTime"] if item["name"] == "State1_Thread1_CycleTime" else [])
        if item["type"] == "float64":
            extra.append("NumberOfElements = 1")
        signal(4, item["name"], item["source"], item["type"], extra)
    put(3, "}")
    put(3, "OutputSignals = {")
    for item in model["writer_signals"]:
        signal(4, item["name"], "FileWriter", item["type"],
               ["NumberOfElements = 1"] if item["type"] == "float64" else None)
    put(3, "}")
    put(2, "}")
    put(1, "}")

    put(1, "+Data = {")
    put(2, "Class = ReferenceContainer")
    put(2, "DefaultDataSource = DDB_0")
    for n in range(params["N"]):
        put(2, f"+DDB_{n} = {{")
        put(3, "Class = GAMDataSource")
        put(2, "}")
    if profile != "MINIMAL":
        put(2, "+Display = {")
        put(3, "Class = " + ("GAMDataSource" if profile == "TEST" else "LoggerDataSource"))
        put(2, "}")
    put(2, "+Timings = {")
    put(3, "Class = TimingDataSource")
    put(2, "}")
    put(2, "+Timer = {")
    put(3, "Class = LinuxTimer")
    put(3, 'SleepNature = "Default"')
    put(3, "Signals = {")
    for name in ("Counter", "Time"):
        put(4, f"{name} = {{")
        put(5, "Type = uint32")
        put(4, "}")
    put(3, "}")
    put(2, "}")
    put(2, "+FileWriter = {")
    put(3, "Class = FileDataSource::FileWriter")
    put(3, "NumberOfBuffers = 100")
    put(3, "CPUMask = 0x1")
    put(3, "StackSize = 10000000")
    put(3, f'Filename = "{RUN_PLACEHOLDER}/s05_output.bin"')
    put(3, 'Overwrite = "yes"')
    put(3, 'FileFormat = "binary"')
    put(3, "StoreOnTrigger = 0")
    put(3, "RefreshContent = 0")
    put(3, "Signals = {")
    for item in model["writer_signals"]:
        put(4, f"{item['name']} = {{")
        put(5, f"Type = {item['type']}")
        if item["type"] == "float64":
            put(5, "NumberOfElements = 1")
        put(4, "}")
    put(3, "}")
    put(2, "}")
    put(1, "}")

    put(1, "+States = {")
    put(2, "Class = ReferenceContainer")
    put(2, "+State1 = {")
    put(3, "Class = RealTimeState")
    put(3, "+Threads = {")
    put(4, "Class = ReferenceContainer")
    put(4, "+Thread1 = {")
    put(5, "Class = RealTimeThread")
    put(5, "CPUs = 0x1")
    names = (["GAMTimer", "ConstantGAM"]
             + [copy["gam"] for copy in model["copies"]]
             + (["GAMDisplay"] if profile != "MINIMAL" else [])
             + ["IOGAM_Writer"])
    put(5, "Functions = {" + " ".join(names) + "}")
    put(4, "}")
    put(3, "}")
    put(2, "}")
    put(1, "}")
    put(1, "+Scheduler = {")
    put(2, "Class = GAMScheduler")
    put(2, "TimingDataSource = Timings")
    put(1, "}")
    put(0, "}")
    return ("\n".join(lines) + "\n").encode("ascii")


def render_wiring(params, model):
    rows = [f"S05 wiring: N={params['N']} M={params['M']} P={params['P']}",
            "Roots (produced by ConstantGAM in DDB_0):"]
    for root in model["roots"]:
        rows.append(f"  {root['name']} -> DDB_0; class={root['value_class']}; value={root['value']}")
    for copy in model["copies"]:
        rows.append(f"{copy['gam']}:")
        for source, dest in zip(copy["inputs"], copy["outputs"]):
            rows.append(f"  {source['source']}/{source['name']} -> {copy['gam']} -> "
                        f"{dest['source']}/{dest['name']}; class={dest['value_class']}; value={dest['value']}")
    rows.append("Copy outputs without a later copy-IOGAM consumer (still captured by FileWriter):")
    rows.extend(f"  {name}" for name in model["unread_outputs"])
    rows.append("FileWriter order: " + ", ".join(item["name"] for item in model["writer_signals"]))
    return ("\n".join(rows) + "\n").encode("ascii")


def output_files(params):
    model = make_model(params)
    assert len(model["writer_signals"]) == 3 + (params["M"] + 1) * params["P"]
    assert len(set(signal["name"] for signal in model["writer_signals"])) == len(model["writer_signals"])
    for i, copy in enumerate(model["copies"], 1):
        assert len({signal["name"] for signal in copy["inputs"]}) == params["P"]
        assert all(signal["value"] == dest["value"] for signal, dest in zip(copy["inputs"], copy["outputs"]))
        assert all(dest["producer"] == f"G_{i}" for dest in copy["outputs"])
    configs = {filename: render_config(params, model, profile)
               for profile, filename in PROFILE_FILES.items()}
    wiring = render_wiring(params, model)
    for marte in configs.values():
        assert marte.count(RUN_PLACEHOLDER.encode("ascii")) == 1
        assert b"DURATION" not in marte
    info = dict(schema="S05-PROFILES-B-POC-1", algorithm_id=ALGORITHM_ID, params=params,
                scenario_id=scenario_id(params), nominal_period_us=1_000_000 // params["FREQ"],
                estimated_binary_bytes=file_size_estimate(params),
                python_version=sys.version.split()[0],
                config_sha256=sha256(configs["scenario.marte"]),
                profiles={profile: {"filename": filename, "sha256": sha256(configs[filename])}
                          for profile, filename in PROFILE_FILES.items()},
                roots=model["roots"], copies=model["copies"],
                unread_outputs=model["unread_outputs"], writer_signals=model["writer_signals"])
    metadata = (json.dumps(info, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    return {**configs, "scenario.json": metadata, "wiring.txt": wiring}


def scenario_folder(identifier):
    if not valid_scenario_name(identifier):
        raise ScenarioError("Invalid S05 archive name (legacy hash or S05_DEBUG_ACTIVE parameter/date format expected)")
    return SCENARIOS / identifier


def check_root():
    if SCENARIOS.is_symlink():
        raise ScenarioError("INVALID: scenarios/ must not be a symbolic link")
    if SCENARIOS.exists() and not SCENARIOS.is_dir():
        raise ScenarioError("INVALID: scenarios/ is not a directory")


def verify(identifier):
    """Read saved files only; never resample, rerender or rewrite a scenario."""
    check_root()
    folder = scenario_folder(identifier)
    if folder.is_symlink():
        raise ScenarioError("INVALID: scenario directory must not be a symbolic link")
    if not folder.is_dir():
        raise ScenarioError("INVALID: scenario directory does not exist")
    for filename in ARCHIVE_FILES:
        entry = folder / filename
        if entry.is_symlink():
            raise ScenarioError("INVALID: scenario files must not be symbolic links")
    if not (folder / "SHA256SUMS.txt").is_file():
        raise ScenarioError("INCOMPLETE: SHA256SUMS.txt is missing; folder preserved")
    if {item.name for item in folder.iterdir()} != set(ARCHIVE_FILES):
        raise ScenarioError("INVALID: scenario must contain exactly six source files")
    content = {}
    for filename in ARCHIVE_FILES:
        entry = folder / filename
        if not entry.is_file():
            raise ScenarioError(f"INVALID: {filename} is missing or not a regular file")
        content[filename] = entry.read_bytes()
    try:
        manifest_text = content["SHA256SUMS.txt"].decode("ascii")
        entries = manifest_text.splitlines()
        expected = {}
        for row in entries:
            match = re.fullmatch(r"([0-9a-f]{64})  (scenario\.marte|scenario_TEST\.marte|scenario_DIAGNOSTIC\.marte|scenario\.json|wiring\.txt)", row)
            if match is None or match.group(2) in expected:
                raise ValueError("malformed manifest")
            expected[match.group(2)] = match.group(1)
        if set(expected) != set(ARCHIVE_FILES[:-1]):
            raise ValueError("wrong manifest file list")
    except (UnicodeError, ValueError) as exc:
        raise ScenarioError("INVALID: malformed SHA256SUMS.txt") from exc
    for name, checksum in expected.items():
        if sha256(content[name]) != checksum:
            raise ScenarioError(f"INVALID: SHA-256 mismatch for {name}")
    try:
        info = json.loads(content["scenario.json"])
        params = normalized_params(info["params"])
        if set(info["params"]) != set(PARAMETERS):
            raise ValueError("request fields mismatch")
        if any(type(info["params"][name]) is not int for name in PARAMETERS):
            raise ValueError("non-integer request value")
        if info["algorithm_id"] != ALGORITHM_ID:
            raise ValueError("algorithm mismatch")
        if info["scenario_id"] != scenario_id(params):
            raise ValueError("internal scenario digest differs from requested parameters")
        if LEGACY_SCENARIO.fullmatch(identifier):
            if identifier != f"S05_{scenario_id(params)}" or "archive_name" in info:
                raise ValueError("legacy scenario ID differs from request or folder")
        else:
            match = NAMED_SCENARIO.fullmatch(identifier)
            if match is None or info.get("archive_name") != identifier:
                raise ValueError("named scenario archive differs from stored identity")
            stamp = match.group("stamp")
            if datetime.strptime(stamp, "%d%m%Y%H%M").strftime("%d%m%Y%H%M") != stamp:
                raise ValueError("invalid scenario creation date")
            if not identifier.startswith(new_scenario_name(params, stamp)) or (
                    identifier != new_scenario_name(params, stamp) +
                    ("_" + match.group("suffix") if match.group("suffix") else "")):
                raise ValueError("archive name does not match all seven stored parameters")
        if info["config_sha256"] != sha256(content["scenario.marte"]):
            raise ValueError("config SHA-256 mismatch")
        if set(info["profiles"]) != set(PROFILE_FILES):
            raise ValueError("profile list mismatch")
        for profile, filename in PROFILE_FILES.items():
            variant = info["profiles"][profile]
            config = content[filename]
            if variant != {"filename": filename, "sha256": sha256(config)}:
                raise ValueError("profile SHA-256 mismatch")
            if config.count(RUN_PLACEHOLDER.encode("ascii")) != 1 or b"DURATION" in config:
                raise ValueError("profile config placeholder/duration mismatch")
            has_display = b"+GAMDisplay = {" in config
            if has_display != (profile != "MINIMAL"):
                raise ValueError("profile GAMDisplay structure mismatch")
            if profile == "TEST" and b"Class = LoggerDataSource" in config:
                raise ValueError("TEST must not log diagnostic signals")
            if profile == "DIAGNOSTIC" and b"Class = LoggerDataSource" not in config:
                raise ValueError("DIAGNOSTIC needs LoggerDataSource")
        if info["nominal_period_us"] != 1_000_000 // params["FREQ"]:
            raise ValueError("timer period mismatch")
        if info["estimated_binary_bytes"] != file_size_estimate(params):
            raise ValueError("binary estimate mismatch")
        writer = info["writer_signals"]
        names = [record["name"] for record in writer]
        if len(writer) != 3 + (params["M"]+1)*params["P"] or len(set(names)) != len(names):
            raise ValueError("incomplete or duplicate writer schema")
        if names[:3] != ["Counter", "Time", "State1_Thread1_CycleTime"]:
            raise ValueError("timer writer schema mismatch")
        if [entry["type"] for entry in writer] != ["uint32"]*3 + ["float64"] * ((params["M"]+1)*params["P"]):
            raise ValueError("writer signal type mismatch")
        if len(info["roots"]) != params["P"] or len(info["copies"]) != params["M"]:
            raise ValueError("model size mismatch")
        roots = info["roots"]
        for j, root in enumerate(roots, 1):
            if root["name"] != f"R_{j}" or root["value"] != params["CONST_VALUE"] + j or root["source"] != "DDB_0":
                raise ValueError("root schema mismatch")
        earlier = {root["name"]: root for root in roots}
        outputs = []
        for i, copy in enumerate(info["copies"], 1):
            if copy["gam"] != f"G_{i}" or len(copy["inputs"]) != params["P"] or len(copy["outputs"]) != params["P"]:
                raise ValueError("copy GAM schema mismatch")
            seen = set()
            for k, (source, dest) in enumerate(zip(copy["inputs"], copy["outputs"])):
                name = source["name"]
                if name in seen or name not in earlier:
                    raise ValueError("duplicate or unknown input signal")
                seen.add(name)
                previous = earlier[name]
                if (source["source"], source["value"], source["value_class"]) != (previous["source"], previous["value"], previous["value_class"]):
                    raise ValueError("wrong producer or input expected value")
                g = (i-1)*params["P"] + k
                if (dest["name"] != f"S_{g+1}" or dest["source"] != f"DDB_{1+g%(params['N']-1)}"
                    or dest["value"] != previous["value"] or dest["value_class"] != previous["value_class"]
                    or dest["from_signal"] != name or dest["producer"] != f"G_{i}"):
                    raise ValueError("wrong copy output")
                outputs.append(dest)
            for dest in copy["outputs"]:
                earlier[dest["name"]] = dest
        if names[3:] != [entry["name"] for entry in roots + outputs]:
            raise ValueError("writer order mismatch")
        if [entry["source"] for entry in writer[3:]] != [entry["source"] for entry in roots + outputs]:
            raise ValueError("writer data source mismatch")
        if [entry["value"] for entry in writer[3:]] != [entry["value"] for entry in roots + outputs]:
            raise ValueError("writer expected value mismatch")
        consumed = {item["name"] for copy in info["copies"] for item in copy["inputs"]}
        if info["unread_outputs"] != [item["name"] for item in outputs if item["name"] not in consumed]:
            raise ValueError("unread signal list mismatch")
        if RUN_PLACEHOLDER.encode("ascii") not in content["scenario.marte"]:
            raise ValueError("run placeholder missing")
    except (ValueError, KeyError, TypeError, UnicodeError, IndexError, AttributeError) as exc:
        raise ScenarioError(f"INVALID: inconsistent scenario metadata ({exc})") from exc
    return info


def generate(values):
    params = normalized_params(values)
    check_root()
    identifier = f"S05_{scenario_id(params)}"
    folder = scenario_folder(identifier)
    if folder.is_symlink():
        raise ScenarioError("INVALID: scenario directory must not be a symbolic link")
    if folder.exists():
        info = verify(identifier)
        if info["params"] == params:
            return "ALREADY EXISTS", folder, info
        raise ScenarioError("INVALID: scenario ID collision with a different request")
    # Render and validate before writing to avoid a partial folder for predictable errors.
    files = output_files(params)
    SCENARIOS.mkdir(exist_ok=True)
    check_root()
    try:
        folder.mkdir()  # Exclusive: existing folder cannot be overwritten.
    except FileExistsError as exc:
        raise ScenarioError("INVALID: scenario directory appeared during creation") from exc
    # No cleanup on errors: INCOMPLETE is intentionally preserved.
    for name in ARCHIVE_FILES[:-1]:
        with (folder / name).open("xb") as stream:
            stream.write(files[name])
    manifest = "".join(f"{sha256(files[name])}  {name}\n" for name in ARCHIVE_FILES[:-1]).encode("ascii")
    with (folder / "SHA256SUMS.txt").open("xb") as stream:
        stream.write(manifest)  # Completion marker, always last.
    info = verify(identifier)
    return "CREATED", folder, info


def generate_named(values):
    """ACTIVE archive naming; preserve the original S05 generate() route."""
    params = normalized_params(values)
    check_root()
    stamp = datetime.now().strftime("%d%m%Y%H%M")  # Local creation time, not run time.
    base_name = new_scenario_name(params, stamp)
    # The name also becomes a run directory component; fail rather than truncate inputs.
    if len(base_name.encode("ascii")) > 180:
        raise ScenarioError("S05 parameter values produce an excessively long scenario name")
    # Render before creating any archive so predictable model failures write nothing.
    rendered = output_files(params)
    # Reserve the first free suffix for scenarios created in the same minute.
    SCENARIOS.mkdir(mode=0o700, exist_ok=True)
    check_root()
    for attempt in range(1000):
        identifier = base_name if attempt == 0 else f"{base_name}_{attempt:02d}"
        folder = scenario_folder(identifier)
        if folder.is_symlink():
            raise ScenarioError("INVALID: scenario directory must not be a symbolic link")
        try:
            folder.mkdir(mode=0o700)  # Exclusive private folder, also under umask 002.
            break
        except FileExistsError:
            if not folder.is_dir():
                raise ScenarioError("INVALID: scenario path already exists but is not a directory")
    else:
        raise ScenarioError("Too many same-minute scenario names; no archive was overwritten")
    # Reuse already rendered files; update metadata only with the chosen folder name.
    info = json.loads(rendered["scenario.json"])
    info["archive_name"] = identifier
    rendered["scenario.json"] = (json.dumps(info, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    files = rendered
    # No cleanup on errors: INCOMPLETE is intentionally preserved.
    for name in ARCHIVE_FILES[:-1]:
        fd = os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(files[name])
    manifest = "".join(f"{sha256(files[name])}  {name}\n" for name in ARCHIVE_FILES[:-1]).encode("ascii")
    fd = os.open(folder / "SHA256SUMS.txt",
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(manifest)  # Completion marker, always last.
    info = verify(identifier)
    return "CREATED", folder, info


def show_result(status, folder, info):
    print(f"{status}: {info['scenario_id']}")
    print(f"Path: {folder}")
    print(f"Requested frequency: {info['params']['FREQ']} Hz")
    print(f"Nominal timer period: {info['nominal_period_us']} us")
    print(f"Expected binary size (estimate): {info['estimated_binary_bytes']} bytes")
    print("Profiles: MINIMAL, TEST, DIAGNOSTIC (three immutable .marte files)")
    print("NOT RUN IN MARTe2")
    if info["params"]["DURATION"] > 4294:
        print("Warning: Time uint32 may wrap after about 4294 seconds")


# Same F02 lexical rules as the shared H3 paths.sh; no changes to that library.
def f02_absolute(path_text):
    if not path_text.startswith("/") or path_text == "/":
        return False
    return all(piece not in ("", ".", "..") and
               re.fullmatch(r"[A-Za-z0-9._ -]+", piece, re.ASCII)
               for piece in path_text[1:].split("/"))


def suite_root():
    """Identify the installed Benchmark+ suite, never a developer home path."""
    source = Path(os.path.abspath(__file__))
    try:
        physical = source.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ScenarioError(f"S05 source unavailable: {exc}") from exc
    if (source.is_symlink() or str(physical) != str(source) or
        source.name != "s05.py" or source.parent.name != "S05_academic" or
        source.parent.parent.name != "scenarios"):
        raise ScenarioError("S05 must be installed in the suite's scenarios/S05_academic directory")
    root = source.parents[2]
    if not f02_absolute(str(root)):
        raise ScenarioError("The installed suite path does not satisfy the H3 F02 ASCII path policy")
    return root


def saved_scenarios():
    """List folder identifiers only. Verify selected scenario before any preview."""
    check_root()
    if not SCENARIOS.exists():
        return []
    return sorted(p.name for p in SCENARIOS.iterdir()
                  if valid_scenario_name(p.name))


# This SHA belongs to the separately installed V0.5D S05 intake. H3 Core files
# remain byte-identical to the already verified S03-H3 references.
V05D_INTAKE_SHA256 = "16e0bc4a236abe4619bcde170ef66287a5418fdc034699bc4f61b139e4486cb9"


def menu_intake_path():
    """Use only the V0.5D S05 entry bundled beside the existing H3 runner."""
    path = suite_root() / "launcher" / "s05_h3_core_entry.sh"
    try:
        physical = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ScenarioError(f"S05 launcher missing from the installed suite: {exc}") from exc
    if (str(physical) != str(path) or not f02_absolute(str(physical)) or
        physical.is_symlink() or not physical.is_file() or
        not os.access(physical, os.X_OK) or sha256_file(physical) != V05D_INTAKE_SHA256):
        raise ScenarioError("Installed S05 launcher differs from the tested V0.5D entry")
    return str(physical)


def menu_runtime_environment():
    """Reuse the suite-bundled MARTe2 v1.10.4 runtime, as Benchmark+ does."""
    root = suite_root()
    target = "x86-linux"
    core = root / "runtime" / "MARTe2"
    components = root / "runtime" / "MARTe2-components"
    app = core / "Build" / target / "App" / "MARTeApp.ex"
    required = (
        app,
        core / "Build" / target / "Core" / "MARTe2.so",
        components / "Build" / target / "Components/GAMs/ConstantGAM/ConstantGAM.so",
        components / "Build" / target / "Components/GAMs/IOGAM/IOGAM.so",
        components / "Build" / target / "Components/DataSources/LinuxTimer/LinuxTimer.so",
        components / "Build" / target / "Components/DataSources/FileDataSource/FileDataSource.so",
        components / "Build" / target / "Components/DataSources/LoggerDataSource/LoggerDataSource.so",
    )
    for field, installed in (("MARTE2_ROOT", core), ("MARTE2_COMPONENTS_ROOT", components),
                              ("MARTE_APP", app)):
        inherited = os.environ.get(field)
        if inherited and inherited != str(installed):
            raise ScenarioError(f"{field} conflicts with the installed Benchmark+ runtime")
    if os.environ.get("MARTE_TARGET", target) != target:
        raise ScenarioError("MARTE_TARGET conflicts with the installed x86-linux runtime")
    for file in required:
        if (not f02_absolute(str(file)) or file.is_symlink() or not file.is_file() or
            str(file.resolve(strict=True)) != str(file)):
            raise ScenarioError(f"Required installed MARTe2 runtime file is missing or unsafe: {file}")
    if not os.access(app, os.X_OK):
        raise ScenarioError("Installed MARTe2 application is not executable")
    os.environ.update(MARTE2_ROOT=str(core), MARTE2_COMPONENTS_ROOT=str(components),
                      MARTE_TARGET=target, MARTE_APP=str(app))
    return str(app)


def menu_results_root(intake):
    """Use the installer-owned H3 results registration; never choose or write it."""
    root = suite_root()
    if Path(intake).parent.parent != root:
        raise ScenarioError("S05 launcher is not inside the installed Benchmark+ suite")
    record = root / "common" / "runs_root.path"
    if record.is_symlink() or not record.is_file():
        raise ScenarioError("Installer results registration missing or invalid; use Cleanup V2 installer")
    try:
        data = record.read_bytes()
        if data.count(b"\n") != 1 or not data.endswith(b"\n") or b"\0" in data:
            raise ValueError("malformed installer registration")
        registered = data[:-1].decode("ascii")
        if not f02_absolute(registered):
            raise ValueError("results path violates H3 F02 path policy")
        physical = Path(registered).resolve(strict=True)
    except (OSError, RuntimeError, UnicodeError, ValueError) as exc:
        raise ScenarioError(f"Invalid installer results registration: {exc}") from exc
    if str(physical) != registered or not physical.is_dir() or not os.access(physical, os.R_OK | os.W_OK | os.X_OK):
        raise ScenarioError("Installer results directory must be physical, existing, and usable")
    if root == physical or root in physical.parents or physical in root.parents:
        raise ScenarioError("Results directory must be separate from the installed suite")
    inherited = os.environ.get("MARTE_ACADEMIC_RUNS_ROOT", "")
    if inherited and inherited != registered:
        raise ScenarioError("MARTE_ACADEMIC_RUNS_ROOT conflicts with installer results registration")
    os.environ["MARTE_ACADEMIC_RUNS_ROOT"] = registered
    return registered


def print_menu_summary(return_code, result):
    """Use already hash-checked run evidence; never reinterpret timing as RT PASS."""
    print("\n=== S05 execution result ===")
    if result:
        fields = result["fields"]
        validation = result["validation"]
        for key in ("SCENARIO_ID", "PROFILE", "FUNCTIONAL_STATUS", "SEMANTIC_STATUS",
                    "SHUTDOWN_STATUS", "FINAL_RESULT", "TIMING_STATUS", "MEASUREMENT_ELIGIBILITY"):
            if key in fields:
                print(f"{key}={fields[key]}")
        for key in ("EXPECTED_SIGNAL_COUNT", "COMPLETE_SAMPLE_COUNT", "FILE_SIZE_BYTES"):
            if key in validation:
                print(f"{key}={validation[key]}")
        print(f"RESULTS_DIRECTORY={result['run_dir']}")
    else:
        print("No fully verified run summary available. Inspect the launcher output.")
    print(f"S05_EXIT_CODE={return_code}")
    if return_code == 10:
        print("Data PASS, KNOWN shutdown anomaly. This is NOT a clean shutdown or RT qualification.")
    elif return_code == 0:
        print("PASS: check the shutdown evidence; real-time performance remains NOT QUALIFIED.")
    else:
        print("Run not accepted: check the error and preserved evidence; do not auto-retry.")


def menu_run():
    """Exactly one confirmed H3 run; all scientific work uses existing run_once."""
    print("\n=== Run S05 Scenario ===")
    identifiers = saved_scenarios()
    if not identifiers:
        print("No archived scenarios. Choose Create S05 Scenario first.")
        return
    for number, identifier in enumerate(identifiers, 1):
        print(f"{number}) {identifier}")
    raw = input("Scenario number (0 to cancel): ").strip()
    if raw == "0":
        print("CANCELLED: no execution attempted")
        return
    if not re.fullmatch(r"[0-9]+", raw) or int(raw) not in range(1, len(identifiers) + 1):
        print("Invalid scenario selection. No execution attempted.")
        return
    identifier = identifiers[int(raw) - 1]
    info = verify(identifier)
    print("1) MINIMAL\n2) TEST\n3) DIAGNOSTIC")
    raw = input("Profile (0 to cancel): ").strip()
    if raw == "0":
        print("CANCELLED: no execution attempted")
        return
    profile = {"1": "MINIMAL", "2": "TEST", "3": "DIAGNOSTIC"}.get(raw)
    if profile is None:
        print("Invalid profile. No execution attempted.")
        return
    intake = menu_intake_path()
    app = menu_runtime_environment()
    results = menu_results_root(intake)
    p = info["params"]
    print(f"Scenario: {identifier}")
    print(f"Profile: {profile} ({info['profiles'][profile]['filename']})")
    print(f"N={p['N']} M={p['M']} P={p['P']}, FREQ={p['FREQ']} Hz, DURATION={p['DURATION']} s")
    print(f"MARTe2: {app}")
    print(f"Results directory: {results}")
    print("Run once; RT measurement is not qualified. Known shutdown errors remain visible.")
    if input("Start MARTe2 execution? [y/N]: ").strip().lower() != "y":
        print("CANCELLED: no execution attempted")
        return
    print("\n=== Live MARTe2 execution output (also saved in run.log) ===", flush=True)
    result = {}
    try:
        code = run_once(identifier, profile, intake, display_output=True, result_sink=result)
    except OSError as exc:
        raise ScenarioError(f"S05 launch unavailable: {exc}") from exc
    print_menu_summary(code, result)


def run_once(identifier, profile, intake_path, *, display_output=True, result_sink=None):
    """One non-interactive run via the installed S05/H3 Core launcher.

    Runs exactly once; never renders/writes the archived scenario. The intake,
    not S05, owns H3 runner allocation, output hashes and result finalization.
    """
    if profile not in PROFILE_FILES:
        raise ScenarioError("Unknown execution profile")
    menu_runtime_environment()
    installed_intake = menu_intake_path()
    if str(intake_path) != installed_intake:
        raise ScenarioError("S05 intake differs from the installed suite launcher")
    menu_results_root(installed_intake)
    info = verify(identifier)
    config = scenario_folder(identifier) / PROFILE_FILES[profile]
    intake = Path(intake_path)
    try:
        physical = intake.resolve(strict=True)
        source_physical = config.resolve(strict=True)
        validator = (Path(__file__).absolute().parent / "validate_s05_binary.py").resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ScenarioError(f"Isolated intake / validator unavailable: {exc}") from exc
    for original, resolved in ((intake, physical), (config, source_physical),
                               (Path(__file__).absolute().parent / "validate_s05_binary.py", validator)):
        if str(original) != str(resolved) or not f02_absolute(str(resolved)):
            raise ScenarioError("Source, validator and intake must use absolute physical F02-safe paths")
    if physical.name != "s05_h3_core_entry.sh" or physical.parent.name != "launcher":
        raise ScenarioError("Intake must be the S05 entry in an isolated H3 launcher directory")
    if not physical.is_file() or not validator.is_file():
        raise ScenarioError("S05 intake / validator must be regular files")
    runner = physical.parent.parent / "common" / "marte_runner.sh"
    paths = physical.parent.parent / "common" / "paths.sh"
    expected = {"marte_runner.sh": "e8abcfbc64520721151c656d3fcb88109e913c3361ec1299fb6962445ca47bd1",
                "paths.sh": "1049079ae1a43f3f49ec82dee3088e7bf6a138954bc44ae0b0b362896c1a7157"}
    for filename, source in (("marte_runner.sh", runner), ("paths.sh", paths)):
        if source.is_symlink() or not source.is_file() or sha256(source.read_bytes()) != expected[filename]:
            raise ScenarioError(f"The installed H3 {filename} is missing or differs from the frozen reference")
    if not os.access(physical, os.X_OK):
        raise ScenarioError("S05 intake must be executable")
    selected_sha = info["profiles"][profile]["sha256"]
    # The selected archive file is re-checked for this run; never regenerated.
    if sha256(config.read_bytes()) != selected_sha:
        raise ScenarioError("Selected archived profile changed before invocation")
    cmd = [str(physical), identifier, profile, str(config), str(info["params"]["DURATION"]), str(validator)]
    print(f"SCENARIO_ID={identifier}")
    print(f"PROFILE={profile}")
    print(f"SOURCE_CONFIG_SHA256={selected_sha}")
    print("S05_RUNTIME_QUALIFICATION=NOT_PROVEN")
    seen_dirs = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", bufsize=1) as proc:
        assert proc.stdout is not None
        for line in proc.stdout:
            if display_output:
                print(line, end="", flush=True)
            if line.startswith("RUN_DIR="):
                seen_dirs.append(line[len("RUN_DIR="):].strip())
        rc = proc.wait()
    if not seen_dirs or any(name != seen_dirs[0] for name in seen_dirs):
        print("S05_INTAKE_ERROR=RUN_DIR_MISSING_OR_CONFLICTING", file=sys.stderr)
        return 3
    run_dir = Path(seen_dirs[0])
    try:
        if not f02_absolute(str(run_dir)) or str(run_dir.resolve(strict=True)) != str(run_dir):
            raise ValueError("not an absolute physical F02 run directory")
        if not run_dir.is_dir() or not (run_dir / "s05_summary.txt").is_file():
            raise ValueError("missing S05 run summary")
        record = physical.parent.parent / "common" / "runs_root.path"
        if record.exists():
            root = record.read_text(encoding="ascii").rstrip("\n")
        else:
            root = os.environ.get("MARTE_ACADEMIC_RUNS_ROOT", "")
        if not root or str(run_dir.parent) != root or str(Path(root).resolve(strict=True)) != root:
            raise ValueError("RUN_DIR is not under the registered physical results root")
        fields = {}
        for row in (run_dir / "s05_summary.txt").read_text(encoding="ascii").splitlines():
            if "=" not in row:
                raise ValueError("malformed summary")
            k, value = row.split("=", 1)
            if k in fields:
                raise ValueError("duplicate summary field")
            fields[k] = value
        if (fields.get("SCENARIO_ID"), fields.get("PROFILE"),
            fields.get("SOURCE_CONFIG_SHA256"), fields.get("RUN_DIR")) != (
                identifier, profile, selected_sha, str(run_dir)):
            raise ValueError("run summary does not match verified request")
        manifest = (run_dir / "results.sha256").read_text(encoding="ascii")
        manifest_names = set()
        for row in manifest.splitlines():
            match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._ -]+)", row)
            if not match or match.group(2) in manifest_names:
                raise ValueError("invalid run results manifest")
            name = match.group(2)
            manifest_names.add(name)
            item = run_dir / name
            if item.is_symlink() or not item.is_file() or sha256_file(item) != match.group(1):
                raise ValueError("run evidence hash mismatch")
        if not {"s05_summary.txt", "validation.txt", "runner_summary.txt", "run.log", "hashes.sha256"} <= manifest_names:
            raise ValueError("incomplete run manifest")
        if rc == 0 and fields.get("FINAL_RESULT") != "PASS":
            raise ValueError("false successful exit status")
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"S05_INTAKE_ERROR={exc}", file=sys.stderr)
        return 3
    if sha256_file(config) != selected_sha:
        print("S05_INTAKE_ERROR=ARCHIVED_SOURCE_CHANGED_AFTER_RUN", file=sys.stderr)
        return 3
    if result_sink is not None:
        validation = {}
        for row in (run_dir / "validation.txt").read_text(encoding="ascii").splitlines():
            if "=" in row:
                key, value = row.split("=", 1)
                validation[key] = value
        result_sink.update(fields=fields, validation=validation, run_dir=str(run_dir))
    return rc


def menu():
    """S03-H3-style selection, profile and confirmation; no suite-wide options."""
    while True:
        print("\n============================================================")
        print("MARTe2 Benchmark Suite — S05 Academic")
        print("============================================================")
        print("1) Create S05 scenario")
        print("2) Run S05 scenario")
        print("3) S05 help")
        print("0) Back to main menu")
        try:
            choice = input("Selection: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExit S05")
            return
        if choice == "0":
            return
        try:
            if choice == "2":
                menu_run()
            elif choice == "3":
                print("S05 creates reproducible MARTe2 copy-workload scenarios.")
                print("Create: enter N, M, P, SEED, FREQ, DURATION and CONST_VALUE.")
                print("Run: choose an archived scenario and MINIMAL, TEST or DIAGNOSTIC.")
                print("The duration is frozen with the scenario, not overridden at Run.")
                print("The installed Benchmark+ runtime and results directory are used automatically.")
                print("Results and logs are saved in a unique run directory; no automatic retries.")
                print("Known shutdown anomalies remain visible; real-time timing is not qualified.")
            elif choice == "1":
                request = {}
                print("Enter c to cancel without saving.")
                for key in PARAMETERS:
                    raw = input(f"{key} [{DEFAULTS[key]}]: ").strip()
                    if raw.lower() == "c":
                        print("CANCELLED: no scenario written")
                        break
                    request[key] = raw if raw else DEFAULTS[key]
                else:
                    params = normalized_params(request)
                    print("Request:", ", ".join(f"{key}={params[key]}" for key in PARAMETERS))
                    if input("Create? [y/N]: ").strip().lower() != "y":
                        print("CANCELLED: no scenario written")
                    else:
                        show_result(*generate(params))
            else:
                print("Invalid menu selection. No execution attempted.")
        except (EOFError, KeyboardInterrupt):
            print("\nCANCELLED: no execution attempted")
        except ScenarioError as exc:
            print(f"ERROR: {exc}")

def main(argv=None):
    parser = argparse.ArgumentParser(description="S05 academic generator with S03-H3-style live execution menu")
    operations = parser.add_subparsers(dest="operation")
    create = operations.add_parser("generate", help="generate an archived scenario")
    for key in PARAMETERS:
        create.add_argument("--" + key.lower().replace("_", "-"), default=DEFAULTS[key])
    checking = operations.add_parser("verify", help="read-only check of an existing scenario")
    checking.add_argument("scenario", help="legacy S05 hash or S05_DEBUG_ACTIVE parameters/date")
    once = operations.add_parser("run-once", help="one installed H3/S05 run; real-time timing not qualified")
    once.add_argument("--scenario", required=True, help="existing legacy or S05_DEBUG_ACTIVE archive ID")
    once.add_argument("--profile", required=True, choices=tuple(PROFILE_FILES))
    once.add_argument("--intake", help="optional installed S05 launcher path (must equal suite location)")
    args = parser.parse_args(argv)
    try:
        if args.operation == "generate":
            request = {key: getattr(args, key.lower()) for key in PARAMETERS}
            show_result(*generate(request))
        elif args.operation == "run-once":
            return run_once(args.scenario, args.profile, args.intake or menu_intake_path())
        elif args.operation == "verify":
            info = verify(args.scenario)
            print(f"VERIFIED: {args.scenario}")
            print(f"Config SHA-256: {info['config_sha256']}")
            print("NOT RUN IN MARTe2")
        else:
            menu()
        return 0
    except ScenarioError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
