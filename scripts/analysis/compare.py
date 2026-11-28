#!/usr/bin/env python3
"""Compare two `describe` runs, entry by entry.

Two questions this answers, and no existing tool did:

* **Did the model change?** Same entries, two runs (or two models): which names
  moved, which text got longer or shorter, which verdicts flipped.
* **Did the *batch* change?** A single line can pass while the run as a whole
  homogenises. Opening mix, name-change rate and description length are the
  measures that catch that, and they are printed side by side.

    ./scripts/tiv.py compare                       # two newest runs
    ./scripts/tiv.py compare --a reviews/X --b reviews/Y
    ./scripts/tiv.py compare --md > comparison.md

Read-only.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for extra in (os.path.join(REPO_ROOT, "scripts", "ai"), SCRIPT_DIR):
    if extra not in sys.path:
        sys.path.insert(0, extra)

import job as job_module  # noqa: E402
import style as style_module  # noqa: E402


def load_run(path: str | None) -> job_module.Run | None:
    if path:
        return job_module.Run.open(path)
    return job_module.Run.latest()


def summarise(run: job_module.Run) -> dict:
    """Batch-level measures, so two runs can be held against each other."""
    items = []
    for name in sorted(run.manifest["items"]):
        result = run.result(name)
        if result:
            items.append(result)
    candidates = [i.get("candidate") or {} for i in items]
    lengths = [
        len(c.get("description") or "") for c in candidates
        if c.get("description")
    ]
    openings = {}
    for candidate in candidates:
        kind = style_module.opening_kind(candidate.get("summary"))
        openings[kind] = openings.get(kind, 0) + 1
    latencies = [
        i["latency_s"] for i in items
        if isinstance(i.get("latency_s"), (int, float))
    ]
    renamed = 0
    for item in items:
        current = (item.get("current") or {}).get("displayName") or ""
        candidate = (item.get("candidate") or {}).get("displayName") or ""
        if current.strip() != candidate.strip():
            renamed += 1
    return {
        "run": run.manifest.get("run_id"),
        "model": run.manifest.get("model"),
        "style": run.manifest.get("style_version"),
        "entries": len(items),
        "passed": sum(1 for i in items if i.get("verdict") == "pass"),
        "renamed": renamed,
        "openings": openings,
        "length_median": int(statistics.median(lengths)) if lengths else 0,
        "length_min": min(lengths) if lengths else 0,
        "length_max": max(lengths) if lengths else 0,
        "latency_median": (
            round(statistics.median(latencies), 1) if latencies else None
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare describe runs: two, or as many as you pass."
    )
    parser.add_argument("--a", metavar="DIR", help="first run (older)")
    parser.add_argument("--b", metavar="DIR", help="second run (newer)")
    parser.add_argument("--run", action="append", default=[], metavar="DIR",
                        help="add a run to a multi-run table (repeatable)")
    parser.add_argument("--md", action="store_true", help="markdown output")
    args = parser.parse_args(argv)

    if args.run:
        return multi_run(args.run, markdown=args.md)

    run_b = load_run(args.b)
    run_a = load_run(args.a)
    if run_b is None or run_a is None:
        print("need two runs under reviews/ (or pass --a and --b)")
        return 0
    if run_a.root == run_b.root:
        print("both selections resolved to the same run; pass --a and --b")
        return 0

    a, b = summarise(run_a), summarise(run_b)
    rows = (
        ("model", a["model"], b["model"]),
        ("style", a["style"], b["style"]),
        ("entries", a["entries"], b["entries"]),
        ("passed", a["passed"], b["passed"]),
        ("names changed", a["renamed"], b["renamed"]),
        ("description median", a["length_median"], b["length_median"]),
        ("description range",
         f"{a['length_min']}-{a['length_max']}",
         f"{b['length_min']}-{b['length_max']}"),
        ("latency median (s)", a["latency_median"], b["latency_median"]),
        ("openings", a["openings"], b["openings"]),
    )

    if args.md:
        print(f"# {a['run']} vs {b['run']}\n")
        print("| measure | " + str(a["run"]) + " | " + str(b["run"]) + " |")
        print("|---|---|---|")
        for label, left, right in rows:
            print(f"| {label} | {left} | {right} |")
        print("")
    else:
        print(f"A: {a['run']}   B: {b['run']}")
        for label, left, right in rows:
            print(f"  {label:20s} A={left!s:28s} B={right}")

    shared = [
        name for name in sorted(run_a.manifest["items"])
        if name in run_b.manifest["items"]
    ]
    print("")
    for name in shared:
        left = run_a.result(name) or {}
        right = run_b.result(name) or {}
        left_name = (left.get("candidate") or {}).get("displayName") or "-"
        right_name = (right.get("candidate") or {}).get("displayName") or "-"
        marker = "  " if left_name == right_name else "* "
        print(f"{marker}{name}")
        if left_name != right_name:
            print(f"    A name: {left_name}")
            print(f"    B name: {right_name}")
        left_desc = len(
            (left.get("candidate") or {}).get("description") or ""
        )
        right_desc = len(
            (right.get("candidate") or {}).get("description") or ""
        )
        print(f"    desc chars A={left_desc} B={right_desc} | "
              f"verdict A={left.get('verdict')} B={right.get('verdict')}")
    return 0


def multi_run(paths: list[str], markdown: bool = False) -> int:
    """One table for N runs -- the shape a model comparison actually needs."""
    runs = [job_module.Run.open(path) for path in paths]
    summaries = [summarise(run) for run in runs]
    labels = [
        f"{s['model']} ({s['style']})" for s in summaries
    ]

    def row(label: str, values: list) -> str:
        cells = " | ".join(str(v) for v in values)
        return f"| {label} | {cells} |"

    if markdown:
        print("| measure | " + " | ".join(labels) + " |")
        print("|---" * (len(labels) + 1) + "|")
        for key, label in (
            ("entries", "entries"),
            ("passed", "passed"),
            ("renamed", "names changed"),
            ("length_median", "description median"),
            ("latency_median", "latency median (s)"),
        ):
            print(row(label, [s[key] for s in summaries]))
        print(row("openings", [s["openings"] for s in summaries]))
        return 0

    for summary, label in zip(summaries, labels):
        print(f"\n{label}  [{summary['run']}]")
        print(f"  entries {summary['entries']}  passed {summary['passed']}  "
              f"names changed {summary['renamed']}")
        print(f"  description median {summary['length_median']} "
              f"({summary['length_min']}-{summary['length_max']})  "
              f"latency median {summary['latency_median']}s")
        print(f"  openings {summary['openings']}")

    names = sorted(set().union(*[
        set(run.manifest["items"]) for run in runs
    ]))
    print("\nper entry:")
    for name in names:
        cells = []
        for run in runs:
            result = run.result(name) or {}
            candidate = result.get("candidate") or {}
            cells.append(
                f"{(result.get('verdict') or '-'):4s} "
                f"{len(candidate.get('description') or ''):>4d}c "
                f"{(candidate.get('displayName') or '-')[:34]}"
            )
        print(f"  {name[:40]:40s} " + " | ".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
