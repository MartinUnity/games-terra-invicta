#!/usr/bin/env python3
"""Is a bonus worth what it costs? Compare each grant with its own peers.

The author's question, in their words: *"a tier 3 project should not give
bonuses like either a tier 1 or a tier 7"*. "Tier" is emergent, not a field, so
report uses what the game actually charges:

  * **peer family** — an effect's context and operation (`ShipLaserDamage`,
    `Multiplicative`). Bonuses are only comparable inside one family: +20% ship
    laser damage and +20% mining water are not the same purchase.
  * **peer set** — the grants whose `cost_to_reach` is within ±50% of the one
    being judged: projects a player can plausibly choose between. Comparing
    across the whole family would flag every deep grant for being deep.
  * **delta** — multiplicative effects as a percentage (`1.12` → `+12%`),
    additive as the points they add. `SetToFixedValue` and the
    `Increase/DecreaseToValue` operations are counted but not judged: they are
    not comparable with anything.

A grant is flagged when its delta sits below the 10th or above the 90th
percentile of its peers, and only when there are at least `MIN_PEERS` of them —
with four projects in a family a percentile is noise.

**Report only.** Nothing here writes to `Mods/`, and the exit code is 0 whether
or not anything is flagged: an outlier is a question for the author (the mod
deliberately lets a player skip a family, so a steep grant is not automatically
wrong), not a gate. The optional baseline makes *new* outliers visible: a flag
that was not there at the last baseline is marked `NEW`.

    tiv audit                      the report
    tiv audit --json               the same, for a script
    tiv audit --baseline FILE      compare against a recorded baseline
    tiv audit --write-baseline FILE   record today's flags
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle as bundle_module  # noqa: E402
import common  # noqa: E402

MIN_PEERS = 4
COST_BAND = 1.5          # peers within reach/1.5 .. reach*1.5
JUDGED = ("Multiplicative", "Additive")


def load_effects() -> dict[str, dict]:
    effects: dict[str, dict] = {}
    for directory in (common.BASE_TEMPLATES, common.MODS_DIR):
        path = os.path.join(directory, "TIEffectTemplate.json")
        if not os.path.exists(path):
            continue
        for entry in common.load_json(path):
            if entry.get("dataName"):
                effects[entry["dataName"]] = entry
    return effects


def contexts_of(entry: dict) -> list[str]:
    found = [c for c in (entry.get("contexts") or []) if c]
    if not found and entry.get("context"):
        found = [entry["context"]]
    return found


def delta_of(entry: dict):
    """How big this grant is, in the unit its operation uses."""
    value = entry.get("value")
    if not isinstance(value, (int, float)):
        return None
    if entry.get("operation") == "Multiplicative":
        return (value - 1) * 100
    if entry.get("operation") == "Additive":
        return value
    return None


def unit_of(operation: str) -> str:
    return "%" if operation == "Multiplicative" else "pts"


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile: no interpolation, so it reports real values."""
    if not values:
        return 0.0
    ordered = sorted(values)
    span = len(ordered) - 1
    index = min(span, max(0, int(round(share * span))))
    return ordered[index]


def build(context) -> dict:
    """`{family: {"key": …, "grants": [...]}}` for every effect family."""
    effects = load_effects()
    families: dict[str, dict] = {}
    with open(os.path.join(common.MODS_DIR, "TIProjectTemplate.json"),
              encoding="utf-8-sig") as handle:
        projects = json.load(handle)
    with open(os.path.join(common.MODS_DIR, "TITechTemplate.json"),
              encoding="utf-8-sig") as handle:
        techs = json.load(handle)

    for entry in list(projects) + list(techs):
        name = entry.get("dataName")
        if not name:
            continue
        facts = context.bundle(name)
        reach = facts.get("cost_to_reach") or 0
        depth = facts.get("depth") or 0
        for effect_name in entry.get("effects") or []:
            effect = effects.get(effect_name)
            if not effect:
                continue
            operation = effect.get("operation") or "unknown"
            delta = delta_of(effect)
            for context_name in contexts_of(effect):
                key = "%s|%s" % (context_name, operation)
                family = families.setdefault(key, {
                    "context": context_name,
                    "operation": operation,
                    "grants": [],
                })
                family["grants"].append({
                    "project": name,
                    "effect": effect_name,
                    "reach": reach,
                    "depth": depth,
                    "value": effect.get("value"),
                    "delta": delta,
                })
    return families


def judge(family: dict) -> list[dict]:
    """Flag the grants outside their own peers' p10..p90 band."""
    judged = [g for g in family["grants"] if g["delta"] is not None]
    for grant in judged:
        low = grant["reach"] / COST_BAND if grant["reach"] else 0
        high = grant["reach"] * COST_BAND if grant["reach"] else float("inf")
        peers = [g["delta"] for g in judged
                 if g is not grant and low <= g["reach"] <= high]
        grant["peer_count"] = len(peers)
        if len(peers) < MIN_PEERS:
            grant["verdict"] = "thin"
            continue
        p10 = percentile(peers, 0.10)
        p90 = percentile(peers, 0.90)
        grant["p10"] = p10
        grant["p50"] = percentile(peers, 0.50)
        grant["p90"] = p90
        if grant["delta"] < p10 - 1e-9:
            grant["verdict"] = "low"
        elif grant["delta"] > p90 + 1e-9:
            grant["verdict"] = "high"
        else:
            grant["verdict"] = "ok"
    return judged


def report(families: dict, baseline: dict | None) -> int:
    flagged_total = 0
    rows = []
    for key, family in sorted(families.items()):
        judged = judge(family)
        flagged = [g for g in judged if g.get("verdict") in ("high", "low")]
        flagged_total += len(flagged)
        if not judged:
            continue
        rows.append((family, judged, flagged))

    for family, judged, flagged in rows:
        unit = unit_of(family["operation"])
        stack = 1.0
        if family["operation"] == "Multiplicative":
            for grant in family["grants"]:
                if isinstance(grant["value"], (int, float)):
                    stack *= grant["value"]
        header = "%-34s %-14s %2d grant(s)" % (
            family["context"], family["operation"], len(judged))
        if family["operation"] == "Multiplicative":
            header += ", stack x%.2f" % stack
        print(header)
        for grant in flagged:
            mark = ""
            if baseline is not None:
                was = baseline.get(
                    "%s|%s" % (family["context"], family["operation"]), {})
                if grant["project"] not in (was.get("projects") or []):
                    mark = "  NEW"
            print("   %-4s %+8.2f %-6s %-44s reach %-8s peers %d "
                  "(p10 %+.2f, p50 %+.2f, p90 %+.2f)%s"
                  % (grant["verdict"], grant["delta"], unit, grant["project"],
                     grant["reach"], grant["peer_count"], grant["p10"],
                     grant["p50"], grant["p90"], mark))
        thin = [g for g in judged if g.get("verdict") == "thin"]
        if thin:
            print("   (thin: %d grant(s) with fewer than %d peers)"
                  % (len(thin), MIN_PEERS))

    print()
    print("families: %d   grants judged: %d   flagged: %d"
          % (len(rows), sum(len(j) for _f, j, _x in rows), flagged_total))
    print("report only: nothing written, and the exit code does not judge.")
    return flagged_total


def as_json(families: dict) -> str:
    out = {}
    for key, family in families.items():
        judged = judge(family)
        out[key] = {
            "context": family["context"],
            "operation": family["operation"],
            "grants": judged,
        }
    return json.dumps(out, indent=2, sort_keys=True)


def read_baseline(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def baseline_of(families: dict) -> dict:
    """Record exactly what the report judges, and nothing else.

    `report()` skips a family with nothing to judge -- every grant an
    operation it cannot compare, like `IncreaseToValue`. Recording those
    keys anyway left the baseline holding an entry the report can never
    produce, so its family count (35) disagreed with the printed one (34).
    A ratchet file whose counts disagree with its own report is how a
    number stops being checkable (notes row 106).
    """
    out = {}
    for key, family in families.items():
        judged = judge(family)
        if not judged:
            continue
        flagged = [g["project"] for g in judged
                   if g.get("verdict") in ("high", "low")]
        out[key] = {
            "context": family["context"],
            "operation": family["operation"],
            "flagged": len(flagged),
            "projects": sorted(flagged),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true",
                        help="machine-readable output")
    parser.add_argument("--baseline", default=None, metavar="FILE",
                        help="mark flags that are not in this baseline as NEW")
    parser.add_argument("--write-baseline", default=None, metavar="FILE",
                        help="record today's flags to this file")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    context = bundle_module.Context()
    families = build(context)

    if args.write_baseline:
        payload = baseline_of(families)
        with open(args.write_baseline, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        print("baseline written: %s (%d families)" % (args.write_baseline,
                                                      len(payload)))
        return 0
    if args.json:
        print(as_json(families))
        return 0
    report(families, read_baseline(args.baseline) if args.baseline else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
