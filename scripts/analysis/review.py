#!/usr/bin/env python3
"""Render a finished batch as something a human can actually review.

The workflow this exists for: the local model drafts hundreds of entries over
days, and the reviews happen in sittings. Reading `reviews/<run>/items/*.json`
one file at a time is not a sitting, it is a chore. This prints one table:
current text against the candidate, with gate failures and the two drift flags
that matter more than any single line.

    ./scripts/tiv.py review                 # newest run, everything
    ./scripts/tiv.py review --flagged       # only name_unchanged / we_opening
    ./scripts/tiv.py review --failed        # only gate failures
    ./scripts/tiv.py review --md > batch.md # paste-able for a session

Read-only. It never writes to `reviews/` or `Mods/`.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for extra in (os.path.join(REPO_ROOT, "scripts", "ai"), SCRIPT_DIR):
    if extra not in sys.path:
        sys.path.insert(0, extra)

import job as job_module  # noqa: E402
import style as style_module  # noqa: E402


def load_items(run: job_module.Run) -> list[dict]:
    items = []
    for name in sorted(run.manifest["items"]):
        result = run.result(name)
        if result:
            items.append(result)
    return items


def drift(items: list[dict]) -> dict:
    """Batch-level measures: the failures a single line cannot show."""
    openings = Counter(
        style_module.opening_kind((i.get("candidate") or {}).get("summary"))
        for i in items
    )
    names = sum(
        1 for i in items if "name_unchanged" in (i.get("flags") or [])
    )
    decided = sum(
        1 for i in items if "name_from_rule" in (i.get("flags") or [])
    )
    rules = Counter(
        problem["rule"] for item in items
        for problem in (item.get("problems") or [])
    )
    lengths = [
        len((i.get("candidate") or {}).get("description") or "")
        for i in items
    ]
    lengths = [n for n in lengths if n]
    return {
        "entries": len(items),
        "passed": sum(1 for i in items if i.get("verdict") == "pass"),
        "names_unchanged": names,
        "names_decided_by_data": decided,
        "openings": dict(openings),
        "problems_by_rule": dict(rules.most_common()),
        "errors": sum(1 for i in items if i.get("verdict") == "error"),
        "description_lengths": {
            "n": len(lengths),
            "min": min(lengths) if lengths else 0,
            "median": sorted(lengths)[len(lengths) // 2] if lengths else 0,
            "max": max(lengths) if lengths else 0,
        },
    }


CLICHES = (
    "we refine", "we have spent", "the work is", "we have tuned",
    "we are not", "this effort", "it is not", "the work builds",
)


def openings_report(items: list[dict],
                    threshold: int) -> list[tuple[str, list]]:
    """Description openings shared by `threshold` or more entries.

    A gate sees one entry at a time, so it cannot know that 99 descriptions
    open the same way; this is the batch-level view. The base game opens 0 of
    60 descriptions with any phrase in CLICHES, which is what makes the
    measurement actionable rather than a matter of taste (notes row 64).
    """
    groups: dict[str, list] = {}
    for item in items:
        if item.get("verdict") != "pass":
            continue
        text = ((item.get("candidate") or {}).get("description")
                or "").lower()
        for phrase in CLICHES:
            if text.startswith(phrase):
                groups.setdefault(phrase, []).append(item["dataName"])
                break
    return sorted(
        ((phrase, names) for phrase, names in groups.items()
         if len(names) >= threshold),
        key=lambda pair: -len(pair[1]),
    )


def render_markdown(items: list[dict], stats: dict, title: str) -> str:
    lines = [f"# {title}", "", "## Batch drift", ""]
    lines.append(
        f"- entries: {stats['entries']} (passed {stats['passed']})"
    )
    lines.append(
        f"- names unchanged by the model: {stats['names_unchanged']} "
        f"(plus {stats['names_decided_by_data']} decided by data)"
    )
    lines.append(f"- summary openings: {stats['openings']}")
    lines.append(
        f"- gate failures by rule: {stats['problems_by_rule'] or 'none'}"
        f" (transport errors: {stats['errors']})"
    )
    lines.append(f"- description lengths: {stats['description_lengths']}")
    lines.append("")
    for item in items:
        candidate = item.get("candidate") or {}
        current = item.get("current") or {}
        flags = ", ".join(item.get("flags") or []) or "-"
        heading = f"{item['dataName']}  ({item.get('verdict')}; {flags})"
        lines.append(f"## {heading}")
        lines.append("")
        lines.append(f"- was: **{current.get('displayName')}**")
        lines.append(f"- now: **{candidate.get('displayName')}**")
        lines.append(f"- summary: {candidate.get('summary')}")
        description = (candidate.get("description") or "").replace(
            "<br/><br/>", "\n\n  "
        )
        lines.append(f"- description: {description or '(none)'}")
        problems = item.get("problems") or []
        if problems:
            lines.append("- gate: " + "; ".join(
                f"{p['rule']} {p['message']}" for p in problems
            ))
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render a review batch as a table."
    )
    parser.add_argument("--run", metavar="DIR", help="a specific run")
    parser.add_argument("--flagged", action="store_true",
                        help="only entries with drift flags")
    parser.add_argument("--failed", action="store_true",
                        help="only entries that failed the gate")
    parser.add_argument("--openings", type=int, default=0, metavar="N",
                        help="list descriptions whose opening is shared by N "
                             "or more entries")
    parser.add_argument("--recheck", action="store_true",
                        help="re-grade every draft with the current rules")
    parser.add_argument("--md", action="store_true",
                        help="markdown instead of a compact table")
    parser.add_argument("--limit", type=int, default=0,
                        help="stop after N entries (0 = all)")
    args = parser.parse_args(argv)

    run = (
        job_module.Run.open(args.run) if args.run
        else job_module.Run.latest()
    )
    if run is None:
        print("no runs under reviews/ yet")
        return 0

    items = load_items(run)
    if args.openings:
        groups = openings_report(items, args.openings)
        total = sum(len(names) for _, names in groups)
        print(f"{total} descriptions share an opening with "
              f">={args.openings} others")
        for phrase, names in groups:
            print(f"  {len(names):4}  open with {phrase!r}")
            if args.md:
                for name in names:
                    print(f"        {name}")
        return 0
    if args.recheck:
        import bundle as bundle_module
        context = bundle_module.Context()
        moved = 0
        duplicates = style_module.duplicate_names([
            (i["dataName"],
             (i.get("candidate") or {}).get("displayName") or "",
             (i.get("bundle") or {}).get("kind") or "other")
            for i in sorted(items, key=lambda i: i["dataName"])
        ])
        for item in items:
            problems = context.recheck(item)
            owner = duplicates.get(item["dataName"])
            if owner:
                problems.append({
                    "rule": "N9",
                    "message": f"displayName is already used by {owner}",
                })
            verdict = "pass" if not problems else "fail"
            if verdict != item.get("verdict"):
                moved += 1
                item["recorded_verdict"] = item.get("verdict")
            item["verdict"] = verdict
            item["problems"] = problems
        print(f"re-graded with the current rules; {moved} entries moved")
    stats = drift(items)
    if args.flagged:
        items = [i for i in items if i.get("flags")]
    if args.failed:
        items = [i for i in items if i.get("verdict") != "pass"]
    if args.limit:
        items = items[: args.limit]

    if args.md:
        title = f"Review batch {run.manifest.get('run_id')}"
        print(render_markdown(items, stats, title))
        return 0

    run_id = run.manifest.get("run_id")
    print(f"run {run_id}  ({stats['entries']} entries, "
          f"{stats['passed']} passed)")
    print(f"  model kept the name: {stats['names_unchanged']}   "
          f"data decided it: {stats['names_decided_by_data']}   "
          f"openings: {stats['openings']}")
    print(f"  description lengths: {stats['description_lengths']}")
    print(f"  gate failures by rule: {stats['problems_by_rule'] or 'none'}"
          f"   transport errors: {stats['errors']}")
    for item in items:
        candidate = item.get("candidate") or {}
        current = item.get("current") or {}
        flags = ",".join(item.get("flags") or []) or "-"
        print(f"\n{item['dataName']}  [{item.get('verdict')}; {flags}]")
        print(f"  name: {current.get('displayName')}  ->  "
              f"{candidate.get('displayName')}")
        print(f"  sum : {candidate.get('summary')}")
        description = (candidate.get("description") or "").replace(
            "<br/><br/>", " / "
        )
        print(f"  desc: {description[:400] or '(none)'}")
        if item.get("problems"):
            print("  gate: " + "; ".join(
                p["rule"] for p in item["problems"]
            ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
