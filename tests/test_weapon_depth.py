"""A weapon-damage bonus has to arrive when the player has earned it.

The families ship a ladder of rungs (1.03/1.05/1.10/1.15/1.20, plus magnetic's
1.50) and which project carried which rung was effectively random: a project
offered at 6,819 of prerequisite cost granted +20% while one at depth 11
granted +10%. These tests hold the repaired order in place and hold the write
behind its flag.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import MODS, REPO

ANALYSIS = REPO / "scripts" / "analysis"


@pytest.fixture(scope="module")
def depth_module():
    sys.path.insert(0, str(ANALYSIS))
    import weapon_depth

    return weapon_depth


@pytest.fixture(scope="module")
def grants(depth_module):
    """`{family: [(cost_to_reach, project, value)]}`, in reach order."""
    context = depth_module.bundle_module.Context()
    effects = depth_module.load_effects()
    import json

    with open(MODS / "TIProjectTemplate.json", encoding="utf-8-sig") as handle:
        projects = json.load(handle)
    out = {}
    for family in depth_module.FAMILIES:
        rows = []
        for name, _effect, value in depth_module.grants_of(
            projects, effects, family
        ):
            facts = context.bundle(name)
            rows.append((facts.get("cost_to_reach") or 0, name, value))
        rows.sort()
        out[family] = rows
    return out


@pytest.mark.parametrize(
    "family",
    [
        "ShipConvMissileDamage",
        "ShipLaserDamage",
        "ParticleLaserDamage",
        "ShipMagDamage",
    ],
)
def test_shipped_grants_never_pay_less_for_more_reach(grants, family):
    """The bonus a family grants must not fall as the reach grows.

    Equal rungs are fine and unavoidable -- a family has five rungs and up to
    twenty-nine grants -- but an inversion means a player who spent more was
    offered less, which is the bug this pass exists to close.
    """
    rows = grants[family]
    assert rows, f"{family} grants nothing"
    offenders = [
        (before[1], before[0], before[2], after[1], after[0], after[2])
        for before, after in zip(rows, rows[1:])
        if after[2] < before[2]
    ]
    assert not offenders, (
        "deeper project grants less: "
        + "; ".join(
            f"{a} ({ar} -> +{round((av - 1) * 100)}%) then "
            f"{b} ({br} -> +{round((bv - 1) * 100)}%)"
            for a, ar, av, b, br, bv in offenders
        )
    )


def run_tiv(command, *args, timeout=120):
    return subprocess.run(
        [sys.executable, str(REPO / "scripts" / "tiv.py"), command, *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def digest_mods() -> dict[str, str]:
    return {
        str(path.relative_to(MODS)): hashlib.sha256(path.read_bytes())
        .hexdigest()
        for path in sorted(MODS.rglob("*"))
        if path.is_file()
    }


def test_bare_run_reports_and_writes_nothing():
    """The command is an analyser first: no flag, no write.

    It is registered as a read-only command, so the harness's own
    "writing commands must refuse a bare run" test skips it. This is the
    check that keeps that exemption honest.
    """
    before = digest_mods()
    proc = run_tiv("analyze-weapon-depth")
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    assert "dry run: nothing written" in proc.stdout
    assert digest_mods() == before


def test_write_is_idempotent_on_the_shipped_data():
    """A second pass must have nothing to do, and must not rewrite the file.

    Reach and rung assignments are one-to-one, so a correct state is a fixed
    point: if `--write` found work here, the shipped data was out of order or
    the rule disagrees with what was committed.
    """
    path = MODS / "TIProjectTemplate.json"
    before = path.read_bytes()
    proc = run_tiv("analyze-weapon-depth", "--write")
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    assert "nothing to write" in proc.stdout, proc.stdout[-1500:]
    assert path.read_bytes() == before


def test_the_report_names_every_family_and_its_total(grants):
    """The table is the artefact a maintainer reads, so it must be complete."""
    proc = run_tiv("analyze-weapon-depth")
    assert proc.returncode == 0
    product_checks = {
        "ShipConvMissileDamage": 40.28,
        "ShipLaserDamage": 44.08,
        "ParticleLaserDamage": 45.48,
        "ShipMagDamage": 47.77,
    }
    for family in grants:
        assert family in proc.stdout
        product = 1.0
        for _reach, _name, value in grants[family]:
            product *= value
        assert round(product, 2) == pytest.approx(
            product_checks[family], abs=0.01
        ), f"{family} total moved: x{product:.2f}"
        assert f"x{product_checks[family]:.2f}" in proc.stdout


def test_the_script_is_reachable_from_the_front_door():
    proc = run_tiv("help")
    assert "analyze-weapon-depth" in proc.stdout
    assert Path(ANALYSIS / "weapon_depth.py").is_file()
