from __future__ import annotations

from datetime import datetime, timezone
from statistics import median
from math import ceil
from time import perf_counter_ns
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler


NODES = {"intake", "plan", "retrieve", "decide", "respond", "escalate", "persist"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class GraphTrace(BaseCallbackHandler):
    """Measures LangGraph nodes without retaining their inputs and outputs."""

    run_inline = True

    def __init__(self) -> None:
        self.trace_id = str(uuid4())
        self.start_ns = perf_counter_ns()
        self.events = []
        self._active = {}

    def on_chain_start(self, serialized, inputs, *, run_id, name=None, metadata=None, **kwargs):
        if name in NODES and (metadata or {}).get("langgraph_node") == name:
            self._active[run_id] = (name, perf_counter_ns(), utc_now())

    def _finish(self, run_id, error=None):
        started = self._active.pop(run_id, None)
        if started is None:
            return
        name, start_ns, timestamp = started
        self.events.append({
            "trace_id": self.trace_id,
            "node": name,
            "timestamp_utc": timestamp,
            "offset_ms": (start_ns - self.start_ns) / 1e6,
            "duration_ms": (perf_counter_ns() - start_ns) / 1e6,
            "status": "error" if error is not None else "ok",
            "error_type": type(error).__name__ if error is not None else None,
        })

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        self._finish(run_id)

    def on_chain_error(self, error, *, run_id, **kwargs):
        self._finish(run_id, error)


def summarize(rows: list[dict], events: list[dict]) -> dict:
    normal = [row for row in rows if not row["injected"]]
    labels = {}
    for row in normal:
        labels.setdefault(row["case"], []).append(row)
    repeated = [group for group in labels.values() if len(group) >= 2]
    agreements = sum(
        len({(row["route"], row["action"], row["status"]) for row in group}) == 1
        for group in repeated
    )
    times = sorted(row["duration_ms"] for row in normal)
    successful = [row for row in normal if row["status"] == "ok"]
    checked_sources = [row for row in normal if row["expected_source"] is not None]
    nodes = {}
    normal_ids = {row["trace_id"] for row in normal}
    for event in events:
        if event["trace_id"] in normal_ids and event["status"] == "ok":
            nodes.setdefault(event["node"], []).append(event["duration_ms"])
    return {
        "requests": len(normal),
        "correct": sum(row["correct"] for row in normal),
        "consistent_cases": agreements,
        "repeated_cases": len(repeated),
        "technical_errors": len(normal) - len(successful),
        "injected_errors": sum(row["injected"] and row["status"] == "error" for row in rows),
        "source_checks": len(checked_sources),
        "top_source_hits": sum(row["source_ok"] for row in checked_sources),
        "p50_ms": median(times) if times else None,
        "p95_ms": times[ceil(0.95 * len(times)) - 1] if times else None,
        "cpu_total_ms": sum(row["cpu_ms"] for row in normal),
        "nodes": {name: {"count": len(values), "median_ms": median(values)} for name, values in nodes.items()},
    }
