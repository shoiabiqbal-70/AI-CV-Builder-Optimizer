"""Turns saved agent steps into the numbers on the Monitoring screen."""


def percentile(values: list[float], share: float) -> float:
    """The value that `share` of the list is at or below. 0.5 is the median, 0.95 a slow case."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))] if ordered else 0.0


def summarize(rows: list[tuple]) -> dict:
    """Group steps by agent and by path. Each row matches Store.steps()."""
    by_agent: dict[str, list[tuple]] = {}
    by_path: dict[str, list[tuple]] = {}
    for row in rows:
        by_agent.setdefault(row[2], []).append(row)
        by_path.setdefault(row[1], []).append(row)

    def describe(group: list[tuple]) -> dict:
        """Sum up one group of steps: times, tokens, cost and errors."""
        times = [r[3] for r in group]
        return {
            "steps": len(group),
            "p50_ms": percentile(times, 0.5),
            "p95_ms": percentile(times, 0.95),
            "input_tokens": sum(r[4] for r in group),
            "output_tokens": sum(r[5] for r in group),
            "cost_usd": round(sum(r[6] for r in group), 5),
            "error_rate": round(sum(bool(r[7]) for r in group) / len(group), 4),
        }

    paths = {}
    for path, group in by_path.items():
        paths[path] = describe(group)
        # Cost per session uses sessions that still exist, because deleted ones are no longer linked.
        linked = [r for r in group if r[0]]
        sessions = {r[0] for r in linked}
        paths[path]["cost_per_session_usd"] = round(sum(r[6] for r in linked) / len(sessions), 5) if sessions else 0.0
    return {"by_agent": {name: describe(group) for name, group in sorted(by_agent.items())}, "by_path": paths}
