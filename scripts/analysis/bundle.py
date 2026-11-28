#!/usr/bin/env python3
"""The context package a naming model needs for one entry, and nothing else.

Step A2 of `docs/CONTENT_PLAN.md`. The prototype that rated the local model
showed why this matters: given only a dataName, the model invents mechanics;
given the resolved facts below, it used the real prereq names and derived the
right percentages from the effect values (notes row 41).

What goes in, and why each part is here rather than obvious:

* **prereqs and unlocks, resolved to in-game names** -- through `graph.py`,
  so `requiredProjectName` links are included. Reading only `prereqs` means
  describing a project without knowing it unlocks the 155mm gun.
* **effects rendered into sentences**, with `{3}`/`{8}`/`{18}` evaluated per
  golden rule 3 (0.85 -> 85% / -15% / 18%). This is the only source of
  numbers the model may quote, and `style.check` holds it to that.
* **depth, cost-to-reach and family** -- a tier-3 project and a tier-9 one
  should not read the same, and a family should read as a progression rather
  than five unrelated inventions.

    ./scripts/tiv.py bundle Project_25mmAutocannon
    ./scripts/tiv.py bundle Project_HidingInPlainSight_Expert --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import graph as graph_module  # noqa: E402
import style as style_module  # noqa: E402

REPO_ROOT = graph_module.REPO_ROOT
MODS = graph_module.MODS
BASE = graph_module.BASE

PROJECT_LOC = os.path.join("Localization", "en", "TIProjectTemplate.en")
TECH_LOC = os.path.join("Localization", "en", "TITechTemplate.en")
EFFECT_LOC = os.path.join("Localization", "en", "TIEffectTemplate.en")

SPECIFIER = re.compile(r"\{(\d+)\}")

# A progression larger than this is not a progression (see `family`).
FAMILY_LIMIT = 25


class Context:
    """Everything a bundle needs, loaded once."""

    def __init__(self, graph: graph_module.Graph | None = None) -> None:
        self.graph = graph or graph_module.Graph()
        self.projects = self._load("TIProjectTemplate.json")
        self.techs = self._load("TITechTemplate.json")
        # The merged tables include the base game; only these names are ours
        # to rewrite. Without the distinction, `--all` would queue 739
        # base-game projects as well (found by sampling, v2.2.1).
        self.mod_projects = {
            entry.get("dataName")
            for entry in self._entries(
                os.path.join(MODS, "TIProjectTemplate.json")
            )
        }
        self.mod_techs = {
            entry.get("dataName")
            for entry in self._entries(
                os.path.join(MODS, "TITechTemplate.json")
            )
        }
        self.effects = {
            entry.get("dataName"): entry
            for entry in self._entries(
                os.path.join(MODS, "TIEffectTemplate.json")
            ) + self._entries(
                os.path.join(BASE, "TIEffectTemplate.json")
            )
        }
        self.loc = self._loc_map()

    # -- loading -------------------------------------------------------
    @staticmethod
    def _entries(path: str) -> list[dict]:
        try:
            return graph_module.load_entries(path)
        except ValueError:  # pragma: no cover - defensive
            return []

    def _load(self, filename: str) -> dict[str, dict]:
        entries = {}
        for directory in (BASE, MODS):
            for entry in self._entries(os.path.join(directory, filename)):
                name = entry.get("dataName")
                if name:
                    entries.setdefault(name, {}).update(entry)
        return entries

    def _loc_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for directory in (os.path.join(REPO_ROOT, "Game-ModsDir-Localization"),
                          os.path.join(MODS, "Localization", "en")):
            for filename in (PROJECT_LOC, TECH_LOC, EFFECT_LOC):
                path = os.path.join(directory, os.path.basename(filename))
                out.update(style_module.load_loc(path))
        return out

    # -- names ---------------------------------------------------------
    def mod_names(self) -> list[str]:
        """Every entry the mod itself defines, projects then techs."""
        return sorted(self.mod_projects) + sorted(self.mod_techs)

    def entry(self, name: str) -> dict | None:
        return self.projects.get(name) or self.techs.get(name)

    def kind(self, name: str) -> str | None:
        if name in self.projects:
            return "project"
        if name in self.techs:
            return "tech"
        return None

    def in_game_name(self, name: str) -> str | None:
        if name in self.projects:
            found = self.loc.get(f"TIProjectTemplate.displayName.{name}")
        else:
            found = self.loc.get(f"TITechTemplate.displayName.{name}")
        if found:
            return found
        entry = self.entry(name)
        return entry.get("friendlyName") if entry else None

    # -- effects -------------------------------------------------------
    @staticmethod
    def render(template: str, value) -> str:
        """Evaluate the `{N}` specifiers the game would (golden rule 3)."""

        def one(match: re.Match) -> str:
            code = int(match.group(1))
            if not isinstance(value, (int, float)) or not value:
                return match.group(0)
            if code == 0:
                return f"{value:g}"
            if code == 3:
                return f"{round(value * 100)}%"
            if code == 4:
                return f"{round(-value * 100)}%"
            if code == 8:
                text = f"{(value - 1) * 100:+.1f}".rstrip("0").rstrip(".")
                return f"{text}%"
            if code == 18:
                return f"{round((1 / value - 1) * 100)}%"
            if code in (1, 2, 9):
                return "<target>"
            if code == 5:
                return "<target nation>"
            if code == 7:
                return "<months>"
            return match.group(0)

        return SPECIFIER.sub(one, template or "")

    def describe_effect(self, name: str) -> str:
        entry = self.effects.get(name)
        if entry is None:
            return f"{name} (effect not defined in the mod or base game)"
        template = self.loc.get(f"TIEffectTemplate.description.{name}", "")
        text = self.render(template, entry.get("value"))
        text = re.sub(r"^[-–]\s*", "", text).strip()
        operation = entry.get("operation", "?")
        value = entry.get("value")
        contexts = ", ".join(entry.get("contexts") or [])
        head = f"{operation}"
        if isinstance(value, (int, float)):
            head += f" {value:g}"
        tail = f" (contexts: {contexts})" if contexts else ""
        return f"[{head}] {text or 'no description'}{tail}"

    # -- structure -----------------------------------------------------
    def family(self, name: str) -> list[str]:
        """Sibling entries in the same progression, by dataName stem.

        The stem ignores the authoring prefix (`Project_`) and the trailing
        tier token, so `..._HidingInPlainSight_Beginner` groups with
        `_Intermediate`, `_Advanced`, `_Expert` and `_Master`. A stem that
        would sweep in more than `FAMILY_LIMIT` entries is discarded rather
        than presented as a progression: a fifty-item "family" is noise to a
        model and a lie to a reviewer.
        """
        stem = name.split("_", 1)[1] if name.startswith("Project_") else name
        if "_" not in stem:
            return []
        stem = stem.rsplit("_", 1)[0]
        if len(stem) < 4:
            return []
        family = sorted(
            other
            for other in self.mod_names()
            if other != name and self._stem(other) == stem
        )
        return family if len(family) <= FAMILY_LIMIT else []

    @staticmethod
    def _stem(name: str) -> str:
        stem = name.split("_", 1)[1] if name.startswith("Project_") else name
        return stem.rsplit("_", 1)[0] if "_" in stem else ""

    def bundle(self, name: str) -> dict:
        entry = self.entry(name)
        if entry is None:
            return {"dataName": name, "known": False}
        graph = self.graph
        prereqs = [
            {
                "name": self.in_game_name(p) or p,
                "kind": self.kind(p) or "unknown",
            }
            for p in entry.get("prereqs") or []
        ]
        unlocks = []
        for successor in graph.unlocks(name):
            if "." in successor:  # TI<X>Template.<dataName>
                template, entry_name = successor.split(".", 1)
                unlocks.append({"kind": template, "name": entry_name})
            else:
                unlocks.append({
                    "kind": self.kind(successor) or "unknown",
                    "name": self.in_game_name(successor) or successor,
                })
        effects = [self.describe_effect(e) for e in entry.get("effects") or []]
        return {
            "dataName": name,
            "known": True,
            "kind": self.kind(name),
            "in_game_name": self.in_game_name(name),
            "category": entry.get("techCategory"),
            "research_cost": entry.get("researchCost"),
            "depth": graph.depth(name),
            "cost_to_reach": graph.cost_to_reach(name),
            "prereqs": prereqs,
            "unlocks": unlocks,
            "effects": effects,
            "family": [
                {"name": self.in_game_name(sibling) or sibling,
                 "depth": graph.depth(sibling)}
                for sibling in self.family(name)
            ],
            "description_needed": style_module.description_needed(
                [u["name"] for u in unlocks], effects
            ),
            "current": self._current(name),
        }

    def _current(self, name: str) -> dict:
        """What ships today. Techs use their own template's keys."""
        template = "TITechTemplate" if self.kind(name) == "tech" \
            else "TIProjectTemplate"
        return {
            "displayName": self.loc.get(f"{template}.displayName.{name}"),
            "summary": self.loc.get(f"{template}.summary.{name}"),
            "description": self.loc.get(
                f"{template}.description.{name}"
            ),
        }

    def facts_text(self, bundle: dict) -> str:
        """Every number a truthful entry may quote, as one string."""
        parts = [
            str(bundle.get("research_cost") or ""),
            str(bundle.get("depth") or ""),
            str(bundle.get("cost_to_reach") or ""),
        ]
        parts += [f"{p['name']} {p['kind']}" for p in bundle["prereqs"]]
        parts += [f"{u['kind']} {u['name']}" for u in bundle["unlocks"]]
        parts += list(bundle["effects"])
        parts.append(bundle.get("in_game_name") or "")
        return " ".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Context package for reviewing one entry's naming."
    )
    parser.add_argument("names", nargs="+", metavar="NAME")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--context", action="store_true",
                        help="include the full merged context (default)")
    args = parser.parse_args(argv)

    context = Context()
    payload = []
    for name in args.names:
        bundle = context.bundle(name)
        if not args.json and not bundle["known"]:
            print(f"{name}: not in the merged tables")
            continue
        payload.append(bundle)
        if args.json:
            continue
        print(f"\n{bundle['dataName']}  ->  {bundle['in_game_name']}")
        print(f"  {bundle['kind']}, {bundle['category']}, "
              f"cost {bundle['research_cost']}, depth {bundle['depth']}, "
              f"cost to reach {bundle['cost_to_reach']}")
        print("  prereqs: " + ", ".join(
            f"{p['name']} ({p['kind']})" for p in bundle["prereqs"]
        ))
        print("  unlocks: " + "; ".join(
            f"{u['name']} ({u['kind']})" for u in bundle["unlocks"]
        ))
        for effect in bundle["effects"]:
            print(f"  effect: {effect}")
        if bundle["family"]:
            print("  family: " + ", ".join(
                f"{f['name']} [d{f['depth']}]" for f in bundle["family"]
            ))
        print(f"  description needed: {bundle['description_needed']}")
    if args.json:
        print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
