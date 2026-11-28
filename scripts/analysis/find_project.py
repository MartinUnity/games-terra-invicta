#!/usr/bin/env python3
"""Find a project by anything you might know about it.

The trap this exists for: the game shows `TIProjectTemplate.displayName.*`
from the `.en` files, **not** the `friendlyName` field in the JSON. The two
disagree on 81 of the 1139 mod projects (notes row 38), so searching the game
for the name you read in the data can find nothing at all —
`Project_HidingInPlainSight_Beginner` is "Mission Control Usage Masked - Basic"
in game.

    ./scripts/tiv.py find hiding            # matches dataName, friendlyName
    ./scripts/tiv.py find "masked"          # ... and the in-game display name
    ./scripts/tiv.py find SpacTugs --json   # close-enough dataName match

Read-only. Searches the merged table (base game + mod overrides), so a partial
override resolves to the name the game will actually show.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODS = os.path.join(REPO_ROOT, "Mods")
BASE = os.path.join(REPO_ROOT, "Game-ModsDir")
LOC_DIRS = [
    os.path.join(REPO_ROOT, "Game-ModsDir-Localization"),
    os.path.join(MODS, "Localization", "en"),
]


def load_json(path: str):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def load_loc() -> dict[str, str]:
    """Base-game localization first, then the mod's, so the mod wins."""
    out: dict[str, str] = {}
    for directory in LOC_DIRS:
        path = os.path.join(directory, "TIProjectTemplate.en")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8-sig", errors="replace") as handle:
            for line in handle:
                if "=" in line and not line.lstrip().startswith("#"):
                    key, _, value = line.partition("=")
                    out[key.strip()] = value.strip()
    return out


def merged_projects() -> dict[str, dict]:
    """Base projects, then the mod's partial overrides layered on top."""
    out: dict[str, dict] = {}
    for directory, origin in ((BASE, "base"), (MODS, "mod")):
        path = os.path.join(directory, "TIProjectTemplate.json")
        if not os.path.exists(path):
            continue
        for entry in load_json(path):
            name = entry.get("dataName")
            if not name:
                continue
            record = out.setdefault(name, {})
            record.update(entry)
            record.setdefault("_origin", origin)
            if origin == "mod":
                record["_origin"] = "mod"
    return out


def describe(name: str, entry: dict, loc: dict[str, str]) -> dict:
    display = loc.get(f"TIProjectTemplate.displayName.{name}") or ""
    summary = loc.get(f"TIProjectTemplate.summary.{name}") or ""
    return {
        "dataName": name,
        "in_game_name": display or "(no displayName — inherits from base)",
        "friendlyName": entry.get("friendlyName") or "",
        "summary": summary,
        "origin": entry.get("_origin", "?"),
        "techCategory": entry.get("techCategory"),
        "researchCost": entry.get("researchCost"),
        "prereqs": entry.get("prereqs") or [],
        "effects": entry.get("effects") or [],
        "name_mismatch": bool(
            display
            and entry.get("friendlyName")
            and display.strip().casefold()
            != entry["friendlyName"].strip().casefold()
        ),
    }


def haystacks(record: dict) -> list[str]:
    return [
        record["dataName"].casefold(),
        record["friendlyName"].casefold(),
        record["in_game_name"].casefold(),
    ]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pattern", help="substring or near-miss to search for")
    parser.add_argument(
        "--json", action="store_true", help="emit JSON instead of a table"
    )
    parser.add_argument(
        "--limit", type=int, default=15, help="maximum matches to show"
    )
    args = parser.parse_args(argv)

    if not os.path.isdir(MODS):
        print(f"no Mods/ directory at {MODS}", file=sys.stderr)
        return 2

    projects = merged_projects()
    loc = load_loc()
    needle = args.pattern.casefold()

    matches = []
    for name in sorted(projects):
        record = describe(name, projects[name], loc)
        if any(needle in field for field in haystacks(record)):
            matches.append(record)

    if not matches:
        # Nothing literal: offer the closest dataNames rather than a blank.
        close = difflib.get_close_matches(
            args.pattern, list(projects), n=args.limit, cutoff=0.5
        )
        print(f"No project matches {args.pattern!r}.", file=sys.stderr)
        if close:
            print("Closest dataNames:", file=sys.stderr)
            for name in close:
                record = describe(name, projects[name], loc)
                print(
                    f"  {name}  ->  in game: {record['in_game_name']}",
                    file=sys.stderr,
                )
        return 1

    if args.json:
        print(json.dumps(matches[: args.limit], indent=2))
        return 0

    print(f"{len(matches)} match(es) for {args.pattern!r}")
    if len(matches) > args.limit:
        print(f"(showing the first {args.limit}; --limit to see more)")
    for record in matches[: args.limit]:
        flag = "  [name mismatch]" if record["name_mismatch"] else ""
        print(f"\n  in game : {record['in_game_name']}{flag}")
        print(f"  data    : {record['dataName']}  ({record['origin']})")
        if record["friendlyName"]:
            print(f"  friendly: {record['friendlyName']}")
        category = record["techCategory"]
        cost = record["researchCost"]
        prereqs = ", ".join(record["prereqs"]) or "none"
        print(f"  category: {category}  cost: {cost}")
        print(f"  prereqs : {prereqs}")
        if record["effects"]:
            print(f"  effects : {', '.join(record['effects'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
