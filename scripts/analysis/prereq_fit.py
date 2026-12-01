#!/usr/bin/env python3
"""Which programmes are gated by a *part*, and is the gate worth its cost?

The author's example, after reading it in game: "Citizen's Ascent" gives
+10% welfare and its only prerequisite is *Pebble Drive*, so a player is told
that a drive is the sole requirement for a social programme. The cause is the
old generator: it picked a prerequisite by price, and a part-unlocking
project at a similar cost was the nearest thing to hand.

So the question is not "is the category the same" (Pebble Drive is
SpaceScience and so is Citizen's Ascent — categories agree) but **"is the
gate a part?"**: a project whose job is to unlock hardware is a strange
parent for a programme that unlocks nothing.

The base game is the band, as everywhere else here: of its 263 projects that
grant effects and have prerequisites, **4 (2%)** are gated only by a part,
and only 8% have a part as a prerequisite at all. The mod does it to 42%.

    tiv prereq-fit                 the report
    tiv prereq-fit --deep          only the gates dearer than the programme
    tiv prereq-fit --candidates    per open row, the programmes it could hang
                                   off instead (--top N per row)
    tiv prereq-fit --json          machine-readable

**The report says which gates are wrong, not which gate is right.** Two
mechanical attempts were measured and thrown away rather than shipped: picking
the *dearer* same-category tech produced "Titanic Spacecraft" as the parent of
a metals-extraction programme, and the *cheapest* produced "Twinspire Hulls"
as the parent of every materials programme. Cost and category are too
coarse to choose a parent; that needs the subject, which is what the effect
class column is for and what backlog #43 has to supply.

`--candidates` is the honest half of a proposal: per open row it lists the
programmes that grant the same effect *class* and cost less to reach, ranked
so a candidate on the same programme line comes first. It narrows the choice
to something a maintainer can settle in one sitting -- 30 of the 33 deep rows
have a same-class candidate and 32 have one at the coarse-family width -- and
it does not choose.

Report only: nothing is written and the exit code does not judge. Re-pointing a
prerequisite changes what a player must research, so it is a deliberate edit.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import graph as graph_module  # noqa: E402

# A hardware gate is a project some part points at, in the mod or the base
# game.

COARSE = (
    ("mining", re.compile(r"Mining|Harvest|Extraction", re.IGNORECASE)),
    ("priority", re.compile(r"Priority", re.IGNORECASE)),
    ("research", re.compile(r"Research|Knowledge", re.IGNORECASE)),
    ("military", re.compile(r"Army|Military|War", re.IGNORECASE)),
    ("space", re.compile(r"Space|Orbit|Hab|Celestial", re.IGNORECASE)),
)


def effect_class(effect: str) -> str:
    """`Effect_MiningWaterBonus_lvl4` -> `MiningWaterBonus`.

    The trailing level and digits are the rung, not the class: two grants of
    one class at different rungs are still the same kind of programme.
    """
    name = re.sub(r"^Effect_", "", effect or "")
    name = re.sub(r"_(lvl|L|T|Mk)?\d+$", "", name)
    name = re.sub(r"\d+$", "", name)
    return name or effect


def coarse_class(effect: str) -> str:
    """The family a class belongs to, when no exact class neighbour exists."""
    name = effect_class(effect)
    if "Ship" in name or "Damage" in name:
        return "weapons"
    for label, pattern in COARSE:
        if pattern.search(name):
            return label
    return name.lower()


def shown(context_loc: dict, name: str) -> str:
    return context_loc.get("TIProjectTemplate.displayName." + name, name)


def load_loc() -> dict:
    out = {}
    path = os.path.join(REPO, "Mods", "Localization", "en",
                        "TIProjectTemplate.en")
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if "=" in line:
                key, value = line.rstrip("\n").split("=", 1)
                out[key] = value
    return out


class Fit:
    """The rows, and the candidate list a replacement is drawn from."""

    def __init__(self, graph=None, loc=None) -> None:
        self.graph = graph or graph_module.Graph()
        self.loc = load_loc() if loc is None else loc
        self.hardware = {name for name, parts in self.graph.links.items()
                         if parts}
        self.programmes = [
            node for node in self.graph.nodes.values()
            if node.source == "mod" and node.kind == "project"
            and node.effects and node.prereqs
            and node.data_name not in self.hardware
        ]

    # -- the rule ------------------------------------------------------
    def verdict(self, node) -> dict | None:
        gates = [p for p in node.prereqs if p in self.hardware]
        if not gates:
            return None
        own = self.graph.cost_to_reach(node.data_name)
        deepest = None
        for gate in gates:
            gate_node = self.graph.nodes.get(gate)
            cost = (gate_node.cost if gate_node and gate_node.cost else 0)
            if deepest is None or cost > deepest[1]:
                deepest = (gate, cost)
        # "Deep" is not about the gate being expensive in absolute terms; it is
        # about paying more to open the door than for what is behind it. The
        # walk's own cost_to_reach cannot answer that -- it always includes the
        # gate -- so compare the gate's own price with the programme's.
        deep = bool(node.cost and deepest and deepest[1] > node.cost)
        share = None
        if own and deepest and deepest[1] is not None:
            share = round(deepest[1] / own, 2) if own else None
        return {
            "dataName": node.data_name,
            "displayName": shown(self.loc, node.data_name),
            "category": node.category,
            "cost": node.cost,
            "cost_to_reach": own,
            "effects": node.effects,
            "hardware_gates": gates,
            "hardware_only": len(gates) == len(node.prereqs),
            "worst_gate": {"dataName": deepest[0], "cost": deepest[1],
                           "share_of_walk": share},
            "deep_gate": deep,
        }

    def rows(self) -> list[dict]:
        out = [row for row in (self.verdict(node) for node in self.programmes)
               if row]
        out.sort(key=lambda row: (not row["deep_gate"],
                                  -(row["worst_gate"]["cost"] or 0)))
        return out

    def candidates(self, row: dict) -> list[dict]:
        """Programme or tech parents that share this programme's subject.

        Cost and category were measured and cannot choose a parent (notes row
        103); a shared subject can. This is a *proposal*, ranked by how many
        subject words the candidate's display name carries and then by being
        the dearest affordable one, so the caller still decides.
        """
        wanted = set()
        for effect in row["effects"]:
            wanted |= subjects(effect)
        blocked = set(self.graph.ancestors(row["dataName"])) | {
            row["dataName"]}
        out = []
        for node in self.graph.nodes.values():
            if node.data_name in blocked or node.data_name in self.hardware:
                continue
            shown = self.loc.get(
                "TIProjectTemplate.displayName." + node.data_name
            ) or self.loc.get(
                "TITechTemplate.displayName." + node.data_name)
            if not shown:
                continue
            words = {stem(word) for word in shown.split()}
            shared = {stem(word) for word in wanted} & words
            if not shared:
                continue
            cost = self.graph.cost_to_reach(node.data_name) or 0
            if not cost or cost > (row["cost_to_reach"] or 0):
                continue
            if row["dataName"] in self.graph.ancestors(node.data_name):
                continue                    # would close a loop
            out.append({
                "dataName": node.data_name,
                "displayName": shown,
                "kind": node.kind,
                "cost_to_reach": cost,
                "subject": sorted(shared),
                "words": sorted(words),
                # A candidate that adds a subject the row does not have is a
                # different programme line: "Cascade Extraction: Noble Metals"
                # is not a parent for "Cascade Extraction Metals".
                "extra": sorted((words & CONTRAST) - wanted),
            })
        out.sort(key=lambda hit: (len(hit["extra"]), -len(hit["subject"]),
                                  -hit["cost_to_reach"]))
        return out

    def _display(self, name: str) -> str | None:
        """What the player reads, from either template's localization."""
        return (self.loc.get("TIProjectTemplate.displayName." + name)
                or self.loc.get("TITechTemplate.displayName." + name))

    def class_candidates(self, row: dict, width: str = "class") -> list[dict]:
        """Programmes granting the same *kind* of effect as this one, priced
        below it.

        `candidates()` needs the subject in the display name, and that is the
        only rule that has ever chosen a gate correctly. It finds nothing for a
        name that is thematic rather than literal: *Star's Bounty* grants an
        environment priority and shares no word with anything that could be its
        parent. This widens the search to the effect class
        (`EnvironmentPriority`), and with `width="coarse"` to the class family
        (`priority`). Measured on the 33 open rows: 30 have an exact-class
        neighbour, 32 have one at the coarse width, 1 has nothing.

        Ranking is not a choice: exact class before coarse family, a name that
        shares a subject word before one that does not, then the dearest
        affordable candidate, because the next rung up is the natural parent.
        Price only decides what is affordable -- choosing a parent by price is
        what created these rows (notes row 103).
        """
        wanted = {effect_class(effect) for effect in row["effects"]}
        wanted_coarse = {coarse_class(effect) for effect in row["effects"]}
        wanted_words = set()
        for effect in row["effects"]:
            wanted_words |= subjects(effect)
        blocked = set(self.graph.ancestors(row["dataName"])) | {
            row["dataName"]}
        own = row["cost_to_reach"] or 0
        out = []
        for node in self.graph.nodes.values():
            if node.data_name in blocked or node.data_name in self.hardware:
                continue
            if not node.effects:
                continue
            classes = {effect_class(effect) for effect in node.effects}
            match = "class" if classes & wanted else None
            if match is None and width == "coarse":
                coarse = {coarse_class(e) for e in node.effects}
                match = "coarse" if coarse & wanted_coarse else None
            if match is None:
                continue
            name = self._display(node.data_name)
            if not name:
                continue
            cost = self.graph.cost_to_reach(node.data_name) or 0
            if not cost or cost > own:
                continue                    # not affordable
            # No cycle guard of its own, unlike `candidates()`: a
            # descendant's reach sums this row's with it, so it is always
            # dearer than the row and the filter above already refuses it.
            words = {stem(word) for word in name.split()}
            shared = {stem(word) for word in wanted_words} & words
            out.append({
                "dataName": node.data_name,
                "displayName": name,
                "kind": node.kind,
                "source": node.source,
                "cost_to_reach": cost,
                "match": match,
                "subject": sorted(shared),
                # A candidate carrying a subject this row does not have is a
                # different programme line, the same guard `candidates()` uses.
                "extra": sorted((words & CONTRAST) - wanted_words),
            })
        out.sort(key=lambda hit: (hit["match"] != "class",
                                  -len(hit["subject"]),
                                  -hit["cost_to_reach"]))
        return out

    def shortlist(self, row: dict, top: int = 4) -> list[dict]:
        """The exact-class candidates, falling back to the coarse family."""
        hits = self.class_candidates(row, width="class")
        if not hits:
            hits = self.class_candidates(row, width="coarse")
        return hits[:top]


def base_rate(graph=None) -> tuple[int, int]:  # noqa: D401 - pair of counts
    """The base game's own rate for the same rule, as the band to measure."""
    fit_nodes = graph or graph_module.Graph()
    hardware = {name for name, parts in fit_nodes.links.items() if parts}
    total = only = 0
    for node in fit_nodes.nodes.values():
        if node.source != "base" or node.kind != "project":
            continue
        if not node.effects or not node.prereqs:
            continue
        total += 1
        if all(p in hardware for p in node.prereqs):
            only += 1
    return only, total


# Words that say nothing about a subject: every programme is a bonus, every
# grant is a level. Everything else in an effect class is a subject a candidate
# parent can share ("metals", "laser", "oppression", "control point").
GENERIC = frozenset({"bonus", "priority", "level", "effect", "global", "extra",
                     "freebies", "boost", "programme", "project"})

# Words that name a *different* line inside one subject, so a candidate
# carrying one of them is not interchangeable with the row: noble-metal
# extraction is not plain-metal extraction, and water is not volatiles.
CONTRAST = frozenset({
    "water", "volatiles", "metals", "fissiles", "noble", "mining", "orefield",
    "laser", "magnetic", "missile", "particle", "plasma", "rail"})


def stem(word: str) -> str:
    """`fissiles` and `fissile` are one subject; plurals are noise."""
    word = word.lower().strip(",.:;")
    return word[:-1] if word.endswith("s") and len(word) > 4 else word


def subjects(effect: str) -> set[str]:
    """The subject of one grant: `Effect_MiningWaterBonus_lvl4` -> mining."""
    words = (re.findall(r"[A-Z][a-z]+", effect_class(effect))
             or [effect])
    return {word.lower() for word in words} - GENERIC


def render(rows: list[dict], fit: Fit) -> str:
    lines = []
    for row in rows:
        flag = "deep" if row["deep_gate"] else "part"
        subject = effect_class(row["effects"][0]).replace("Bonus", "")
        lines.append("%-34s %-18s %-16s cost %-7s %s <- %s%s" % (
            row["displayName"], subject[:18], row["category"], row["cost"],
            flag,
            ", ".join(shown(fit.loc, gate) for gate in row["hardware_gates"]),
            "  [only prereq]" if row["hardware_only"] else ""))
    return "\n".join(lines)


def render_candidates(rows: list[dict], fit: Fit, top: int = 4) -> str:
    """One block per open row: what it grants, and what it could hang off."""
    lines = []
    for row in rows:
        klass = effect_class(row["effects"][0])
        lines.append("%s\n    grants %-28s own reach %-9s current gate: %s" % (
            row["displayName"], klass, row["cost_to_reach"],
            ", ".join(shown(fit.loc, gate)
                      for gate in row["hardware_gates"])))
        hits = fit.shortlist(row, top=top)
        if not hits:
            lines.append("    (nothing at either width -- this row needs new "
                         "content or an explicit decision to leave it)")
            continue
        for hit in hits:
            marks = []
            if hit["match"] == "coarse":
                marks.append("~coarse class")
            if hit["subject"]:
                marks.append("shares " + ",".join(hit["subject"]))
            if hit["extra"]:
                marks.append("foreign " + ",".join(hit["extra"]))
            if hit["source"] != "mod":
                marks.append("base game")
            lines.append("    %-36s %-6s reach %-9s %s" % (
                hit["displayName"], hit["kind"], hit["cost_to_reach"],
                "  ".join(marks)))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="programmes gated by a part rather than by a programme",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--deep", action="store_true",
                        help="only rows whose gate costs more than they do")
    parser.add_argument("--candidates", action="store_true",
                        help="for each row, the programmes it could hang off "
                             "instead: same effect class, priced below it")
    parser.add_argument("--top", type=int, default=4,
                        help="candidates per row with --candidates")
    args = parser.parse_args(argv)

    fit = Fit()
    rows = fit.rows()
    if args.deep:
        rows = [row for row in rows if row["deep_gate"]]
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0

    if args.candidates:
        print(render_candidates(rows, fit, top=args.top))
        exact = sum(1 for row in rows
                    if fit.class_candidates(row, width="class"))
        dead = sum(1 for row in rows
                   if not fit.class_candidates(row, width="coarse"))
        print("\n%d rows: %d have a same-class candidate, %d only a "
              "coarse-class one, %d have nothing at either width"
              % (len(rows), exact, len(rows) - exact - dead, dead))
        print("these are proposals: the class says the kind of programme, "
              "the pick stays a human call. Nothing is written.")
        return 0

    if rows:
        print(render(rows, fit))
        print()

    base_only, base_total = base_rate()
    hardware_only = sum(1 for row in rows if row["hardware_only"])
    print("programmes with a part as a prerequisite: %d of %d mod programmes"
          % (len(rows), len(fit.programmes)))
    print("  gated by parts only:      %d" % hardware_only)
    print("  the gate costs more than the programme: %d"
          % sum(1 for row in rows if row["deep_gate"]))
    if base_total:
        print("base game, same rule: %d of %d programmes (%.0f%%)"
              % (base_only, base_total, 100 * base_only / base_total))
    print("report only: nothing is written and the exit code does not judge.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
