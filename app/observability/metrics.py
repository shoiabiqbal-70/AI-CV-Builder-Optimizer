"""Turns saved agent steps into the numbers on the Monitoring screen."""

_EXTRAS = {"Cover Letter Writer", "Interview Coach", "Outreach Writer"}  # made after the CV, so not part of its cost


def percentile(values: list[float], share: float) -> float:
    """The value that `share` of the list is at or below. 0.5 is the median, 0.95 a slow case."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))] if ordered else 0.0


def cost_per_cv(rows: list[tuple]) -> tuple[int, float | None]:
    """How many CVs were finished, and what one cost on average. Sessions that made no CV do not count."""
    sessions: dict[str, list[tuple]] = {}
    for row in rows:
        if row[0] and row[2] not in _EXTRAS:
            sessions.setdefault(row[0], []).append(row)
    # A CV is finished once the Fact-Checker has checked it without an error.
    costs = [sum(r[6] for r in steps) for steps in sessions.values() if any(r[2] == "Fact-Checker" and not r[7] for r in steps)]
    return len(costs), round(sum(costs) / len(costs), 5) if costs else None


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
        paths[path]["cvs"], paths[path]["cost_per_cv_usd"] = cost_per_cv(group)
    return {"by_agent": {name: describe(group) for name, group in sorted(by_agent.items())}, "by_path": paths}
