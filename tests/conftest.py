"""Shared fixtures for the LongWar harness.

Every fixture loads the REAL data from Mods/ -- never a hand-built
stand-in. The template's rule applies: a fixture that merely "looks
like" the mod is the bug class that only ships broken.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MODS = REPO / "Mods"
LOC = MODS / "Localization" / "en"
BASE = REPO / "Game-ModsDir"
BASE_LOC = REPO / "Game-ModsDir-Localization"
# Game-ModsDir is .../TerraInvicta_Data/StreamingAssets/Templates, so the
# install root is three levels up and its DLCs sit beside the base data.
# `.resolve()` is required, not decorative: Game-ModsDir is a SYMLINK, and
# `parents` of a symlink path walks the link's location in the repo, not
# the game install (notes row 29).
GAME_ROOT = BASE.resolve().parents[2]
DLC_ROOT = GAME_ROOT / "DLC_Content"


def load_json(path: Path):
    """Read a mod/base JSON file.

    `utf-8-sig` is deliberate: it tolerates a BOM if an editor ever adds
    one, and behaves identically when there is none (notes row 7).
    """
    return json.loads(path.read_text(encoding="utf-8-sig"))


def parse_loc(path: Path) -> dict[str, str]:
    """Parse a flat `<Template>.<field>.<dataName>=value` .en file."""
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value
    return out


@pytest.fixture(scope="session")
def projects() -> list[dict]:
    return load_json(MODS / "TIProjectTemplate.json")


@pytest.fixture(scope="session")
def project_names(projects) -> set[str]:
    return {p["dataName"] for p in projects}


@pytest.fixture(scope="session")
def mod_techs() -> set[str]:
    return {t["dataName"] for t in load_json(MODS / "TITechTemplate.json")}


@pytest.fixture(scope="session")
def base_projects() -> list[dict]:
    path = BASE / "TIProjectTemplate.json"
    if not path.exists():
        pytest.skip("base-game data absent: Game-ModsDir symlink not present")
    return load_json(path)


@pytest.fixture(scope="session")
def base_techs() -> set[str]:
    path = BASE / "TITechTemplate.json"
    if not path.exists():
        pytest.skip("base-game data absent: Game-ModsDir symlink not present")
    return {t["dataName"] for t in load_json(path)}


@pytest.fixture(scope="session")
def merged_projects(projects, base_projects) -> dict[str, dict]:
    """The effective project table the game builds.

    Base entries first, then the mod's *partial* overrides layered on top,
    because that is what the engine does (merge semantics, notes row 24).
    Validating raw mod entries would flag every partial override as
    incomplete, when in fact it inherits the rest.
    """
    out = {p["dataName"]: dict(p) for p in base_projects}
    for p in projects:
        out.setdefault(p["dataName"], {}).update(p)
    return out


@pytest.fixture(scope="session")
def prereq_namespace(
    project_names, mod_techs, base_projects, base_techs
) -> set[str]:
    """The four-part namespace a prereq may resolve against (notes row 3)."""
    return (
        project_names
        | mod_techs
        | {p["dataName"] for p in base_projects}
        | base_techs
    )


@pytest.fixture(scope="session")
def dlc_template_dirs() -> list[Path]:
    """Each DLC scenario's own Templates directory, if the DLC is installed.

    The base-game *and* its DLCs each carry a project/tech namespace: the
    DarkSkies scenarios overlay their own entries on top of
    `StreamingAssets/Templates` (notes row 18). The mod ships no DLC
    content, so this is only ever used to prove the mod does not *depend*
    on it -- a prereq pointing at a DLC-only project would be unresolvable
    for every player without that DLC.
    """
    if not DLC_ROOT.is_dir():
        return []
    return sorted(
        d for d in DLC_ROOT.glob("*/*_Scenario/Templates") if d.is_dir()
    )


@pytest.fixture(scope="session")
def dlc_names(dlc_template_dirs, prereq_namespace) -> set[str]:
    """dataNames that exist ONLY in a DLC, i.e. not in the base namespace.

    Empty when no DLC is installed, which makes the dependency test below
    vacuous rather than failing -- the harness must skip cleanly on a
    vanilla install.
    """
    found: set[str] = set()
    for d in dlc_template_dirs:
        for stem in ("TIProjectTemplate", "TITechTemplate"):
            path = d / f"{stem}.json"
            if not path.exists():
                continue
            for entry in load_json(path):
                name = entry.get("dataName")
                if name and name not in prereq_namespace:
                    found.add(name)
    return found
