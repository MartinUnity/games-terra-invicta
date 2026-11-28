"""Shared loading for the read-only analysis scripts.

The cost columns in these reports were all zero for base-game entries: each
script read `researchCost` from `Mods/TIProjectTemplate.json` alone, and a
base-game heat sink's `requiredProjectName` is a base-game project that the
mod never defines. The fix is the same merge the engine performs and the
harness validates (notes row 24): base projects first, then the mod's partial
overrides layered on top.
"""

from __future__ import annotations

import json
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODS_DIR = os.path.join(REPO_ROOT, "Mods")
BASE_TEMPLATES = os.path.join(REPO_ROOT, "Game-ModsDir")


def load_json(path):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def load_project_costs() -> dict[str, int]:
    """`{project dataName: researchCost}` for the merged table.

    Base first, mod overrides second, so an overridden project is priced at
    what the game will actually charge.

    Only positive costs are returned. Two base-game projects carry
    `researchCost: -1` (`Project_AlienMasterProject`,
    `Project_AlienAdvancedMasterProject`) as the game's "not researchable by
    the player" sentinel; a cost-benefit ratio against -1 is nonsense, so
    those are treated as unknown and the reports leave their cost blank.
    """
    costs: dict[str, int] = {}
    for directory in (BASE_TEMPLATES, MODS_DIR):
        path = os.path.join(directory, "TIProjectTemplate.json")
        if not os.path.exists(path):
            continue
        for entry in load_json(path):
            name = entry.get("dataName")
            if not name:
                continue
            cost = entry.get("researchCost")
            if not isinstance(cost, int) or cost <= 0:
                continue
            costs[name] = cost
    return costs
