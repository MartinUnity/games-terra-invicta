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
