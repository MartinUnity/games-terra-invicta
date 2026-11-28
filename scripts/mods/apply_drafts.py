#!/usr/bin/env python3
"""Land a describe run's accepted drafts in `Mods/` localization.

The run in `reviews/` is the review copy; this is the one step that changes
what players read. Three rules make that step safe:

* **Dry run is the default.** `--write` is required, and prints every line it
  would change first, so the reviewer sees the diff before it exists.
* **A snapshot comes first.** Writing rewrites files that took a full evening
  of drafting, so `backup/data-<date>.tar.gz` is created when the day does not
  have one yet (`backup/README.md` is the whitelist that allows exactly that
  name).
* **Only passed drafts are eligible.** A failed entry is refused by name
  rather than silently skipped, because an entry that failed the gate is a
  decision someone has to make, not a line to quietly write.

Field policy follows `D0`: the base game gives 59 of 754 projects a
description, so a draft that returns no description means *this entry should
not have one* and the old line is removed rather than kept. Summaries and names
are always written.

    ./scripts/tiv.py apply --dry-run          # what would change
    ./scripts/tiv.py apply --write            # do it
    ./scripts/tiv.py apply --only Project_X --write
"""

from __future__ import annotations

import argparse
import os
import sys
import tarfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for _extra in (
    os.path.join(REPO_ROOT, "scripts"),
    os.path.join(REPO_ROOT, "scripts", "analysis"),
    os.path.join(REPO_ROOT, "scripts", "ai"),
):
    if _extra not in sys.path:
        sys.path.insert(0, _extra)

import bundle as bundle_module  # noqa: E402
import job as job_module  # noqa: E402

MODS = os.path.join(REPO_ROOT, "Mods")
BACKUP = os.path.join(REPO_ROOT, "backup")

TEMPLATES = {"project": "TIProjectTemplate", "tech": "TITechTemplate"}
FIELDS = ("displayName", "summary", "description")


def loc_path(template: str, mods: str = MODS) -> str:
    return os.path.join(mods, "Localization", "en", f"{template}.en")


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read().splitlines()


def load_keys(lines: list[str]) -> dict[str, int]:
    """`{key: line index}`; a later duplicate wins, as the game does."""
    out: dict[str, int] = {}
    for index, line in enumerate(lines):
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        out[line.split("=", 1)[0]] = index
    return out


def plan_entry(context, item: dict) -> list[dict]:
    """The exact line edits one draft implies, without touching anything.

    Returned as data rather than applied here so the dry run, the writer and
    the tests all read the same decision.
    """
    name = item["dataName"]
    kind = context.kind(name)
    if kind not in TEMPLATES:
        return []
    template = TEMPLATES[kind]
    candidate = item.get("candidate") or {}
    edits = []
    for field in FIELDS:
        value = candidate.get(field)
        key = f"{template}.{field}.{name}"
        if field == "description":
            # D0: no description in the draft means it should not have one.
            edits.append({
                "name": name,
                "key": key,
                "field": field,
                "value": value if value else None,
                "action": "remove" if not value else "set",
            })
            continue
        if not value:
            continue
        edits.append({"name": name, "key": key, "field": field,
                      "value": value, "action": "set"})
    return edits


def apply_edits(lines: list[str], edits: list[dict]) -> tuple[list[str], list]:
    """Rewrite `lines` for these edits; return (lines, report).

    Removals work by index so a key that is absent is a no-op rather than an
    error: most entries have no description line to begin with.
    """
    index = load_keys(lines)
    report = []
    for edit in edits:
        key = edit["key"]
        if key not in index:
            if edit["action"] == "remove":
                report.append((edit["field"], "absent", None, None))
                continue
            lines.append(f"{key}={edit['value']}")
            index[key] = len(lines) - 1
            report.append((edit["field"], "added", None, edit["value"]))
            continue
        position = index[key]
        line = lines[position]
        old = line.split("=", 1)[1] if "=" in line else ""
        if edit["action"] == "remove":
            lines[position] = None
            report.append((edit["field"], "removed", old, None))
            continue
        if old == edit["value"]:
            report.append((edit["field"], "unchanged", old, edit["value"]))
            continue
        lines[position] = f"{key}={edit['value']}"
        report.append((edit["field"], "replaced", old, edit["value"]))
    return [line for line in lines if line is not None], report


def write_lines(path: str, lines: list[str]) -> None:
    """Replace the file's contents atomically, keeping a trailing newline."""
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def snapshot(mods: str, backup: str = BACKUP) -> str:
    """Take today's `data-<date>.tar.gz` if it is not there yet.

    The name is the one `backup/README.md` allows and `tiv backup` audits; a
    per-run directory would be the tidier-looking choice and would fail that
    check on the next sync.
    """
    stamp = time.strftime("%Y%m%d")
    target = os.path.join(backup, f"data-{stamp}.tar.gz")
    if os.path.exists(target):
        return target
    os.makedirs(backup, exist_ok=True)
    with tarfile.open(target, "w:gz") as archive:
        archive.add(mods, arcname="Mods")
    return target


def select(run, only: list[str] | None, force: bool) -> tuple[list, list]:
    """Split the finished entries into (eligible, refused).

    An entry with no recorded attempt is still queued, which is not a refusal:
    a run is applied while it is still running more often than not, and
    listing sixty-six pending names would bury the two that matter.
    """
    names = only or list(run.manifest["items"])
    eligible, refused = [], []
    for name in names:
        item = run.result(name)
        if item is None:
            continue
        if item.get("verdict") != "pass" and not force:
            rules = ", ".join(p["rule"] for p in item.get("problems") or [])
            refused.append((name, f"gate said no ({rules or 'error'})"))
        else:
            eligible.append(item)
    return eligible, refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="write accepted describe drafts into Mods/ localization",
    )
    parser.add_argument("--run",
                        help="run id under reviews/ (default: newest)")
    parser.add_argument("--reviews", default=None, help="reviews directory")
    parser.add_argument("--mods", default=MODS, help="Mods directory")
    parser.add_argument("--backup", default=BACKUP,
                        help="where the pre-write snapshot goes")
    parser.add_argument("--only", nargs="*", default=None,
                        help="restrict to these dataNames")
    parser.add_argument("--write", action="store_true",
                        help="actually write (default is a dry run)")
    parser.add_argument("--force", action="store_true",
                        help="also write drafts the gate rejected")
    parser.add_argument("--quiet", action="store_true",
                        help="counts only, no per-line detail")
    args = parser.parse_args(argv)

    reviews = args.reviews or os.path.join(REPO_ROOT, "reviews")
    run = (
        job_module.Run.open(os.path.join(reviews, args.run))
        if args.run else job_module.Run.latest(reviews)
    )
    if run is None:
        parser.error(f"no runs under {reviews}")

    context = bundle_module.Context()
    eligible, refused = select(run, args.only, args.force)
    for name, why in refused:
        print(f"refused {name}: {why}")
    if not eligible:
        print("nothing to apply")
        return 1 if refused else 0

    by_template: dict[str, list[dict]] = {}
    for item in eligible:
        for edit in plan_entry(context, item):
            by_template.setdefault(edit["key"].split(".", 1)[0], []).append(
                edit
            )

    counts = {"set": 0, "added": 0, "replaced": 0, "removed": 0,
              "unchanged": 0, "absent": 0}
    pending_writes: dict[str, list[str]] = {}
    for template, edits in sorted(by_template.items()):
        path = loc_path(template, args.mods)
        if not os.path.exists(path):
            print(f"missing localization file: {path}")
            return 1
        lines, report = apply_edits(read_lines(path), edits)
        pending_writes[path] = lines
        for edit, (field, action, before, after) in zip(edits, report):
            counts[action] += 1
            if args.quiet or action in ("unchanged", "absent"):
                continue
            print(f"{edit['name']} {field}: {action}")
            if before:
                print(f"    - {before[:100]}")
            if after:
                print(f"    + {after[:100]}")

    summary = ", ".join(f"{count} {name}" for name, count in counts.items()
                        if count)
    if not args.write:
        print(f"dry run: would change {summary} "
              f"({len(eligible)} entries)")
        return 0

    archive = snapshot(args.mods, args.backup)
    print(f"snapshot: {os.path.relpath(archive, REPO_ROOT)}")
    for path, lines in sorted(pending_writes.items()):
        write_lines(path, lines)
        print(f"wrote {os.path.relpath(path, REPO_ROOT)}")
    print(f"applied {summary} ({len(eligible)} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
