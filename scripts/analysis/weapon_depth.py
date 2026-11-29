#!/usr/bin/env python3
"""When does a weapon-damage bonus land? It should follow the research cost.

A family's projects grant a rung of Weapon Damage: the mod ships
1.03/1.05/1.10/1.12/1.15/1.20 alongside the base game's 1.0125/1.10. Which
project carried which rung was effectively random, so `Project_Advanced_
Convoy_Missiles` granted +20% at 6,819 of prerequisite cost while `Project_
Kinetic_Cascade` granted +10% at depth 11: a player who had spent ten times as
much could be offered less.

The rule is one rule for all four families:

  * reach is cut into bands at 10k / 50k / 150k / 300k of `cost_to_reach`
    (what the player must spend before the project is offered);
  * a band's rung is twice the bonus of the band below it, and the multiplier
    is fitted per family so that the family's stack -- the product of every
    grant -- is what it was before the pass. Banding alone is a 60-85% nerf
    (backlog #35(f)); the fit is what keeps the totals.

So the ordering follows reach, the curve is steep instead of flat, and the
mod's power level does not move. Rungs nothing uses are retired with their
localization lines, and missing rungs are created in `Mods/`.

    tiv analyze-weapon-depth            the fit and the assignment, no writes
    tiv analyze-weapon-depth --write    apply it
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

# The subject each family's effect description names.
SUBJECTS = {
    "ShipConvMissileDamage": "Conv Missiles",
    "ShipLaserDamage": "Ship Lasers",
    "ParticleLaserDamage": "Particle Lasers",
    "ShipMagDamage": "Magnetic Weapons",
}

# `cost_to_reach` cuts. These and whole-percent rungs are what hold all four
# families to within 1.3% of their shipped stack (backlog #35(f) measured the
# alternatives); the drift is printed rather than hidden.
BANDS = (10_000, 50_000, 150_000, 300_000)

# A band's bonus is twice the band below. Two, not one-and-a-half: the endgame
# is the point, and the fit absorbs whatever the band counts demand.
RATIO = 2

PROJECT_FILE = os.path.join("Mods", "TIProjectTemplate.json")
EFFECT_FILE = os.path.join("Mods", "TIEffectTemplate.json")
LOC_FILE = os.path.join("Mods", "Localization", "en", "TIEffectTemplate.en")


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


def load_mod_effects() -> list[dict]:
    with open(EFFECT_FILE, encoding="utf-8-sig") as handle:
        return json.load(handle)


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


def band_of(reach: int) -> int:
    for index, edge in enumerate(BANDS):
        if reach < edge:
            return index
    return len(BANDS)


def stack(ladder, counts) -> float:
    product = 1.0
    for bonus, count in zip(ladder, counts):
        if count:
            product *= (1 + bonus / 100.0) ** count
    return product


def fit_ladder(counts, total: float):
    """Whole-percent doubling ladder whose stack is closest to `total`.

    The base bonus is searched rather than solved, because the rungs are
    rounded: the model of the answer is "the ladder a maintainer can read", and
    +4.5% in a game UI is not that.
    """
    best = None
    for step in range(2, 400):
        ladder = [
            max(1, round(100 * (step / 1000.0) * RATIO ** index))
            for index in range(len(counts))
        ]
        if any(b <= a for a, b in zip(ladder, ladder[1:])):
            continue
        product = stack(ladder, counts)
        drift = abs(product / total - 1)
        if best is None or drift < best[0]:
            best = (drift, ladder, product)
    return best[1], best[2]


def rung_name(family: str, bonus: int) -> str:
    return "Effect_%s%d" % (family, bonus)


def band_label() -> str:
    edges = ["<%dk" % (BANDS[0] // 1000)]
    edges += ["%dk-%dk" % (low // 1000, high // 1000)
              for low, high in zip(BANDS, BANDS[1:])]
    edges.append(">=%dk" % (BANDS[-1] // 1000))
    return "reach bands: " + ", ".join(edges)


def collect(context, projects, effects):
    """Lay every grant into its band, fit a ladder per family.

    Returns `{family: (rows, ladder, counts, before, after)}`, where each row
    carries the rung it should be on.
    """
    out = {}
    for family in FAMILIES:
        rows = []
        for name, effect_name, value in grants_of(projects, effects, family):
            facts = context.bundle(name)
            rows.append({
                "project": name,
                "effect": effect_name,
                "value": value,
                "reach": facts.get("cost_to_reach") or 0,
                "depth": facts.get("depth") or 0,
            })
        rows.sort(key=lambda r: (r["reach"], r["depth"], r["project"]))
        counts = [0] * (len(BANDS) + 1)
        for row in rows:
            row["band"] = band_of(row["reach"])
            counts[row["band"]] += 1
        before = 1.0
        for row in rows:
            before *= row["value"]
        ladder, after = fit_ladder(counts, before)
        for row in rows:
            row["bonus"] = ladder[row["band"]]
            row["rung"] = rung_name(family, row["bonus"])
        out[family] = (rows, ladder, counts, before, after)
    return out


def report(planned) -> None:
    print("=" * 88)
    print(band_label())
    for family, (rows, ladder, counts, before, after) in planned.items():
        print()
        print("%s -- %d grants, x%.2f -> x%.2f (%+.2f%%)"
              % (family, len(rows), before, after,
                 (after / before - 1) * 100))
        print("  ladder: " + "  ".join(
            "band %d (+%d%% x%d)" % (index, bonus, count)
            for index, (bonus, count) in enumerate(zip(ladder, counts), 1)
        ))
        moved = [r for r in rows if r["effect"] != r["rung"]]
        print("  %d of %d grants move:" % (len(moved), len(rows)))
        for row in moved:
            print("    %-9s band %d  +%-4d %-34s -> %s"
                  % (row["reach"], row["band"] + 1,
                     round((row["value"] - 1) * 100), row["project"],
                     row["rung"]))


def plan_effects(planned, effects, mod_effects):
    """Which rung effects exist, which to create, which to retire."""
    have = {}
    for entry in mod_effects:
        if entry.get("dataName"):
            have[entry["dataName"]] = entry.get("value")
    for name, entry in effects.items():
        have.setdefault(name, entry.get("value"))

    needed = {}
    for family, (rows, _ladder, _counts, _before, _after) in planned.items():
        for row in rows:
            needed[(family, row["bonus"])] = row["rung"]

    create = []
    for (family, bonus), name in sorted(needed.items()):
        if name in have:
            if abs(have[name] - (1 + bonus / 100.0)) > 1e-9:
                raise SystemExit("%s is %s, not +%d%%"
                                 % (name, have[name], bonus))
            continue
        create.append((family, bonus, name))

    used = {row["rung"] for family in planned
            for row in planned[family][0]}
    in_mod = {entry.get("dataName") for entry in mod_effects}
    retired = sorted(
        name for name in have
        if name in in_mod
        and any(f in contexts_of(effects[name]) for f in FAMILIES)
        and name not in used
    )
    return have, create, retired


def write(planned, effects, mod_effects, projects, create, retired) -> None:
    """Six edits, one atomic idea: rungs in, rungs out, grants remapped."""
    by_name = {p["dataName"]: p for p in projects if p.get("dataName")}
    for family, bonus, name in create:
        mod_effects.append({
            "dataName": name,
            "operation": "Multiplicative",
            "value": 1 + bonus / 100.0,
            "effectTarget": "SourceFaction",
            "effectDuration": "permanent",
            "stackable": True,
            "duration_months": -1,
            "contexts": [family],
        })
    gone = set(retired)
    mod_effects = [e for e in mod_effects if e.get("dataName") not in gone]

    for family in planned:
        for row in planned[family][0]:
            project = by_name[row["project"]]
            project["effects"] = [
                row["rung"] if name == row["effect"] else name
                for name in project.get("effects") or []
            ]

    with open(EFFECT_FILE, "w", encoding="utf-8") as handle:
        json.dump(mod_effects, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    with open(PROJECT_FILE, "w", encoding="utf-8") as handle:
        json.dump(projects, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    with open(LOC_FILE, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    dropped = [
        line for line in lines
        if line.startswith("TIEffectTemplate.")
        and line.split("=", 1)[0].rsplit(".", 1)[-1] in gone
    ]
    kept = [line for line in lines if line not in dropped]
    for family, _bonus, name in create:
        kept.append(
            "TIEffectTemplate.description.%s=-%s do {8} extra damage"
            % (name, SUBJECTS[family])
        )
    with open(LOC_FILE, "w", encoding="utf-8") as handle:
        handle.write("\n".join(kept) + "\n")

    print()
    print("written: %s, %s, %s (%d created, %d retired, %d loc lines "
          "removed)" % (PROJECT_FILE, EFFECT_FILE, LOC_FILE, len(create),
                        len(retired), len(dropped)))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    context = bundle_module.Context()
    effects = load_effects()
    mod_effects = load_mod_effects()
    with open(PROJECT_FILE, encoding="utf-8-sig") as handle:
        projects = json.load(handle)

    planned = collect(context, projects, effects)
    report(planned)
    have, create, retired = plan_effects(planned, effects, mod_effects)

    moved = sum(1 for family in planned
                for row in planned[family][0]
                if row["effect"] != row["rung"])
    shipped = len({row["rung"] for family in planned
                   for row in planned[family][0]}) - len(create)
    print()
    print("%d rung(s) already shipped, %d to create, %d to retire, "
          "%d grant(s) to move"
          % (shipped, len(create), len(retired), moved))
    for family, bonus, name in create:
        print("  + create %-34s +%d%%" % (name, bonus))
    for name in retired:
        bonus = round((have[name] - 1) * 100)
        print("  - retire %-34s +%d%%" % (name, bonus))

    if "--write" not in argv:
        print()
        print("dry run: nothing written")
        return 0
    if not (create or retired or moved):
        # A banded tree is a fixed point: one reach, one band, one rung.
        # Rewriting three files to change nothing is how a maintainer stops
        # trusting a command's output.
        print()
        print("nothing to write: every family is already banded")
        return 0

    write(planned, effects, mod_effects, projects, create, retired)
    return 0


if __name__ == "__main__":
    sys.exit(main())
