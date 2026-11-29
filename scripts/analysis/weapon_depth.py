#!/usr/bin/env python3
"""When does each weapon-damage bonus land? Measured against its own family.

A family's projects grant a fixed set of Weapon Damage bonuses: the mod ships
1.03/1.05/1.10/1.15/1.20 alongside the base game's 1.0125/1.10, and which
project carries which rung was effectively random (`Project_Advanced_Convoy_
Missiles` granted +20% at 6,819 of prerequisite cost while `Project_Kinetic_
Cascade` granted +10% at depth 11). A player who has spent 300k on a chain and
one who has spent 7k received the same weapon bonus, and sometimes the deeper
one received less.

This script argues the opposite and can enforce it: a family's grants are
ordered by `cost_to_reach` -- what the player must spend before the project is
offered -- and the family's own bonus rungs are handed out in that order. The
*set* of bonuses is unchanged, so the family total is unchanged and no project
gains power it did not already have; only which project carries which rung
moves. That is why it needs no new effects and no localization work.

    tiv analyze-weapon-depth            table + verdict, writes nothing
    tiv analyze-weapon-depth --write    reassign the rungs

Magnetic was banded this way by hand in v2.43.0/v2.44.0 (5/10/20/50 over
cost_to_reach); running this script over it is a no-op, which is the test that
the rule reproduces the assignment it was written from.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as bundle_module  # noqa: E402
import common  # noqa: E402

FAMILIES = (
    "ShipConvMissileDamage",
    "ShipLaserDamage",
    "ParticleLaserDamage",
    "ShipMagDamage",
)

PROJECT_FILE = os.path.join("Mods", "TIProjectTemplate.json")


def contexts_of(entry: dict) -> list[str]:
    found = [c for c in (entry.get("contexts") or []) if c]
    if not found and entry.get("context"):
        found = [entry["context"]]
    return found


def load_effects() -> dict[str, dict]:
    """Base effects first, the mod's layered on top by dataName."""
    effects: dict[str, dict] = {}
    for directory in (common.BASE_TEMPLATES, common.MODS_DIR):
        path = os.path.join(directory, "TIEffectTemplate.json")
        if not os.path.exists(path):
            continue
        for entry in common.load_json(path):
            if entry.get("dataName"):
                effects[entry["dataName"]] = entry
    return effects


def grants_of(projects, effects, family):
    """Every (project, effect) pair granting this family's damage."""
    out = []
    for project in projects:
        for effect_name in project.get("effects") or []:
            entry = effects.get(effect_name)
            if not entry or family not in contexts_of(entry):
                continue
            value = entry.get("value")
            if not isinstance(value, (int, float)):
                continue
            out.append((project["dataName"], effect_name, value))
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    write = "--write" in argv
    context = bundle_module.Context()
    effects = load_effects()
    with open(os.path.join(common.MODS_DIR, "TIProjectTemplate.json"),
              encoding="utf-8-sig") as handle:
        projects = json.load(handle)
    by_name = {p["dataName"]: p for p in projects if p.get("dataName")}

    pending = 0
    lines = []
    for family in FAMILIES:
        rows = []
        for name, effect_name, value in grants_of(projects, effects, family):
            facts = context.bundle(name)
            rows.append({
                "project": name,
                "effect": effect_name,
                "reach": facts.get("cost_to_reach") or 0,
                "depth": facts.get("depth") or 0,
                "own": facts.get("research_cost") or 0,
                "value": value,
            })
        # `project` and `depth` break ties so two runs print the same table.
        rows.sort(key=lambda r: (r["reach"], r["depth"], r["project"]))
        rungs = sorted(rows, key=lambda r: (r["value"], r["effect"]))

        inverted = 0
        for before, after in zip(rungs, rungs[1:]):
            if after["value"] < before["value"]:
                inverted += 1
        out_of_order = sum(
            1 for a, b in zip(rows, rows[1:]) if b["value"] < a["value"]
        )
        pending += out_of_order

        total = 1.0
        for row in rows:
            total *= row["value"]

        verdict = (
            "already banded" if not out_of_order
            else "%d grant(s) pay less than a shallower one" % out_of_order
        )
        lines.append("")
        lines.append("=" * 86)
        lines.append(
            "%s -- %d grants, x%.2f total, %s"
            % (family, len(rows), total, verdict)
        )
        lines.append(
            "%-9s %-5s %-8s %-8s %-28s %s"
            % ("to-reach", "depth", "own cost", "bonus", "effect", "project")
        )
        for row, rung in zip(rows, rungs):
            moved = "" if row["effect"] == rung["effect"] else (
                "  ->  %s" % rung["effect"])
            lines.append(
                "%-9s %-5s %-8s +%-7.2f%% %-28s %s%s"
                % (row["reach"], row["depth"], row["own"],
                   (row["value"] - 1) * 100, row["effect"], row["project"],
                   moved)
            )
        if write:
            for row, rung in zip(rows, rungs):
                if row["effect"] == rung["effect"]:
                    continue
                project = by_name[row["project"]]
                project["effects"] = [
                    rung["effect"] if n == row["effect"] else n
                    for n in project.get("effects") or []
                ]
        if inverted:
            lines.append("  (%d inversion(s) remain: equal rungs tie)"
                         % inverted)

    print("\n".join(lines).lstrip())
    print()
    if not write:
        print("dry run: nothing written (%d grant(s) out of order)" % pending)
        return 0
    if pending:
        with open(PROJECT_FILE, "w", encoding="utf-8") as handle:
            json.dump(projects, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print("written: %s (%d grant(s) rebanded)" % (PROJECT_FILE, pending))
    else:
        print("nothing to write: every family is already banded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
