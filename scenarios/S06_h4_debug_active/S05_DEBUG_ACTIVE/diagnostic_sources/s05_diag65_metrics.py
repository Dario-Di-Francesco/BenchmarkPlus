"""Bounded, read-only Linux telemetry for the private S05 diagnostic session.

No commands, signals, sockets, native execution or command-line inspection are
performed here. ``members`` must be the existing verified-session enumerator,
for example ``h4.i12_session_members``. Identity is checked again when sampled.
CPU for the process group uses 100% = one logical CPU. RSS is a sum of process
RSS values, which may count shared pages more than once; it is not unique RAM.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import threading
import time


def _cpu_counters(proc_root: Path) -> dict[str, tuple[int, int]]:
    """Return total and idle+iowait ticks, without double-counting guest ticks."""
    result = {}
    for line in (proc_root / "stat").read_text(encoding="ascii").splitlines():
        fields = line.split()
        if not fields or not (fields[0] == "cpu" or
                              fields[0].startswith("cpu") and fields[0][3:].isdigit()):
            continue
        values = [int(value) for value in fields[1:9]]
        if len(values) < 4 or any(value < 0 for value in values):
            raise ValueError("Invalid host CPU counters")
        result[fields[0]] = (sum(values), values[3] + (values[4] if len(values) > 4 else 0))
    if "cpu" not in result:
        raise ValueError("Host CPU counters unavailable")
    return result


def _memory_counters(proc_root: Path) -> dict[str, int | None]:
    found = {}
    for line in (proc_root / "meminfo").read_text(encoding="ascii").splitlines():
        fields = line.split()
        if fields and fields[0] in ("MemTotal:", "MemAvailable:"):
            if len(fields) != 3 or fields[2] != "kB" or int(fields[1]) < 0:
                raise ValueError("Invalid host memory counters")
            found[fields[0][:-1]] = int(fields[1]) * 1024
    if "MemTotal" not in found:
        raise ValueError("Host memory counters unavailable")
    return {"host_memory_total_bytes": found["MemTotal"],
            "host_memory_available_bytes": found.get("MemAvailable")}


class ResourceSampler:
    """Sample only the pinned private session, at 0.5 s by default.

    ``session`` uses the existing H4 schema: pid, uid, leader_starttime. The
    optional proc_root and clock parameters support offline fixture testing.
    New/disappearing processes can leave unobserved CPU intervals; such rows
    are explicitly marked incomplete. Processes shorter than one interval
    may be missed completely. This is diagnostic sampling, not RT profiling.
    """

    def __init__(self, session, *, members, interval_s=0.5, max_duration_s=90.0,
                 proc_root="/proc", clock=None, clock_ticks=None, page_size=None):
        self.session = {key: session[key] for key in ("pid", "uid", "leader_starttime")}
        if any(type(value) is not int or value < 0 for value in self.session.values()):
            raise ValueError("Invalid pinned session")
        if self.session["pid"] <= 0 or self.session["uid"] != os.getuid():
            raise ValueError("Telemetry requires a private session owned by this UID")
        if not callable(members):
            raise ValueError("Verified session-member callback required")
        if not (math.isfinite(interval_s) and 0.1 <= interval_s <= 5.0 and
                math.isfinite(max_duration_s) and interval_s <= max_duration_s <= 90.0):
            raise ValueError("Invalid bounded sampling interval or duration")
        self.members = members
        self.interval_s = float(interval_s)
        self.max_duration_s = float(max_duration_s)
        self.proc_root = Path(proc_root)
        self.clock = time.monotonic if clock is None else clock
        self.clock_ticks = os.sysconf("SC_CLK_TCK") if clock_ticks is None else clock_ticks
        self.page_size = os.sysconf("SC_PAGE_SIZE") if page_size is None else page_size
        if self.clock_ticks <= 0 or self.page_size <= 0:
            raise ValueError("Invalid Linux tick or page size")
        self._start = None
        self._previous = None
        self._seen = {}
        self._records = []
        self._errors = []
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._sample_lock = threading.Lock()
        self._thread = None
        self._duration_limit_reached = False

    def _process(self, pid):
        if type(pid) is not int or pid <= 0:
            raise ValueError("Invalid PID from verified session enumerator")
        directory = self.proc_root / str(pid)
        raw = (directory / "stat").read_text(encoding="utf-8", errors="replace")
        end = raw.rfind(")")
        if end < 0 or int(raw.split("(", 1)[0].strip()) != pid:
            raise ValueError("Invalid process stat identity")
        fields = raw[end + 2:].split()  # field 3 is fields[0].
        if len(fields) < 22:
            raise ValueError("Incomplete process stat")
        starttime = int(fields[19])
        if (int(fields[2]) != self.session["pid"] or
                int(fields[3]) != self.session["pid"] or
                directory.stat().st_uid != self.session["uid"] or
                starttime < self.session["leader_starttime"]):
            raise ValueError("Process is outside the pinned private session")
        if pid == self.session["pid"] and starttime != self.session["leader_starttime"]:
            raise ValueError("Private session leader PID was reused")
        if pid in self._seen and self._seen[pid] != starttime:
            raise ValueError("Previously sampled process PID was reused")
        self._seen[pid] = starttime
        ticks, threads, pages = int(fields[11]) + int(fields[12]), int(fields[17]), int(fields[21])
        if ticks < 0 or threads < 0 or pages < 0:
            raise ValueError("Invalid process resource counters")
        return {"pid": pid, "starttime": starttime, "state": fields[0],
                "cpu_ticks": ticks, "rss_bytes": pages * self.page_size,
                "threads": threads}

    def sample(self):
        """Take one sample; failures degrade telemetry without commanding MARTe."""
        with self._sample_lock:
            return self._sample()

    def _sample(self):
        now = self.clock()
        if self._start is None:
            self._start = now
        row = {"utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
               "monotonic_s": now, "elapsed_s": round(now - self._start, 6),
               "processes": [], "warnings": [], "host_cpu_percent": None,
               "per_cpu_percent": {}, "host_busiest_cpu_percent": None,
               "host_memory_total_bytes": None, "host_memory_available_bytes": None,
               "observed_group_cpu_percent": None, "process_cpu_interval_complete": False,
               "group_rss_sum_bytes": None, "group_threads": None, "process_count": None}
        cpus, processes, members_ok = {}, {}, False
        try:
            cpus = _cpu_counters(self.proc_root)
        except (OSError, ValueError) as exc:
            row["warnings"].append("HOST_CPU_UNAVAILABLE: " + str(exc))
        try:
            row.update(_memory_counters(self.proc_root))
            if row["host_memory_available_bytes"] is None:
                row["warnings"].append("MEM_AVAILABLE_UNAVAILABLE")
        except (OSError, ValueError) as exc:
            row["warnings"].append("HOST_MEMORY_UNAVAILABLE: " + str(exc))
        try:
            pids = list(self.members(dict(self.session)))
            if len(pids) > 1024 or len(set(pids)) != len(pids):
                raise ValueError("Invalid bounded private-session member list")
            members_ok = True
            for pid in sorted(pids):
                try:
                    item = self._process(pid)
                    processes[(pid, item["starttime"])] = item
                except FileNotFoundError:
                    members_ok = False
                    row["warnings"].append("PROCESS_EXITED_DURING_SAMPLE: " + str(pid))
                except (OSError, ValueError) as exc:
                    members_ok = False
                    row["warnings"].append("PROCESS_SAMPLE_REJECTED: " + str(pid) + ": " + str(exc))
            row["process_count"] = len(processes)
            row["group_rss_sum_bytes"] = sum(item["rss_bytes"] for item in processes.values())
            row["group_threads"] = sum(item["threads"] for item in processes.values())
        except Exception as exc:  # Existing H4 enumerator has its own exception type.
            members_ok = False
            row["warnings"].append("SESSION_ENUMERATION_UNAVAILABLE: " + str(exc))
        previous = self._previous
        if previous is not None:
            elapsed = now - previous["time"]
            if elapsed > 0:
                for name, counters in cpus.items():
                    if name not in previous["cpus"]:
                        continue
                    total = counters[0] - previous["cpus"][name][0]
                    idle = counters[1] - previous["cpus"][name][1]
                    if total > 0 and 0 <= idle <= total:
                        percentage = round(100.0 * (total - idle) / total, 3)
                        if name == "cpu":
                            row["host_cpu_percent"] = percentage
                        else:
                            row["per_cpu_percent"][name] = percentage
                common = set(processes) & set(previous["processes"])
                delta = [processes[key]["cpu_ticks"] - previous["processes"][key]["cpu_ticks"]
                         for key in common]
                if common and all(value >= 0 for value in delta):
                    row["observed_group_cpu_percent"] = round(
                        100.0 * sum(delta) / self.clock_ticks / elapsed, 3)
                elif any(value < 0 for value in delta):
                    row["warnings"].append("PROCESS_CPU_COUNTER_REGRESSION")
                row["process_cpu_interval_complete"] = bool(
                    members_ok and previous["members_ok"] and
                    set(processes) == set(previous["processes"]) and
                    all(value >= 0 for value in delta))
                if not processes and not previous["processes"] and row["process_cpu_interval_complete"]:
                    row["observed_group_cpu_percent"] = 0.0
            else:
                row["warnings"].append("NONPOSITIVE_SAMPLE_INTERVAL")
        if row["per_cpu_percent"]:
            row["host_busiest_cpu_percent"] = max(row["per_cpu_percent"].values())
        row["processes"] = list(processes.values())
        row["sample_end_monotonic_s"] = self.clock()
        if row["sample_end_monotonic_s"] < now:
            row["warnings"].append("SAMPLE_CLOCK_REGRESSION")
        self._previous = {"time": now, "cpus": cpus, "processes": processes,
                          "members_ok": members_ok}
        with self._lock:
            self._records.append(row)
        return row

    def start(self):
        """Start once; check the finite time bound between read-only samples."""
        if self._thread is not None or self._stop_event.is_set():
            raise RuntimeError("Sampler cannot be restarted")
        self._start = self.clock()
        self._thread = threading.Thread(target=self._run, name="s05-resource-sampler", daemon=True)
        self._thread.start()
        return self

    def _run(self):
        try:
            while not self._stop_event.is_set():
                self.sample()
                remaining = self.max_duration_s - (self.clock() - self._start)
                if remaining <= 0:
                    self._duration_limit_reached = True
                    return
                self._stop_event.wait(min(self.interval_s, remaining))
        except Exception as exc:
            with self._lock:
                self._errors.append(type(exc).__name__ + ": " + str(exc))

    def stop(self, timeout_s=2.0):
        """Request termination and report whether the sampler joined successfully."""
        if not math.isfinite(timeout_s) or not 0 <= timeout_s <= 5:
            raise ValueError("Invalid sampler join bound")
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
        return self.summary()

    def summary(self):
        with self._lock:
            records, errors = list(self._records), list(self._errors)
        def maximum(field):
            values = [row[field] for row in records if row[field] is not None]
            return max(values) if values else None
        joined = self._thread is None or not self._thread.is_alive()
        warnings = sum(bool(row["warnings"]) for row in records)
        group_intervals = sum(row["observed_group_cpu_percent"] is not None for row in records)
        host_intervals = sum(row["host_cpu_percent"] is not None for row in records)
        complete_intervals = sum(row["process_cpu_interval_complete"] for row in records)
        return {
            "schema": "S05_DIAG65_RESOURCES_V1", "session": dict(self.session),
            "interval_s": self.interval_s, "max_duration_s": self.max_duration_s,
            "sample_count": len(records), "elapsed_s": records[-1]["elapsed_s"] if records else 0,
            "sampler_joined": joined, "duration_limit_reached": self._duration_limit_reached,
            "status": "COMPLETE" if group_intervals and host_intervals and
                      complete_intervals == len(records) - 1 and
                      not warnings and not errors and joined else "DEGRADED",
            "samples_with_warnings": warnings, "sampler_errors": errors,
            "group_cpu_valid_intervals": group_intervals, "host_cpu_valid_intervals": host_intervals,
            "complete_process_cpu_intervals": complete_intervals,
            "observed_group_cpu_peak_percent_one_core_basis": maximum("observed_group_cpu_percent"),
            "host_cpu_peak_percent_all_cores_basis": maximum("host_cpu_percent"),
            "host_busiest_cpu_peak_percent": maximum("host_busiest_cpu_percent"),
            "group_rss_sum_peak_bytes": maximum("group_rss_sum_bytes"),
            "group_threads_peak": maximum("group_threads"),
            "host_memory_available_min_bytes": min(
                (r["host_memory_available_bytes"] for r in records
                 if r["host_memory_available_bytes"] is not None), default=None),
            "limitations": [
                "Diagnostic polling; no real-time or loss-free qualification.",
                "Group CPU: 100 percent equals one logical CPU; multiple threads may exceed 100.",
                "CPU deltas only cover processes present at both sample endpoints; short-lived processes may be missed.",
                "Sum of process RSS may count shared pages repeatedly; not unique physical memory.",
                "Host CPU and memory include unrelated system activity.",
                "Sampler and controller overhead outside the private session is not included in group CPU."
            ]
        }

    def phase_summary(self, start_monotonic_s, end_monotonic_s):
        """Summarize only samples and CPU intervals fully enclosed by a phase.

        Both complete sampling operations must be inside the requested phase
        for a CPU interval to qualify. Boundary intervals are not interpolated.
        RSS is an instantaneous sampled sum, not a phase-wide memory maximum.
        Group CPU peaks based on complete identities and partial observations
        are reported separately; neither attributes a bottleneck automatically.
        """
        if not (math.isfinite(start_monotonic_s) and math.isfinite(end_monotonic_s)
                and end_monotonic_s >= start_monotonic_s):
            raise ValueError("Invalid bounded phase timestamps")
        with self._lock:
            records = list(self._records)

        def inside(row):
            return (start_monotonic_s <= row["monotonic_s"] <=
                    row["sample_end_monotonic_s"] <= end_monotonic_s)

        samples = [row for row in records if inside(row)]
        intervals = [(previous, current) for previous, current in zip(records, records[1:])
                     if inside(previous) and inside(current) and
                     previous["sample_end_monotonic_s"] <= current["monotonic_s"] and
                     previous["monotonic_s"] < current["monotonic_s"]]
        endpoints = [current for _, current in intervals]
        complete = [row for row in endpoints if row["process_cpu_interval_complete"] and
                    row["observed_group_cpu_percent"] is not None]

        def peak(rows, field):
            return max((row[field] for row in rows if row[field] is not None), default=None)

        coverage = sum(current["monotonic_s"] - previous["monotonic_s"]
                       for previous, current in intervals)
        group_coverage = sum(current["monotonic_s"] - previous["monotonic_s"]
                             for previous, current in intervals
                             if current["process_cpu_interval_complete"] and
                             current["observed_group_cpu_percent"] is not None)
        host_coverage = sum(current["monotonic_s"] - previous["monotonic_s"]
                            for previous, current in intervals
                            if current["host_cpu_percent"] is not None)
        duration = end_monotonic_s - start_monotonic_s
        host_intervals = sum(row["host_cpu_percent"] is not None for row in endpoints)
        reasons = []
        if not intervals:
            reasons.append("NO_CPU_INTERVAL_ENTIRELY_INSIDE_PHASE")
        if any(row["warnings"] for row in samples):
            reasons.append("SAMPLING_WARNINGS_IN_PHASE")
        if len(complete) < len(intervals):
            reasons.append("PROCESS_CPU_INTERVALS_INCOMPLETE")
        if host_intervals < len(intervals):
            reasons.append("HOST_CPU_INTERVALS_MISSING")
        return {
            "schema": "S05_DIAG65_RESOURCE_PHASE_V1",
            "start_monotonic_s": start_monotonic_s, "end_monotonic_s": end_monotonic_s,
            "phase_duration_s": round(duration, 6), "sample_count": len(samples),
            "fully_enclosed_cpu_intervals": len(intervals),
            "complete_process_cpu_intervals": len(complete),
            "host_cpu_valid_intervals": host_intervals,
            "covered_interval_s": round(coverage, 6),
            "coverage_fraction": round(coverage / duration, 6) if duration > 0 else 0.0,
            "complete_group_cpu_covered_s": round(group_coverage, 6),
            "host_cpu_covered_s": round(host_coverage, 6),
            "status": "INSUFFICIENT_SAMPLES" if not intervals else
                      "DEGRADED" if reasons else "SAMPLED",
            "quality_reasons": reasons,
            "group_cpu_peak_percent_one_core_basis_complete_intervals":
                peak(complete, "observed_group_cpu_percent"),
            "observed_group_cpu_peak_percent_one_core_basis_including_partial":
                peak(endpoints, "observed_group_cpu_percent"),
            "host_cpu_peak_percent_all_cores_basis": peak(endpoints, "host_cpu_percent"),
            "host_busiest_cpu_peak_percent": peak(endpoints, "host_busiest_cpu_percent"),
            "group_rss_sum_sampled_peak_bytes": peak(samples, "group_rss_sum_bytes"),
            "group_threads_sampled_peak": peak(samples, "group_threads"),
            "host_memory_available_sampled_min_bytes": min(
                (row["host_memory_available_bytes"] for row in samples
                 if row["host_memory_available_bytes"] is not None), default=None),
            "limitations": [
                "Only CPU intervals with both complete samples inside the phase are included.",
                "covered_interval_s counts bracketed time; per-metric covered seconds exclude invalid or incomplete readings.",
                "Boundary intervals are excluded, not interpolated; uncovered time is not measured.",
                "Process CPU intervals with changing or unverified membership are excluded from the complete-interval peak.",
                "RSS is a sampled sum with possible shared-page double counting, not unique physical memory.",
                "Sampling can miss short-lived processes and short peaks; no real-time qualification."
            ]
        }

    def write(self, output_dir):
        """Create three new telemetry files after stopping; never overwrite files."""
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("Stop the resource sampler before writing evidence")
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        with self._lock:
            records = list(self._records)
        fields = ["utc", "elapsed_s", "process_count", "observed_group_cpu_percent",
                  "process_cpu_interval_complete", "group_rss_sum_bytes", "group_threads",
                  "host_cpu_percent", "host_busiest_cpu_percent",
                  "host_memory_total_bytes", "host_memory_available_bytes", "warnings"]
        with (output / "resource_samples.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in records:
                writer.writerow({key: "; ".join(row[key]) if key == "warnings" else row[key]
                                 for key in fields})
        with (output / "resource_samples.jsonl").open("x", encoding="utf-8") as stream:
            for row in records:
                stream.write(json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n")
        result = self.summary()
        with (output / "resource_summary.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2, ensure_ascii=True)
            stream.write("\n")
        return result
