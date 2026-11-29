#!/usr/bin/env python3
"""The merged tech/project graph: depth, unlocks, cost-to-reach, peers.

Phase A1 (and B1) of `docs/CONTENT_PLAN.md`. Everything here exists because
three measured facts make the naive version wrong:

* **Tier is not a field.** Over `Mods/` alone, 968 of 1164 nodes look like
  depth 1 because their prereqs are base-game nodes. The graph therefore
  merges `Game-ModsDir/` with `Mods/`, the same way the engine does (notes
  row 24), and reports `base_available` so a run without the game installed
  is honest rather than silently flattened.
* **Unlocks are not only `prereqs`.** 192 links point at projects through
  `requiredProjectName` in 13 other templates (drives 102, plasma 21, guns
  17, ...). A consumer that reads only `prereqs` describes a project without
  knowing it unlocks the 155mm gun.
* **A prereq resolves against the four-part namespace** -- mod project, mod
  tech, base project, base tech (golden rule 1). Resolving against projects
  alone produced 225 phantom dangling refs once already (notes rows 2-3).

    ./scripts/tiv.py graph --stats             # shape of the tree
    ./scripts/tiv.py graph --node Project_X    # one node, fully resolved
    ./scripts/tiv.py graph --node Project_X --json

Read-only; nothing here writes to `Mods/` or the game.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, deque

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODS = os.path.join(REPO_ROOT, "Mods")
BASE = os.path.join(REPO_ROOT, "Game-ModsDir")

PROJECTS = "TIProjectTemplate.json"
TECHS = "TITechTemplate.json"
NODE_FILES = (PROJECTS, TECHS)

# Fields that name a project from a template that is not a project template.
REF_FIELD = "requiredProjectName"

# Cost sentinel: the base game uses -1 for "not researchable by the player".
NO_COST = -1


TRAILING_COMMA = re.compile(r",\s*([}\]])")

# Base-game templates that are not strict JSON, filled in at load time so the
# report can name them instead of silently pretending they are empty.
LENIENT_FILES: set[str] = set()


def load_json(path: str):
    """Parse a template, tolerating the base game's trailing commas.

    Six shipped base-game templates are not strict JSON (e.g.
    `TIProjectTemplate` is not one of them, but `TISpaceShipTemplate` is).
    Python rejects them; the game does not. Removing `,` before `}` or `]`
    is only done after a strict parse fails, and the file is recorded in
    `LENIENT_FILES` so callers can say so rather than guess.
    """
    with open(path, encoding="utf-8-sig") as handle:
        text = handle.read()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        cleaned = TRAILING_COMMA.sub(r"\1", text)
        data = json.loads(cleaned)
        LENIENT_FILES.add(os.path.basename(path))
        return data


def load_entries(path: str) -> list[dict]:
    """Entries of a template file, which may be a list or a dict of lists."""
    if not os.path.exists(path):
        return []
    try:
        data = load_json(path)
    except json.JSONDecodeError:
        return []
    if isinstance(data, list):
        return data
    for value in data.values():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value
    return []


class Node:
    """One project or tech, as the merged tables define it."""

    __slots__ = (
        "data_name",
        "kind",
        "source",
        "category",
        "cost",
        "prereqs",
        "effects",
    )

    def __init__(self, data_name: str, kind: str) -> None:
        self.data_name = data_name
        self.kind = kind
        self.source = "base"
        self.category = None
        self.cost = None
        self.prereqs: list[str] = []
        self.effects: list[str] = []

    @property
    def researchable(self) -> bool:
        return isinstance(self.cost, int) and self.cost > 0

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Node {self.data_name} {self.kind} {self.source}>"


def _fill(node: Node, entry: dict, source: str) -> None:
    node.source = source
    node.category = entry.get("techCategory", node.category)
    cost = entry.get("researchCost")
    node.cost = cost if isinstance(cost, int) else node.cost
    prereqs = entry.get("prereqs")
    if isinstance(prereqs, list):
        node.prereqs = [p for p in prereqs if isinstance(p, str)]
    effects = entry.get("effects")
    if isinstance(effects, list):
        node.effects = [e for e in effects if isinstance(e, str)]


def load_nodes(mods: str = MODS, base: str = BASE) -> dict[str, Node]:
    """Merged node table: base first, the mod's entries layered on top."""
    nodes: dict[str, Node] = {}
    for directory, source in ((base, "base"), (mods, "mod")):
        for filename, kind in ((PROJECTS, "project"), (TECHS, "tech")):
            for entry in load_entries(os.path.join(directory, filename)):
                name = entry.get("dataName")
                if not isinstance(name, str) or not name:
                    continue
                node = nodes.get(name)
                if node is None:
                    node = Node(name, kind)
                    nodes[name] = node
                _fill(node, entry, source)
    return nodes


def load_reference_links(
    mods: str = MODS, base: str = BASE
) -> dict[str, list[str]]:
    """`{project: [template.entry, ...]}` from every `requiredProjectName`."""
    links: dict[str, list[str]] = {}
    pattern = re.compile(r"^TI\w+Template\.json$")
    for directory in (base, mods):
        if not os.path.isdir(directory):
            continue
        for filename in sorted(os.listdir(directory)):
            if not pattern.match(filename) or filename in NODE_FILES:
                continue
            template = filename[: -len(".json")]
            for entry in load_entries(os.path.join(directory, filename)):
                project = entry.get(REF_FIELD)
                if not isinstance(project, str) or not project:
                    continue
                label = f"{template}.{entry.get('dataName', '?')}"
                bucket = links.setdefault(project, [])
                if label not in bucket:
                    bucket.append(label)
    return links


class Graph:
    """Queries over the merged node table."""

    def __init__(
        self,
        nodes: dict[str, Node] | None = None,
        links: dict[str, list[str]] | None = None,
        base_available: bool | None = None,
    ) -> None:
        self.nodes = load_nodes() if nodes is None else nodes
        self.links = load_reference_links() if links is None else links
        if base_available is None:
            base_available = os.path.isdir(BASE)
        self.base_available = base_available
        self._depth: dict[str, int] = {}
        self._ancestors: dict[str, list[str]] = {}
        self._unlocks: dict[str, list[str]] = {}

    # -- structure -----------------------------------------------------
    def depth(self, name: str) -> int:
        """Longest path to a root, across the four-part namespace.

        Cycles are impossible in shipped data, but a hand-edited file can
        contain one; an in-progress node counts as depth 0 rather than
        recursing forever.
        """
        if name in self._depth:
            return self._depth[name]
        node = self.nodes.get(name)
        if node is None or not node.prereqs:
            return 0
        self._depth[name] = 0  # cycle guard while recursing
        best = 0
        for prereq in node.prereqs:
            best = max(best, self.depth(prereq))
        value = 0 if not node.prereqs else best + 1
        self._depth[name] = value
        return value

    def ancestors(self, name: str) -> list[str]:
        """Every node a player must research to reach `name`, breadth-first."""
        if name in self._ancestors:
            return self._ancestors[name]
        seen: list[str] = []
        queue = deque([name])
        while queue:
            current = queue.popleft()
            node = self.nodes.get(current)
            if node is None:
                continue
            for prereq in node.prereqs:
                if prereq in seen:
                    continue
                seen.append(prereq)
                queue.append(prereq)
        self._ancestors[name] = seen
        return seen

    def cost_to_reach(self, name: str) -> int | None:
        """Sum of the research costs on the way to `name`, inclusive."""
        node = self.nodes.get(name)
        if node is None or not node.researchable:
            return None
        total = node.cost or 0
        for ancestor in self.ancestors(name):
            other = self.nodes.get(ancestor)
            if other is not None and other.researchable:
                total += other.cost or 0
        return total

    def unlocks(self, name: str) -> list[str]:
        """Successors via `prereqs`, then hardware via `requiredProjectName`.

        The hardware half is the one that is easy to forget: 1356 links
        across the merged tables point back at projects through
        `requiredProjectName` in 13 non-project templates.
        """
        if name in self._unlocks:
            return self._unlocks[name]
        found = [
            other.data_name
            for other in self.nodes.values()
            if name in other.prereqs
        ]
        found += self.links.get(name, [])
        self._unlocks[name] = sorted(found)
        return self._unlocks[name]

    # -- cohorts -------------------------------------------------------
    def peers(
        self,
        name: str,
        depth_tolerance: int = 1,
        cost_factor: float = 0.5,
    ) -> list[str]:
        """Same category, comparable depth and cost -- the comparison set."""
        node = self.nodes.get(name)
        if node is None or not node.researchable:
            return []
        cost = node.cost or 0
        low = cost * (1.0 - cost_factor)
        high = cost * (1.0 + cost_factor)
        depth = self.depth(name)
        found = []
        for other in self.nodes.values():
            if other.data_name == name or not other.researchable:
                continue
            if other.category != node.category:
                continue
            if abs(self.depth(other.data_name) - depth) > depth_tolerance:
                continue
            other_cost = other.cost or 0
            if low <= other_cost <= high:
                found.append(other.data_name)
        return sorted(found)

    # -- reporting -----------------------------------------------------
    def stats(self) -> dict:
        depths = {n: self.depth(n) for n in self.nodes}
        mod_nodes = [
            n for n, node in self.nodes.items() if node.source == "mod"
        ]
        return {
            "base_available": self.base_available,
            "nodes": len(self.nodes),
            "mod_nodes": len(mod_nodes),
            "mod_projects": sum(
                1
                for n in mod_nodes
                if self.nodes[n].kind == "project"
            ),
            "mod_techs": sum(
                1 for n in mod_nodes if self.nodes[n].kind == "tech"
            ),
            "max_depth": max(depths.values()) if depths else 0,
            "mod_depth_distribution": dict(
                sorted(
                    Counter(depths[n] for n in mod_nodes).items()
                )
            ),
            "unresolved_prereqs": sorted(
                {
                    prereq
                    for node in self.nodes.values()
                    for prereq in node.prereqs
                    if prereq not in self.nodes
                }
            ),
            "hardware_links": sum(len(v) for v in self.links.values()),
            "projects_referenced_by_hardware": len(self.links),
            "non_strict_json": sorted(LENIENT_FILES),
        }

    def describe(self, name: str) -> dict:
        node = self.nodes.get(name)
        if node is None:
            return {"data_name": name, "known": False}
        return {
            "data_name": name,
            "known": True,
            "kind": node.kind,
            "source": node.source,
            "category": node.category,
            "research_cost": node.cost,
            "depth": self.depth(name),
            "prereqs": node.prereqs,
            "unresolved_prereqs": [
                p for p in node.prereqs if p not in self.nodes
            ],
            "unlocks": self.unlocks(name),
            "effects": node.effects,
            "cost_to_reach": self.cost_to_reach(name),
            "peer_count": len(self.peers(name)),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Merged tech/project graph: depth, unlocks, peers."
    )
    parser.add_argument(
        "--stats", action="store_true", help="shape of the merged tree"
    )
    parser.add_argument(
        "--node", action="append", default=[], metavar="NAME",
        help="describe one node (repeatable)",
    )
    parser.add_argument(
        "--peers", action="store_true",
        help="list peer nodes when describing a node",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)

    graph = Graph()

    if args.stats or not args.node:
        stats = graph.stats()
        if args.json:
            print(json.dumps(stats, indent=2))
            return 0
        print(f"nodes: {stats['nodes']} "
              f"(mod: {stats['mod_nodes']} "
              f"= {stats['mod_projects']} projects "
              f"+ {stats['mod_techs']} techs)")
        print(f"base game available: {stats['base_available']}")
        if not stats["base_available"]:
            print("  WARNING: no Game-ModsDir, so depths are mod-only and "
                  "every base-game prereq is treated as a root")
        print(f"max depth: {stats['max_depth']}")
        print("mod depth distribution:")
        for depth, count in stats["mod_depth_distribution"].items():
            print(f"  {depth:2d}  {count:4d}")
        unresolved = stats["unresolved_prereqs"]
        print(f"unresolved prereqs: {len(unresolved)}"
              + ("" if not unresolved else " -> " + ", ".join(unresolved)))
        print(f"hardware links (requiredProjectName): "
              f"{stats['hardware_links']} to "
              f"{stats['projects_referenced_by_hardware']} projects")
        if stats["non_strict_json"]:
            print("non-strict JSON (trailing commas, parsed leniently): "
                  + ", ".join(stats["non_strict_json"]))

    for name in args.node:
        described = graph.describe(name)
        if args.json:
            print(json.dumps(described, indent=2))
            continue
        if not described["known"]:
            print(f"\n{name}: not in the merged tables")
            continue
        print(f"\n{name}  [{described['kind']}, {described['source']}]")
        print(f"  category: {described['category']}  "
              f"cost: {described['research_cost']}  "
              f"depth: {described['depth']}  "
              f"cost to reach: {described['cost_to_reach']}")
        print(f"  prereqs: {', '.join(described['prereqs']) or 'none'}")
        if described["unresolved_prereqs"]:
            print("  UNRESOLVED: "
                  + ", ".join(described["unresolved_prereqs"]))
        print(f"  unlocks: {', '.join(described['unlocks']) or 'nothing'}")
        if described["effects"]:
            print(f"  effects: {', '.join(described['effects'])}")
        if args.peers:
            peers = graph.peers(name)
            print(f"  peers ({len(peers)}): {', '.join(peers[:12])}"
                  + (" ..." if len(peers) > 12 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
