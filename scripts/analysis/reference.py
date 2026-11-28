#!/usr/bin/env python3
"""Every display name, summary and description in one table, for reading.

The review tools answer questions about a *run*; this answers "what would the
mod say if we shipped everything so far", which is the only way to catch a
problem that is only visible across entries -- two rows drifting into the same
phrase, a word from the old model surviving in one corner, a family whose names
no longer line up.

Two modes, because they answer the two questions asked of a finished batch:

* **the table** (`--tsv`, `--md`) -- one row per entry: dataName, kind, display
  name, summary, description, where it came from (draft run or shipped text),
  its length and its flags. Dropping it in `reviews/` makes it greppable.
* **`--where TEXT`** -- every place that string lives in the shipped data: the
  `dataName`, `friendlyName` and `.en` key in each template. A rename is not
  done when the display name changes; it is done when nothing still refers to
  the old one (notes row 59).

    ./scripts/tiv.py reference --out reviews/reference.tsv
    ./scripts/tiv.py reference --grep "rage|Version Two"
    ./scripts/tiv.py reference --where Maelstrom
"""

from __future__ import annotations

import argparse
import os
import re
import sys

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
import graph as graph_module  # noqa: E402
import job as job_module  # noqa: E402
import style as style_module  # noqa: E402

MODS = os.path.join(REPO_ROOT, "Mods")
LOC = os.path.join(MODS, "Localization", "en")
PROJECT, TECH = "TIProjectTemplate", "TITechTemplate"


def load_drafts(runs: list) -> dict[str, tuple[str, dict]]:
    """`{dataName: (run id, item)}` for the newest accepted draft of each.

    The newest accepted draft wins across a chain, the same rule `apply` uses,
    so the table describes what a write would actually produce.
    """
    drafts: dict[str, tuple[str, dict]] = {}
    for run in runs:
        run_id = run.manifest.get("run_id") or os.path.basename(run.root)
        for name in run.manifest["items"]:
            item = run.result(name)
            if item and item.get("verdict") == "pass":
                drafts[name] = (run_id, item)
    return drafts


def rows(context, drafts: dict) -> list[dict]:
    """One row per entry the mod defines, draft where we have one."""
    out = []
    for template, names in (
        (PROJECT, sorted(context.mod_projects)),
        (TECH, sorted(context.mod_techs)),
    ):
        for name in names:
            kind = "project" if template == PROJECT else "tech"
            shipped = {
                "displayName": context.loc.get(
                    f"{template}.displayName.{name}"),
                "summary": context.loc.get(f"{template}.summary.{name}"),
                "description": context.loc.get(
                    f"{template}.description.{name}"),
            }
            if name in drafts:
                run_id, item = drafts[name]
                candidate = item.get("candidate") or {}
                source = f"draft {run_id}"
                text = {
                    "displayName": candidate.get("displayName"),
                    "summary": candidate.get("summary"),
                    "description": candidate.get("description"),
                }
                flags = ",".join(item.get("flags") or [])
            else:
                source = "shipped"
                text = shipped
                flags = ""
            out.append({
                "kind": kind,
                "dataName": name,
                "displayName": clean(text["displayName"]),
                "summary": clean(text["summary"]),
                "description": clean(text["description"]),
                "was": clean(shipped["displayName"] or ""),
                "chars": len(text["description"] or ""),
                "source": source,
                "flags": flags,
            })
    for template in hardware_templates():
        # Only what the mod defines: `context.loc` is the merged base+mod map,
        # so listing its keys would put 1,300 base-game guns in a table meant
        # for reading this mod's own text.
        for name in mod_entries(template):
            value = context.loc.get(f"{template}.displayName.{name}") or name
            out.append({
                "kind": template.replace("Template", "").lower(),
                "dataName": name,
                "displayName": clean(value),
                "summary": clean(context.loc.get(
                    f"{template}.summary.{name}")),
                "description": clean(context.loc.get(
                    f"{template}.description.{name}")),
                "was": clean(value),
                "chars": len(context.loc.get(
                    f"{template}.description.{name}") or ""),
                "source": "shipped",
                "flags": "hardware",
            })
    return out


def clean(text: str | None) -> str:
    """One line, no stray spacing: a table row has to survive grep."""
    return " ".join((text or "").replace("\t", " ").split())


def mod_entries(template: str) -> list[str]:
    """The dataNames this mod defines in one template file."""
    path = os.path.join(MODS, f"{template}.json")
    if not os.path.exists(path):
        return []
    try:
        entries = graph_module.load_entries(path)
    except ValueError:  # pragma: no cover - defensive
        return []
    return sorted(entry["dataName"] for entry in entries
                  if entry.get("dataName"))


def hardware_templates() -> list[str]:
    return sorted(
        name[:-3] for name in os.listdir(LOC)
        if name.endswith(".en") and name[:-3] not in (PROJECT, TECH)
    )


def render_tsv(items: list[dict]) -> str:
    head = ("kind", "dataName", "displayName", "summary", "description",
            "was", "chars", "source", "flags")
    lines = ["\t".join(head)]
    for item in items:
        lines.append("\t".join(str(item.get(field) or "") for field in head))
    return "\n".join(lines)


def render_md(items: list[dict]) -> str:
    head = "| kind | dataName | displayName | was | chars |"
    lines = [head, "|---|---|---|---|---|"]
    for item in items:
        lines.append(
            f"| {item['kind']} | {item['dataName']} | {item['displayName']} "
            f"| {item['was']} | {item['chars']} |"
        )
    return "\n".join(lines)


def where(text: str) -> int:
    """Every field in the shipped data that still says this."""
    pattern = re.compile(re.escape(text), re.IGNORECASE)
    hits = 0
    for filename in sorted(os.listdir(LOC)):
        if not filename.endswith(".en"):
            continue
        path = os.path.join(LOC, filename)
        for key, value in style_module.load_loc(path).items():
            if pattern.search(key) or pattern.search(value):
                print(f"{filename}: {key}")
                hits += 1
    for filename in sorted(os.listdir(MODS)):
        if not filename.endswith(".json"):
            continue
        path = os.path.join(MODS, filename)
        with open(path, encoding="utf-8", errors="replace") as handle:
            for number, line in enumerate(handle, 1):
                if pattern.search(line):
                    print(f"{filename}:{number}: {line.strip()[:120]}")
                    hits += 1
    print(f"-- {hits} place(s) still mention {text!r}")
    return 0 if hits else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Every name and description in one table, or where a "
                    "string lives.",
    )
    parser.add_argument("--run", action="append", default=None, metavar="ID",
                        help="draft run to read (repeat for a chain, newest "
                             "last); default: every run in reviews/")
    parser.add_argument("--reviews", default=None)
    parser.add_argument("--out", default=None,
                        help="write the table here (default: stdout)")
    parser.add_argument("--md", action="store_true", help="markdown summary")
    parser.add_argument("--grep", default=None,
                        help="only rows matching this regex")
    parser.add_argument("--kind", default=None,
                        help="only this kind (project, tech, drive, gun, ...)")
    parser.add_argument("--where", default=None, metavar="TEXT",
                        help="show every shipped field that still says TEXT")
    args = parser.parse_args(argv)

    if args.where:
        return where(args.where)

    reviews = args.reviews or os.path.join(REPO_ROOT, "reviews")
    if args.run:
        runs = [job_module.Run.open(os.path.join(reviews, path))
                for path in args.run]
    else:
        runs = []
        if os.path.isdir(reviews):
            runs = [
                job_module.Run.open(os.path.join(reviews, name))
                for name in sorted(os.listdir(reviews))
                if os.path.exists(os.path.join(reviews, name, "manifest.json"))
            ]

    context = bundle_module.Context()
    items = rows(context, load_drafts(runs))
    if args.kind:
        items = [i for i in items if i["kind"] == args.kind]
    if args.grep:
        pattern = re.compile(args.grep, re.IGNORECASE)
        items = [
            i for i in items
            if any(pattern.search(str(i.get(field) or "")) for field in
                   ("dataName", "displayName", "summary", "description",
                    "flags"))
        ]
    if args.md:
        print(render_md(items))
    else:
        table = render_tsv(items)
        if args.out:
            path = (args.out if os.path.isabs(args.out)
                    else os.path.join(REPO_ROOT, args.out))
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(table + "\n")
            drafts = sum(1 for item in items if item["source"].startswith(
                "draft"))
            print(f"{len(items)} rows ({drafts} drafted) to {args.out}")
        else:
            print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
