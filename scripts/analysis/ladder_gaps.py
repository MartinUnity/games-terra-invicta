#!/usr/bin/env python3
"""Find numbered families whose rungs do not start at one.

The author's probe: *"could we add a probe/test to see if we have items that
suddenly start with something higher than Mk1?"* — `Project_AquaticWealth_Mk4`
is the example. A lone "Mk4" tells a player there are three earlier rungs they
can research first, and there are none, so the name is a promise the tree does
not keep. The same check catches the other half: a family with a hole in it
(Mk1, Mk2, Mk4) and two entries claiming one rung.

What counts as a family
    A stem plus a mark. `Aquatic Wealth Mk4` and `Aquatic Wealth Mk1` share the
    stem "aquatic wealth". Four spellings are recognised because the tree uses
    four: `Mk4` / `Mk. 4`, a trailing Roman numeral, and the words the
    mission-control family uses (`- Basic` … `- Master`). Every other name is
    unmarked and belongs to no family: an unmarked first rung is the base
    game's own convention, so "no mark" is not rung 1 here.

Where the names come from
    Display names, mod **and base game**, because the player sees the merged
    tree: an `Mk3` of ours sitting beside a base-game `Mk1`/`Mk2` is a real
    family and must not be reported.

    ./scripts/tiv.py rungs                  the offenders
    ./scripts/tiv.py rungs --json           machine-readable
    ./scripts/tiv.py rungs --baseline PATH  mark the ones that were not there
                                            last time as NEW
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODS = os.path.join(REPO, "Mods", "Localization", "en")
BASE = os.path.join(REPO, "Game-ModsDir-Localization")

TEMPLATES = ("TIProjectTemplate", "TITechTemplate")

# The four spellings, longest-match first. A mark is only a mark at the end.
MARK = re.compile(
    r"^(?P<stem>.*?)\s*"
    r"(?:[-–]?\s*(?:Mk\.?)\s*(?P<mk>\d+)"
    r"|[-–]\s*(?P<word>Basic|Intermediate|Advanced|Expert|Master)"
    r"|\s+(?P<roman>I{1,3}|IV|V|VI{0,3}|IX|X))"
    r"\s*$",
    re.IGNORECASE,
)

WORDS = {"basic": 1, "intermediate": 2, "advanced": 3, "expert": 4,
         "master": 5}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7,
         "VIII": 8, "IX": 9, "X": 10}


def split(name: str) -> tuple[str, int] | None:
    """`"Aquatic Wealth Mk4"` -> `("aquatic wealth", 4)`; None if unmarked."""
    match = MARK.match(name or "")
    if not match:
        return None
    stem = match.group("stem").strip()
    if not stem:
        return None
    if match.group("mk"):
        rung = int(match.group("mk"))
    elif match.group("word"):
        rung = WORDS[match.group("word").lower()]
    else:
        rung = ROMAN[match.group("roman").upper()]
    # Punctuation is not part of a stem: the mod ships "Cascade Extraction
    # Metals Mk1" beside "Cascade Extraction: Metals Mk2", which are one
    # family written by two passes. Folding the colon is what turns them into
    # a ladder with a hole instead of two ladders with none.
    flat = re.sub(r"[^a-z0-9 ]+", "", stem.lower())
    return re.sub(r"\s+", " ", flat).strip(), rung


def display_names(directory: str, template: str) -> dict[str, str]:
    """`{dataName: shown}` for one template's `.en` file, if it is there."""
    path = os.path.join(directory, template + ".en")
    out: dict[str, str] = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.startswith(template + ".displayName."):
                continue
            if "=" not in line:
                continue
            key, value = line.rstrip("\n").split("=", 1)
            out[key.split(".", 2)[2]] = value
    return out


def families() -> dict[str, dict[int, list[tuple[str, str]]]]:
    """`{stem: {rung: [(origin, template, dataName, shown)]}}`, mod + base."""
    out: dict[str, dict[int, list[tuple[str, str, str, str]]]] = {}
    for template in TEMPLATES:
        for directory, origin in ((MODS, "mod"), (BASE, "base")):
            for name, shown in display_names(directory, template).items():
                parsed = split(shown)
                if parsed is None:
                    continue
                stem, rung = parsed
                out.setdefault(stem, {}).setdefault(rung, []).append(
                    (origin, template, name, shown))
    return out


def rows() -> list[dict]:
    """One row per family that starts above 1, skips a rung, or doubles one."""
    problems = []
    for stem, rungs in sorted(families().items()):
        marked = sorted(rungs)
        reasons = []
        if marked and marked[0] > 1:
            reasons.append("starts at %d" % marked[0])
        missing = [rung for rung in range(1, marked[-1] + 1)
                   if rung not in rungs]
        if missing:
            reasons.append("missing %s" % ", ".join(str(m) for m in missing))
        # A technology and the project that unlocks it share a name on
        # purpose (three Quantum Cascade Drive pairs ship that way), so one
        # rung claimed twice is only a defect inside a single template.
        doubled = [rung for rung, entries in rungs.items()
                   if len({entry[1] for entry in entries}) < len(entries)]
        if doubled:
            reasons.append("doubled %s" % ", ".join(str(d) for d in doubled))
        if not reasons:
            continue
        mod_entries = [entry for entries in rungs.values() for entry in entries
                       if entry[0] == "mod"]
        problems.append({
            "stem": stem,
            "rungs": marked,
            "problem": "; ".join(reasons),
            "only_in_mod": bool(mod_entries) and not any(
                entry[0] == "base" for entries in rungs.values()
                for entry in entries),
            "entries": [
                {"dataName": name, "displayName": shown, "template": template,
                 "origin": origin, "rung": rung}
                for rung, entries in sorted(rungs.items())
                for origin, template, name, shown in sorted(entries)
            ],
        })
    return problems


def baseline_of(path: str) -> set[str]:
    try:
        with open(path, encoding="utf-8") as handle:
            return set(json.load(handle))
    except (FileNotFoundError, ValueError):
        return set()


def render(problems: list[dict], baseline: set[str] | None) -> str:
    lines = []
    for row in problems:
        tag = ""
        if baseline is not None and row["stem"] not in baseline:
            tag = "  NEW"
        lines.append("%-40s %-22s %s%s" % (
            row["stem"], row["problem"],
            "mod only" if row["only_in_mod"] else "mod + base", tag))
        for entry in row["entries"]:
            lines.append("    %-10s Mk%-2d %-46s %s" % (
                entry["origin"], entry["rung"], entry["dataName"],
                entry["displayName"]))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="numbered families whose rungs do not start at one",
    )
    parser.add_argument("--json", action="store_true", help="machine output")
    parser.add_argument("--baseline", default=None,
                        help="mark stems that are not in this recorded list "
                             "as NEW (a plain JSON list of stems)")
    parser.add_argument("--record", default=None,
                        help="write today's stems here as a baseline")
    args = parser.parse_args(argv)

    problems = rows()
    if args.record:
        with open(args.record, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(sorted(row["stem"] for row in problems), handle,
                      indent=2)
            handle.write("\n")
        print("recorded %d stems in %s" % (len(problems), args.record))
        return 0
    if args.json:
        print(json.dumps(problems, indent=2))
        return 0

    baseline = baseline_of(args.baseline) if args.baseline else None
    if problems:
        print(render(problems, baseline))
        print()
    new = [row for row in problems
           if baseline is not None and row["stem"] not in baseline]
    print("families whose rungs do not start at one: %d "
          "(%d mod only, %d also in the base game)"
          % (len(problems), sum(1 for row in problems if row["only_in_mod"]),
             sum(1 for row in problems if not row["only_in_mod"])))
    if baseline is not None:
        print("new since the baseline: %d" % len(new))
    print("report only: nothing is written and the exit code does not judge.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
