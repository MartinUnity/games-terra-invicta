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

`--map FILE` is the half where the parent is *decided* rather than proposed:
one `<programme> <parent>` pair per line, `#` begins a comment. The subject
rule does not apply — the operator is the authority — but every graph guard
does, and each row reports the cost of the walk before and after. A map may
re-parent one of the 11 grants `weapon_depth` prices by reach; the report says
which, and `tiv analyze-weapon-depth --write` then re-bands that family.

    tiv retarget-prereqs --map data/prereq-parents.txt
    tiv retarget-prereqs --map data/prereq-parents.txt --write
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


def _reaches(start: str, target: str, prereqs_after) -> bool:
    """True if `target` has to be researched to reach `start` as planned.

    `prereqs_after(name)` is the name's prerequisites *as the plan will write
    them*, so a pair of rows that would gate each other is caught even though
    neither edge exists in the data yet.
    """
    seen: set[str] = set()
    stack = [start]
    while stack:
        current = stack.pop()
        for name in prereqs_after(current):
            if name == target:
                return True
            if name not in seen:
                seen.add(name)
                stack.append(name)
    return False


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
        if _reaches(candidate["dataName"], row["dataName"], gates_of):
            skipped.append("%s (would deadlock with %s)"
                           % (row["displayName"], candidate["displayName"]))
            continue
        planned[row["dataName"]] = candidate["dataName"]
        changes.append((row, row["hardware_gates"][0], candidate))
    return changes, skipped


def parse_map(path: str) -> list[tuple[str, str]]:
    """`<programme> <parent>` per line; blank lines and `#` are ignored.

    Written from the `prereq-fit --candidates` table: each row's dataName plus
    the parent chosen for it. A malformed line is a hard stop, because skipping
    one would apply half a decision.
    """
    pairs: list[tuple[str, str]] = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            text = line.split("#", 1)[0].strip()
            if not text:
                continue
            parts = text.split()
            if len(parts) != 2:
                raise SystemExit(
                    "%s line %d: expected '<programme> <parent>', got %r"
                    % (path, number, text))
            pairs.append((parts[0], parts[1]))
    return pairs


def plan_map(rows: dict[str, dict], chosen: list[tuple[str, str]],
             prereqs_of, parents: dict[str, dict]) -> tuple[
        list[tuple[dict, str, dict]], list[str]]:
    """The same edges as `plan`, with the parent taken from the operator.

    `chosen` pairs a programme's dataName with the parent picked for it, so the
    subject rule is not consulted: making the choice is the point of the map.
    The guards that stay are the ones that would corrupt the graph: a parent
    that is not a programme, a row with more than one gate (one edge per
    row), a parent that is already a prerequisite, and a cycle. The rows
    priced by reach *are* let through, because re-tiering those 11 is a
    balance decision that has been made, and `analyze-weapon-depth`
    re-bands the family afterwards.
    """
    changes: list[tuple[dict, str, dict]] = []
    skipped: list[str] = []
    planned: dict[str, tuple[str, str]] = {}

    def prereqs_after(name: str) -> list[str]:
        if name not in planned:
            return list(prereqs_of(name))
        drop, add = planned[name]
        return [add] + [p for p in prereqs_of(name) if p != drop]

    def label(name: str) -> str:
        row = rows.get(name)
        return row["displayName"] if row else name

    for name, parent_name in chosen:
        row = rows.get(name)
        if row is None:
            # `rows` is the part-gated set, so a name that is a programme but
            # is absent here has already been re-pointed: the map is being run
            # twice, which must read as "nothing to do", not as a bad name.
            if parent_name in parents and name in parents:
                skipped.append("%s (no part gate to replace)" % label(name))
            else:
                skipped.append("%s (no such programme in the mod)"
                               % label(name))
            continue
        parent = parents.get(parent_name)
        if parent is None:
            skipped.append("%s (%s is not a programme or tech)"
                           % (row["displayName"], parent_name))
            continue
        if len(row["hardware_gates"]) != 1:
            skipped.append("%s (%s)" % (
                row["displayName"],
                "no part gate" if not row["hardware_gates"]
                else "several gates"))
            continue
        gate = row["hardware_gates"][0]
        if parent_name in prereqs_of(name):
            skipped.append("%s (%s is already a prereq)"
                           % (row["displayName"], parent_name))
            continue
        if _reaches(parent_name, name, prereqs_after):
            skipped.append("%s (would deadlock with %s)"
                           % (row["displayName"], parent["displayName"]))
            continue
        planned[name] = (gate, parent_name)
        changes.append((row, gate, parent))
    return changes, skipped


def walk_cost(name: str, prereqs_after, cost_of) -> int | None:
    """What researching everything up to `name` costs once the plan is applied.

    Printed per row so a decision can be seen and not just read: re-parenting
    changes the length of the walk to a programme, and for the grants
    `weapon_depth` prices by reach that walk is what sets the rung.
    """
    own = cost_of(name)
    if own is None:
        return None
    total = own
    seen: set[str] = set()
    stack = list(prereqs_after(name))
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        total += cost_of(current) or 0
        stack.extend(prereqs_after(current))
    return total


def prereqs_of_node(fit, name: str) -> list[str]:
    """A node's prerequisites as the shipped data has them."""
    node = fit.graph.nodes.get(name)
    return list(node.prereqs) if node else []


def cost_of_node(fit, name: str) -> int | None:
    """A node's own research cost; None when nothing researches it."""
    node = fit.graph.nodes.get(name)
    if node is None or not node.researchable:
        return None
    return node.cost


def parent_table(fit) -> dict[str, dict]:
    """Everything a map may name as a parent: programme or tech, never a part.

    A part is the hardware unlock that #44 exists to remove from this position,
    so a map line naming one is refused at the guard instead of written.
    """
    table: dict[str, dict] = {}
    for name, node in fit.graph.nodes.items():
        if name in fit.hardware:
            continue
        shown = prereq_fit.shown(fit.loc, name)
        if not shown:
            continue
        table[name] = {"dataName": name, "displayName": shown,
                       "kind": node.kind,
                       "cost_to_reach": fit.graph.cost_to_reach(name)}
    return table


def planned_prereqs(changes, fit):
    """A callable: each node's prerequisites once the plan has been written.

    The walk cost is asked of this, not of the shipped graph, because a map can
    re-parent a programme that is itself another row's new parent.
    """
    applied = {row["dataName"]: (gate, parent["dataName"])
               for row, gate, parent in changes}

    def after(name: str) -> list[str]:
        if name not in applied:
            return prereqs_of_node(fit, name)
        drop, add = applied[name]
        return [add] + [p for p in prereqs_of_node(fit, name) if p != drop]

    return after


def report(changes, skipped, args, fit) -> None:
    """Print the plan: the row, its new parent, and what the walk costs."""
    after = planned_prereqs(changes, fit)

    def cost(name: str) -> int | None:
        return cost_of_node(fit, name)

    for row, _gate, parent in changes:
        line = "%-38s %-6s -> %-36s" % (
            row["displayName"], row["cost"], parent["displayName"])
        if args.map:
            line += "  reach %9s -> %9s" % (
                "{:,}".format(row["cost_to_reach"]),
                "{:,}".format(walk_cost(row["dataName"], after, cost)))
        else:
            line += "  (%s)" % ", ".join(parent["subject"])
        print(line)
    if skipped and not args.quiet:
        print()
        header = ("map lines not applied: %d" if args.map
                  else "no same-subject candidate, needs a decision: %d")
        print(header % len(skipped))
        for name in skipped:
            print("    %s" % name)
    tiered = [row for row, _, _ in changes if reach_priced(row["effects"])]
    if args.map and tiered:
        print()
        print("%d of these grants are priced by the walk to them, so the rung "
              "they give moves: run `tiv analyze-weapon-depth --write` after "
              "this" % len(tiered))


def write_changes(changes) -> int:
    """Swap the gates in the template, refusing to save a file that broke."""
    lines = read_lines(PROJECTS)
    applied = 0
    for row, gate, parent in changes:
        if retarget(lines, row["dataName"], gate, parent["dataName"]):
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


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="re-point part-gated programmes at same-subject ones",
    )
    parser.add_argument("--write", action="store_true",
                        help="write the change (default is a dry run)")
    parser.add_argument("--all", action="store_true",
                        help="also the rows whose gate is not dearer")
    parser.add_argument("--map", metavar="FILE",
                        help="parents come from FILE, one '<programme> "
                             "<parent>' pair per line, instead of being "
                             "proposed by the subject rule")
    parser.add_argument("--quiet", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    fit = prereq_fit.Fit()
    rows = fit.rows()
    if args.map:
        by_name = {row["dataName"]: row for row in rows}
        changes, skipped = plan_map(
            by_name, parse_map(args.map),
            lambda name: prereqs_of_node(fit, name), parent_table(fit))
    else:
        wanted = rows if args.all else [row for row in rows
                                        if row["deep_gate"]]
        changes, skipped = plan(wanted, fit.candidates,
                                lambda name: prereqs_of_node(fit, name))
    report(changes, skipped, args, fit)
    if not args.write:
        print()
        print("dry run: %d change(s) would be written, nothing written"
              % len(changes))
        return 0
    return write_changes(changes)


if __name__ == "__main__":
    sys.exit(main())
