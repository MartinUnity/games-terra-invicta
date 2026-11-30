#!/usr/bin/env python3
"""Point a programme's prerequisite at a programme of the same subject.

Backlog #44, option A: the 106 programmes whose gate is a *part* and costs more
than the programme does (`tiv prereq-fit --deep`). The gate is replaced by the
programme or tech that shares the entry's subject — measured, not guessed:
`prereq_fit.Fit.candidates` ranks same-subject entries and only a candidate
that carries **every** substantive word of the grant is accepted here, so a
noble-metal programme never inherits a plain-metal parent.

What it refuses to do: invent a parent for an entry with no same-subject
candidate (31 of the 106 today — those need a decision, and the report names
them), and touch a non-deep row. Re-pointing a gate changes what a player must
research, so the default is a dry run.

    tiv retarget-prereqs                what it would change
    tiv retarget-prereqs --write        do it
    tiv retarget-prereqs --write --all  every part-gated programme it can match
"""

from __future__ import annotations

import argparse
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for _extra in (os.path.join(REPO, "scripts", "analysis"),):
    if _extra not in sys.path:
        sys.path.insert(0, _extra)

import prereq_fit  # noqa: E402
from weapon_depth import FAMILIES  # noqa: E402

PROJECTS = os.path.join(REPO, "Mods", "TIProjectTemplate.json")

# The words that carry a subject. Everything else in an effect class is
# bookkeeping ("cascade", "extraction", "space" name a line, not a subject),
# and requiring those would leave no candidate at all.
SUBSTANTIVE = prereq_fit.CONTRAST | {
    "economy", "welfare", "unity", "knowledge", "government", "environment",
    "oppression", "military", "army", "control", "point", "research",
    "efficiency", "market", "salvage",
}


# The four weapon-damage families are *priced by reach*: `weapon_depth.py`
# derives the rung a programme grants from its cost-to-reach, so moving one of
# these gates would silently re-tier the ladder (measured: 11 rows re-tiered 9
# effects, and the family stacks moved by up to 4%). A grant priced by its own
# price cannot be re-pointed as a topology fix; those rows are decisions.
REACH_PRICED = FAMILIES


def reach_priced(effects) -> str | None:
    """The family a row's grant is priced by, if any."""
    for effect in effects:
        for family in REACH_PRICED:
            if family in effect:
                return family
    return None


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines()


def write_lines(path: str, lines: list[str]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def block_span(lines: list[str], name: str) -> tuple[int, int] | None:
    """The line span of one entry in the template, from `{` to the next `{`."""
    starts = []
    for index, line in enumerate(lines):
        if '"dataName": "%s"' % name in line:
            start = index
            while start > 0 and not lines[start - 1].rstrip().endswith("{"):
                start -= 1
            starts.append((start, name, index))
    for position, (start, found, index) in enumerate(starts):
        if found != name:
            continue
        end = len(lines)
        for other_start, _, _ in starts[position + 1:]:
            end = other_start
            break
        return start, end
    return None


def retarget(lines: list[str], name: str, old: str, new: str) -> bool:
    """Swap one prerequisite inside one entry; True when the line was found."""
    span = block_span(lines, name)
    if span is None:
        return False
    for index in range(span[0], span[1]):
        stripped = lines[index].strip()
        if stripped not in ('"%s",' % old, '"%s"' % old):
            continue
        indent = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
        comma = "," if stripped.endswith(",") else ""
        lines[index] = '%s"%s"%s' % (indent, new, comma)
        return True
    return False


def choose(row: dict, candidates: list[dict]) -> dict | None:
    """The single candidate this tool is willing to pick, or None.

    The *specific* subject has to be shared: "Nuclear Fuel Harvest" grants a
    fissile bonus, so a fissile parent is right and "mining" — which half the
    mod says — is not. "mining" only carries a row that names nothing more
    specific.
    """
    wanted = {prereq_fit.stem(word) for word in
              set().union(*(prereq_fit.subjects(e) for e in row["effects"]))}
    specific = wanted & {prereq_fit.stem(w) for w in prereq_fit.CONTRAST} - {
        "mining"}
    required = specific or (wanted & {prereq_fit.stem(w)
                                      for w in SUBSTANTIVE})
    if not required:
        return None
    for candidate in candidates:
        words = set(candidate["words"])
        if required <= words and not (
            words & {prereq_fit.stem(w) for w in prereq_fit.CONTRAST}
            - wanted - {"mining"}
        ):
            return candidate
    return None


def plan(rows: list[dict], candidates_of, prereqs_of) -> tuple[
        list[tuple[dict, str, dict]], list[str]]:
    """Decide every change before any is written.

    Pure on purpose: the one part of this tool that can produce an unplayable
    graph is the *set* of edges it plans, and a set is what a test can hand in
    as literals. `candidates_of(row)` gives the ranked parents a row may pick
    from, `prereqs_of(name)` its prereqs today; the plan's own decisions are
    layered on top so a later row sees the edge an earlier row just created.
    """
    changes: list[tuple[dict, str, dict]] = []
    skipped: list[str] = []
    planned: dict[str, str] = {}

    def gates_of(name: str) -> list[str]:
        """The entry's prereqs as they will be once the plan is written."""
        if name in planned:
            return [planned[name]]
        return list(prereqs_of(name))

    def reaches(start: str, target: str, seen: set[str]) -> bool:
        for name in gates_of(start):
            if name == target:
                return True
            if name in seen:
                continue
            seen.add(name)
            if reaches(name, target, seen):
                return True
        return False

    for row in rows:
        family = reach_priced(row["effects"])
        if family is not None:
            skipped.append("%s (price follows reach: %s)"
                           % (row["displayName"], family))
            continue
        candidate = choose(row, candidates_of(row))
        if candidate is None:
            skipped.append(row["displayName"])
            continue
        if len(row["hardware_gates"]) != 1:
            skipped.append("%s (several gates)" % row["displayName"])
            continue
        # Two rows can each be the other's best subject match -- "Heuristic
        # Volatile Optimization Mk1" and "Cascade Extraction: Volatiles Mk1"
        # name the same subject from opposite directions. Writing both makes a
        # deadlock, so the second one is skipped as a decision.
        if reaches(candidate["dataName"], row["dataName"], set()):
            skipped.append("%s (would deadlock with %s)"
                           % (row["displayName"], candidate["displayName"]))
            continue
        planned[row["dataName"]] = candidate["dataName"]
        changes.append((row, row["hardware_gates"][0], candidate))
    return changes, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="re-point part-gated programmes at same-subject ones",
    )
    parser.add_argument("--write", action="store_true",
                        help="write the change (default is a dry run)")
    parser.add_argument("--all", action="store_true",
                        help="also the rows whose gate is not dearer")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    fit = prereq_fit.Fit()
    rows = fit.rows() if args.all else [row for row in fit.rows()
                                        if row["deep_gate"]]

    def prereqs_of(name: str) -> list[str]:
        node = fit.graph.nodes.get(name)
        return list(node.prereqs) if node else []

    changes, skipped = plan(rows, fit.candidates, prereqs_of)

    for row, gate, candidate in changes:
        print("%-34s %-6s -> %-34s  (%s)" % (
            row["displayName"], row["cost"],
            candidate["displayName"], ", ".join(candidate["subject"])))
    if skipped and not args.quiet:
        print()
        print("no same-subject candidate, needs a decision: %d" % len(skipped))
        for name in skipped:
            print("    %s" % name)

    if not args.write:
        print()
        print("dry run: %d change(s) would be written, nothing written"
              % len(changes))
        return 0

    lines = read_lines(PROJECTS)
    applied = 0
    for row, gate, candidate in changes:
        if retarget(lines, row["dataName"], gate, candidate["dataName"]):
            applied += 1
        else:
            print("could not find the gate line for %s" % row["dataName"])
    text = "\n".join(lines) + "\n"
    try:
        json.loads(text)
    except ValueError as exc:
        raise SystemExit(
            "refusing to write: the edit broke the JSON (%s)" % exc)
    write_lines(PROJECTS, lines)
    print("wrote %d gate(s) in %s"
          % (applied, os.path.relpath(PROJECTS, REPO)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
