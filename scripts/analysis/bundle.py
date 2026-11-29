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

SPECIFIER = re.compile(r"\{(\d+)\}")

# The fields a writer needs from each hardware template: what it costs to run,
# what it is for, and how strong it is. Everything else in those files is
# plumbing (icons, models, sounds) and only costs prompt room.
SIGNATURE_FIELDS = {
    "TIHabModuleTemplate": (
        "tier", "power", "crew", "specialRules", "specialRulesValue",
        "miningModifier", "baseMass_tons", "buildTime_Days",
    ),
    "TIGunTemplate": (
        "mount", "crew", "attackMode", "cooldown_s", "salvo_shots",
        "magazine", "ammoMass_kg", "muzzleVelocity_kps",
        "baseWeaponMass_tons",
    ),
    "TILaserWeaponTemplate": (
        "mount", "crew", "shotPower_MJ", "wavelength_nm", "cooldown_s",
        "baseWeaponMass_tons", "attackMode",
    ),
    "TIParticleWeaponTemplate": (
        "mount", "crew", "shotPower_MJ", "cooldown_s", "heatFraction",
        "baseWeaponMass_tons", "attackMode",
    ),
    "TIPlasmaWeaponTemplate": (
        "mount", "crew", "chargingEnergy_GJ", "cooldown_s", "magazine",
        "baseWeaponMass_tons", "attackMode",
    ),
    "TIMagneticGunTemplate": (
        "mount", "crew", "cooldown_s", "muzzleVelocity_kps", "magazine",
        "baseWeaponMass_tons", "attackMode",
    ),
    "TIMissileTemplate": (
        "mount", "crew", "deltaV_kps", "acceleration_g", "warheadClass",
        "salvo_shots", "baseWeaponMass_tons", "attackMode",
    ),
    "TIDriveTemplate": (
        "driveClassification", "thrust_N", "EV_kps", "efficiency",
        "flatMass_tons", "requiredPowerPlant",
    ),
    "TIPowerPlantTemplate": (
        "powerPlantClass", "maxOutput_GW", "efficiency", "crew",
    ),
    "TIShipArmorTemplate": (
        "density_kgm3", "xRayHalfValue_cm", "baryonicHalfValue_cm",
        "specialties",
    ),
    "TIShipHullTemplate": (
        "consTier", "length_m", "mass_tons", "crew", "noseHardpoints",
        "hullHardpoints", "internalModules", "maxOfficers",
        "structuralIntegrity",
    ),
    "TIRadiatorTemplate": (
        "radiatorType", "operatingTemp_K", "emissivity", "vulnerability",
    ),
    "TIHeatSinkTemplate": ("heatCapacity_GJ", "mass_tons", "crew"),
}

# Templates that are not entries to rename; they are context for one.
CONTEXT_TEMPLATES = tuple(SIGNATURE_FIELDS)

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
        # Hardware the mod defines, and which template it lives in: guns,
        # drives, hab modules and the rest carry their own player-visible text,
        # which the project/tech pass never touches (notes row 61).
        self.mod_hardware: dict[str, str] = {}
        for filename in sorted(os.listdir(MODS)):
            if not filename.endswith(".json"):
                continue
            template = filename[:-5]
            if template in ("TIProjectTemplate", "TITechTemplate",
                            "TIEffectTemplate"):
                continue
            for entry in self._entries(os.path.join(MODS, filename)):
                name = entry.get("dataName")
                if name:
                    self.mod_hardware.setdefault(name, template)
        self.loc = self._loc_map()
        self._hardware: dict[tuple[str, str], dict] = {}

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
        """Every `.en` in both localization trees, base first.

        Not just projects/techs/effects: the hardware templates carry the
        descriptions that explain what an unlocked module or weapon is for.
        Missing them is what let "feedstock handling" stand in for a module
        that reduces build cost (notes row 42).
        """
        out: dict[str, str] = {}
        for directory in (os.path.join(REPO_ROOT, "Game-ModsDir-Localization"),
                          os.path.join(MODS, "Localization", "en")):
            if not os.path.isdir(directory):
                continue
            for filename in sorted(os.listdir(directory)):
                if not filename.endswith(".en"):
                    continue
                out.update(
                    style_module.load_loc(os.path.join(directory, filename))
                )
        return out

    # -- names ---------------------------------------------------------
    def hardware(self) -> dict[tuple[str, str], dict]:
        """`{(template, dataName): entry}` for unlocked hardware."""
        if not self._hardware:
            for template in CONTEXT_TEMPLATES:
                filename = f"{template}.json"
                for directory in (BASE, MODS):
                    for entry in self._entries(
                        os.path.join(directory, filename)
                    ):
                        name = entry.get("dataName")
                        if name:
                            key = (template, name)
                            self._hardware.setdefault(key, {}).update(entry)
        return self._hardware

    def hardware_detail(self, template: str, name: str) -> dict:
        """What the unlocked hardware is, in the game's own words and numbers.

        This is the half the first bundle was missing: a project that unlocks
        the Automated Refinery module had nothing to say about it, so the
        model invented "feedstock handling" for a module that actually reduces
        the build cost of the hab's other modules (notes row 42).
        """
        entry = self.hardware().get((template, name), {})
        display = (
            self.loc.get(f"{template}.displayName.{name}")
            or entry.get("friendlyName")
            or entry.get("displayName")
            or name
        )
        description = self.loc.get(f"{template}.description.{name}")
        summary = self.loc.get(f"{template}.summary.{name}")
        stats = {}
        for field in SIGNATURE_FIELDS.get(template, ()):
            if field in entry:
                value = entry[field]
                if isinstance(value, (str, int, float, list)) and value != "":
                    stats[field] = value
        detail = {"template": template, "dataName": name, "name": display}
        if summary:
            detail["summary"] = summary
        if description:
            detail["description"] = description
        if stats:
            detail["stats"] = stats
        return detail

    def mod_names(self, hardware: bool = False) -> list[str]:
        """Every entry the mod itself defines, projects then techs.

        `hardware=True` adds the guns, drives, hab modules and other items the
        mod defines -- the ones whose own descriptions players read in the ship
        designer and the hab builder (notes row 61).
        """
        names = sorted(self.mod_projects) + sorted(self.mod_techs)
        if hardware:
            names += sorted(self.mod_hardware)
        return names

    def entry(self, name: str) -> dict | None:
        return self.projects.get(name) or self.techs.get(name)

    def kind(self, name: str) -> str | None:
        if name in self.projects:
            return "project"
        if name in self.techs:
            return "tech"
        if name in self.mod_hardware:
            return "hardware"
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
            if code == 13:
                return "<region>"
            # Anything else is a specifier we have not verified. Never leak a
            # raw placeholder into a prompt: the model would treat "{13}" as
            # content and the reviewer would have to notice it (notes row 42).
            return "<value>"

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
        head = f"{operation}"
        if isinstance(value, (int, float)):
            head += f" {value:g}"
        return f"[{head}] {text or 'no description'}"

    @staticmethod
    def humanise(token: str) -> str:
        """`MiningNoblesBonus` -> `mining nobles bonus`.

        Contexts are how the engine routes an effect. They are useful context
        and terrible prose: one draft listed seven of them in a row, because
        they looked like ordinary words ("volatile extraction, military
        production, metals optimization" -- notes row 42).
        """
        spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", token or "")
        return spaced.replace("_", " ").lower().strip()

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

    def hardware_bundle(self, name: str, max_chars: int = 24000) -> dict:
        """What a gun, drive or hab module needs: its own facts, and its owner.

        Hardware is the entry *itself*, not a project about one, so the bundle
        is its stats, the project that unlocks it, and its siblings --
        enough to name a machine and say what it does in play without inventing
        a laboratory story (notes row 61).
        """
        template = self.mod_hardware.get(name)
        if not template:
            return {"kind": "hardware", "known": False, "dataName": name}
        entry = self.hardware().get((template, name), {})
        current = {
            "displayName": (
                self.loc.get(f"{template}.displayName.{name}")
                or entry.get("friendlyName")
            ),
            "description": (
                self.loc.get(f"{template}.description.{name}")
                or entry.get("description")
            ),
        }
        stats = {}
        for field in SIGNATURE_FIELDS.get(template, ()):
            value = entry.get(field)
            if value not in (None, "", []):
                stats[field] = value
        bundle = {
            "kind": "hardware",
            "name_rule": self._ladder_rule(name),
            "template": template,
            "dataName": name,
            "known": True,
            "current": current,
            "stats": stats,
            "description_needed": True,
            "prereqs": [],
            "unlocks": [],
            "effects": [],
        }
        project = entry.get("requiredProjectName")
        if project:
            bundle["unlocked_by"] = {
                "dataName": project,
                "name": self.in_game_name(project) or project,
            }
        siblings = [
            other for other in sorted(self.mod_hardware)
            if other != name and self.mod_hardware[other] == template
            and self._stem(other) == self._stem(name)
        ][:4]
        if siblings:
            bundle["siblings"] = [
                {"dataName": other,
                 "name": self.loc.get(f"{template}.displayName.{other}")}
                for other in siblings
            ]
        return bundle

    def bundle(self, name: str) -> dict:
        entry = self.entry(name)
        if entry is None:
            return {"dataName": name, "known": False}
        graph = self.graph
        prereqs = [
            {
                "name": self.in_game_name(p) or p,
                "kind": self.kind(p) or "unknown",
                "summary": self._summary_of(p),
            }
            for p in entry.get("prereqs") or []
        ]
        unlocks = []
        for successor in graph.unlocks(name):
            if "." in successor:  # TI<X>Template.<dataName>
                template, entry_name = successor.split(".", 1)
                unlocks.append(self.hardware_detail(template, entry_name))
            else:
                entry_out = {
                    "kind": self.kind(successor) or "unknown",
                    "name": self.in_game_name(successor) or successor,
                }
                # A summary per successor is context, but a project that
                # unlocks thirty region programmes turns that context into a
                # list the model will happily recite ("diamond exploitation,
                # ecosystem adaptation, ..." -- notes row 42). Only a short
                # successor list gets prose; a long one gets names.
                if len(graph.unlocks(name)) <= 3:
                    entry_out["summary"] = self._summary_of(successor)
                unlocks.append(entry_out)
        effects = [self.describe_effect(e) for e in entry.get("effects") or []]
        affects = sorted({
            self.humanise(context)
            for effect in entry.get("effects") or []
            for context in (self.effects.get(effect) or {}).get(
                "contexts") or []
        })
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
            "affects": affects,
            "family": [
                {"name": self.in_game_name(sibling) or sibling,
                 "depth": graph.depth(sibling),
                 "summary": self._summary_of(sibling)}
                for sibling in self.family(name)
            ],
            "description_needed": style_module.description_needed(
                [u["name"] for u in unlocks], effects
            ),
            "current": self._current(name),
        }

    def one_line(self, name: str, limit: int = 220) -> str | None:
        """A short "what is this" for a related entry, project or tech."""
        return self._summary_of(name, limit)

    def text_of(self, name: str, field: str = "description") -> str | None:
        template = "TITechTemplate" if self.kind(name) == "tech" \
            else "TIProjectTemplate"
        text = self.loc.get(f"{template}.{field}.{name}")
        return text.strip() if text else None

    def category_examples(self, category: str | None, limit: int = 3,
                          min_chars: int = 150) -> list[dict]:
        """Base-game entries from the same category, with their real prose.

        The two generic exemplars teach the voice; these teach what a
        Materials or Xenology entry sounds like specifically. Base game only:
        the mod's own text is what we are replacing.
        """
        if not category:
            return []
        found = []
        for name in self.projects:
            if name in self.mod_projects:
                continue
            entry = self.projects[name]
            if entry.get("techCategory") != category:
                continue
            description = self.text_of(name, "description")
            if not description or len(description) < min_chars:
                continue
            found.append({
                "name": self.in_game_name(name) or name,
                "summary": self.one_line(name, 160),
                "description": description[:1200],
            })
            if len(found) >= limit:
                break
        return found

    def contexts_of(self, name: str) -> set[str]:
        entry = self.entry(name) or {}
        return {
            context
            for effect in entry.get("effects") or []
            for context in (self.effects.get(effect) or {}).get(
                "contexts") or []
        }

    def context_examples(self, name: str, limit: int = 3) -> list[dict]:
        """Base-game entries whose effects touch the same systems.

        Written prose is scarce (57 base descriptions across 7 categories), so
        on top of the category sample this adds same-domain *summaries*, which
        exist for 754 entries: the short form is most of what a writer needs to
        sound native to a domain.
        """
        wanted = self.contexts_of(name)
        if not wanted:
            return []
        found = []
        for other in self.projects:
            if other in self.mod_projects or other == name:
                continue
            if not self.contexts_of(other) & wanted:
                continue
            summary = self.one_line(other, 160)
            if not summary:
                continue
            found.append({
                "name": self.in_game_name(other) or other,
                "summary": summary,
                "description": (self.text_of(other) or "")[:600] or None,
            })
            if len(found) >= limit:
                break
        return found

    def peer_examples(self, name: str, limit: int = 3) -> list[dict]:
        """Comparable entries (same category, neighbouring depth/cost)."""
        out = []
        for peer in self.graph.peers(name)[:limit]:
            out.append({
                "name": self.in_game_name(peer) or peer,
                "depth": self.graph.depth(peer),
                "cost": (self.entry(peer) or {}).get("researchCost"),
                "summary": self.one_line(peer, 160),
            })
        return out

    def chain(self, name: str, up: int = 2, down: int = 2) -> dict:
        """What leads here and what leaves here, two hops each way.

        The point is progression: a tier-3 entry that unlocks the tier-4 one
        should read like a step, and a step needs to know what came before.
        """
        def walk(start: str, hops: int, direction: str) -> list[list[dict]]:
            levels: list[list[dict]] = []
            frontier = [start]
            seen = {start}
            for _ in range(hops):
                nxt = []
                layer = []
                for node in frontier:
                    edges = []
                    if direction == "up":
                        entry = self.entry(node) or {}
                        edges = [p for p in entry.get("prereqs") or []]
                    else:
                        edges = [
                            u for u in self.graph.unlocks(node)
                            if "." not in u
                        ]
                    for edge in edges:
                        if edge in seen:
                            continue
                        seen.add(edge)
                        nxt.append(edge)
                        layer.append({
                            "name": self.in_game_name(edge) or edge,
                            "summary": self.one_line(edge, 140),
                        })
                if layer:
                    levels.append(layer)
                frontier = nxt
                if not frontier:
                    break
            return levels

        return {"up": walk(name, up, "up"), "down": walk(name, down, "down")}

    def _summary_of(self, name: str, limit: int = 220) -> str | None:
        """What a related entry is, one line, for context not copy."""
        template = "TITechTemplate" if self.kind(name) == "tech" \
            else "TIProjectTemplate"
        text = self.loc.get(f"{template}.summary.{name}")
        if not text:
            return None
        text = text.strip()
        return text if len(text) <= limit else text[: limit - 3] + "..."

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

    def rich_bundle(self, name: str, max_chars: int = 24000) -> dict:
        """Everything we can cheaply tell a writer about one entry.

        Layers, cheapest-to-cache first (the prompt puts the constant preamble
        before this, so the endpoint's prefix cache absorbs it):

        1. the base facts (`bundle`)
        2. same-category base-game entries, quoted, as local exemplars
        3. comparable entries at the same depth/cost, as peers
        4. the chain up and down, two hops, so progression reads as a step
        5. hardware detail for everything it unlocks, one hop further
        """
        base = self.bundle(name)
        if not base.get("known"):
            return base
        rich = dict(base)
        examples = self.category_examples(base["category"])
        if len(examples) < 2:
            examples += self.context_examples(name)
        rich["category_examples"] = examples
        rich["peers"] = self.peer_examples(name)
        rich["chain"] = self.chain(name)

        hardware_hops = []
        for unlock in base["unlocks"]:
            template = unlock.get("template")
            data_name = unlock.get("dataName")
            if not template or not data_name:
                continue
            entry = self.hardware().get((template, data_name), {})
            further = [
                u for u in self.graph.unlocks(data_name) if u != name
            ]
            hardware_hops.append({
                "name": unlock.get("name"),
                "enables": [
                    self.in_game_name(other) or other for other in further[:6]
                ],
                "upgrade_of": entry.get("requiredProjectName"),
            })
        rich["hardware_chain"] = hardware_hops
        rich["name_rule"] = self.name_rule(name)

        # Budget: drop the least specific layers first rather than truncating
        # a sentence in the middle, so the prompt stays coherent.
        for key in ("category_examples", "peers", "hardware_chain"):
            while len(json.dumps(rich, ensure_ascii=False)) > max_chars:
                if not rich.get(key):
                    break
                rich[key] = rich[key][:-1]
        return rich

    def name_rule(self, name: str) -> dict:
        """Whether the name is decided by data, or up to the writer.

        Measured on the base game: of 246 projects that unlock exactly one
        hardware item, **214 carry that item's name verbatim** (11 contain it,
        21 differ). Consistency of hardware names is therefore a data rule, not
        a writing choice -- and asking a model to invent one is how the mod
        ended up with "25mm Light Rapid ETC Autocannon" unlocking a gun called
        "25mm Light Rapid Autocannon" (notes row 44).

        A ladder rung is the second such rule: 161 rungs drafted themselves
        into four marker styles at once (98 `Mk3`, 32 `IV`, 29 with no mark,
        2 `Turret. Version Three`), which is the inconsistency players report.
        The rung number is in the dataName, so the mark is data, not prose
        (notes row 71).
        """
        hardware = [
            u for u in self.graph.unlocks(name) if "." in u
        ]
        if len(hardware) != 1:
            return self._ladder_rule(name)
        template, data_name = hardware[0].split(".", 1)
        detail = self.hardware_detail(template, data_name)
        suggested = detail.get("name")
        if not suggested or suggested == data_name:
            return self._ladder_rule(name)
        clash = self.name_collision(name, suggested)
        if clash:
            return {
                "kind": "free",
                "note": f"the unlocked hardware is called {suggested!r}, but "
                        f"{clash} already uses that name -- choose carefully",
            }
        return {
            "kind": "hardware",
            "suggested": suggested,
            "reason": (
                f"it unlocks {suggested}, and in the base game 214 of 246 "
                "single-hardware projects use the item's own name"
            ),
        }

    LADDER = re.compile(
        r"[_-](?:T|lvl|L|Mk\s*_?)(?P<digit>\d+)\s*$"
        r"|[_-](?P<roman>I{1,3}|IV|V|VI|VII|VIII|IX|X)\s*$"
        r"|[_-](?P<word>One|Two|Three|Four|Five|Six)\s*$"
        # Closed-up form: "QuantumCoreFissionReactorI" has no separator, so the
        # numeral is only recognisable by the lowercase letter in front of it.
        r"|(?<=[a-z])(?P<joined>I{1,3}|IV|V|VI|VII|VIII|IX|X)$",
        re.IGNORECASE,
    )
    ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6,
             "VII": 7, "VIII": 8, "IX": 9, "X": 10,
             "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5,
             "SIX": 6}

    @classmethod
    def ladder_rung(cls, data_name: str) -> int | None:
        """Which rung of a numbered family this dataName is, if any.

        Read from the dataName because that is where the author recorded
        it: _T3, _lvl2, _Mk_II and _Two are rungs 3, 2, 2 and 2.
        """
        match = cls.LADDER.search(data_name or "")
        if not match:
            return None
        if match.group("digit"):
            return int(match.group("digit"))
        numeral = match.group("roman") or match.group("joined")
        if numeral:
            return cls.ROMAN[numeral.upper()]
        return cls.ROMAN[match.group("word").upper()]

    def _ladder_rule(self, name: str) -> dict:
        """The mark a rung must carry, or free when it is not a rung.

        Rung 0 is deliberately unmarked: the base game's first tier carries
        no designation, so requiring Mk0 would invent a label the game
        never uses.
        """
        rung = self.ladder_rung(name)
        if not rung:
            return {"kind": "free"}
        return {
            "kind": "ladder",
            "mark": f"Mk{rung}",
            "reason": (
                f"it is rung {rung} of a numbered family, and the rung "
                "number lives in its dataName; 161 rungs drafted "
                "themselves into four marker styles before this became a "
                "rule"
            ),
        }

    TRAILING = re.compile(
        r"\s+[-\u2013\u2014]\s+[^-]*$"      # " - Advanced Targeting"
        r"|\s*[,:.]?\s*Version\s+\w+$"     # "Version Three"
        r"|\s*,?\s*(?:Mk\.?\s*)?(?:\d+|I{1,3}|IV|V|VI|VII|VIII|IX|X)$",
        re.IGNORECASE,
    )

    def derive_rung_name(self, name: str, shown: str) -> str:
        """The rung name the data asks for, whatever the draft wrote.

        A rung's mark is in the dataName, so the writer cannot get it wrong
        on purpose -- but it can repeat what the mod already shipped: 16
        drafts kept a roman numeral and 6 kept a template clause after the
        mark ("Proto Plasma Array Mk5 - Advanced Targeting"). Neither is a
        writing decision, so the door derives the name instead of paying a
        model to lose the same argument twice (notes row 74).
        """
        rung = self.ladder_rung(name)
        if not rung or self.kind(name) == "hardware":
            # Hardware puts its type after the mark ("Twinspire Mk1 Hull"),
            # so where the mark goes is not derivable from a suffix.
            return shown
        mark = f"Mk{rung}"
        stem = (shown or "").strip()
        while True:
            trimmed = self.TRAILING.sub("", stem).strip()
            if not trimmed or trimmed == stem:
                break
            stem = trimmed
        return f"{stem} {mark}".strip() if stem else shown

    def name_collision(self, name: str, proposed: str) -> str | None:
        """Another entry already shown under this name?

        Two modules in the mod are both close to "Small ... Refining Module",
        so the derived name needs a guard: a duplicate shown twice in the
        research list is worse than an imperfect unique one.
        """
        target = re.sub(r"[^a-z0-9]+", " ", proposed.lower()).strip()
        # Same kind only: a technology and the project that unlocks it share a
        # name on purpose here (three Quantum Cascade Drive pairs), while
        # within one kind the mod has no duplicates at all (notes row 60).
        pool = (
            sorted(self.mod_projects) if self.kind(name) == "project"
            else sorted(self.mod_techs)
        )
        for other in pool:
            if other == name:
                continue
            shown = self.loc.get(
                f"TIProjectTemplate.displayName.{other}"
            ) or self.loc.get(f"TITechTemplate.displayName.{other}")
            if shown and re.sub(
                r"[^a-z0-9]+", " ", shown.lower()
            ).strip() == target:
                return other
        return None

    def grade(self, name: str, bundle: dict,
              candidate: dict) -> list[dict]:
        """Grade one draft. The single place the gate's flags are decided.

        Shape follows the kind: hardware shows no summary and gets one
        sentence, a project gets a summary and 2-3 paragraphs. Two copies of
        this decision meant the live run judged hardware by project rules and
        failed 5 correct entries with `S1`/`D2` while `recheck` passed them
        (notes row 65).
        """
        hardware = bundle.get("kind") == "hardware"
        problems = style_module.check(
            candidate.get("displayName"),
            candidate.get("summary"),
            candidate.get("description"),
            facts=self.facts_text(bundle),
            description_required=(
                bundle.get("description_needed", False)
                or bundle.get("kind") == "tech"
            ),
            summary_required=not hardware,
            shape="line" if hardware else "prose",
        )
        proposed = (candidate.get("displayName") or "").strip()
        # Derived, not read: a draft recorded before this rule existed stores
        # `name_rule: free`, and the rung is in the dataName either way. A rung
        # also outranks the hardware-name rule, because the mark has to be on
        # every rung whether or not the item underneath carries one.
        rule = self._ladder_rule(name)
        if rule.get("kind") != "ladder":
            rule = bundle.get("name_rule") or rule
        mark = rule.get("mark") if rule.get("kind") == "ladder" else None
        # A project's rung mark ends its name ("Cascade Extraction: Metals
        # Mk3"), but hardware puts the item's type after it ("Twinspire Mk1
        # Hull"), so hardware only has to contain the mark.
        pattern = (
            rf"\b{re.escape(mark)}$"
            if mark and bundle.get("kind") != "hardware"
            else rf"\b{re.escape(mark)}\b" if mark else None
        )
        if pattern and not re.search(pattern, proposed or "", re.IGNORECASE):
            # The rung number is recorded in the dataName, so this is a data
            # rule like the hardware name, not a matter of taste: 80 rungs had
            # drifted into "IV", "Version Three" or no mark at all (notes row
            # 71).
            problems.append({
                "rule": "N10",
                "message": (
                    f"a ladder rung ends with {mark}; the rung number comes "
                    "from the dataName, not from the writer"
                ),
            })
        clash = self.name_collision(name, proposed) if proposed else None
        if clash:
            problems.append({
                "rule": "N9",
                "message": f"displayName is already used by {clash}",
            })
        # N12: a name states what the thing *is*; it may not be the label of
        # the bonus it grants. Five project names were the effect underneath
        # them ("Ship Laser Damage", "Particle Laser Damage"), which is also
        # why the five mis-assigned magnetic projects were renamed (v2.44.0)
        # -- a name taken from an effect follows the effect when it moves.
        named_after = self.effect_label_clash(proposed, bundle.get("affects"))
        if named_after:
            problems.append({
                "rule": "N12",
                "message": (
                    f"displayName is the label of an effect it grants "
                    f"({named_after!r}); name the thing, not the bonus"
                ),
            })
        return problems

    def effect_label_clash(self, proposed: str,
                           affects: list[str] | None) -> str | None:
        """Which granted effect label this name is, if it is one."""
        folded = style_module.fold_name(proposed)
        if not folded:
            return None
        wanted = style_module.effect_label(folded)
        for label in affects or []:
            candidate = style_module.fold_name(label)
            if candidate and style_module.effect_label(candidate) == wanted:
                return label
        return None

    def recheck(self, item: dict) -> list[dict]:
        """Grade a stored draft under the rules as they are *now*.

        A run records the verdict its gate gave at the time. The rules move --
        `N7`, `N8` and the `T4` own-name allowance all arrived after the first
        bulk entries were graded -- so "how much residue is left" has to be
        asked of today's gate, not of a verdict written this morning.
        """
        return self.grade(
            item.get("dataName"), item.get("bundle") or {},
            item.get("candidate") or {},
        )

    def facts_text(self, bundle: dict) -> str:
        """Every number a truthful entry may quote, as one string."""
        parts = [
            str(bundle.get("research_cost") or ""),
            str(bundle.get("depth") or ""),
            str(bundle.get("cost_to_reach") or ""),
        ]
        parts += [f"{p['name']} {p['kind']}" for p in bundle["prereqs"]]
        owner = bundle.get("unlocked_by") or {}
        if owner.get("name"):
            parts.append(f"{owner['name']} project")
        for value in (bundle.get("stats") or {}).values():
            parts.append(str(value))
        for unlock in bundle["unlocks"]:
            parts.append(f"{unlock.get('kind')} {unlock.get('name')}")
            parts.append(unlock.get("summary") or "")
            parts.append(unlock.get("description") or "")
            for value in (unlock.get("stats") or {}).values():
                parts.append(f"{value}")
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
