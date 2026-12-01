"""A weapon-damage bonus has to arrive when the player has earned it.

A family cuts its grants into reach bands and every band's bonus doubles the
band below it, with the multiplier fitted so the family's stack is what it was.
The failure these tests guard against is the one the mod shipped: a project
offered at 6,819 of prerequisite cost granting +20% while one at depth 11
granted +10%, i.e. less for more.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import MODS, REPO

ANALYSIS = REPO / "scripts" / "analysis"

BANDS = (10_000, 50_000, 150_000, 300_000)
# The stack each family ships, re-recorded per pass. v3.4.0 moved these: #44
# re-pointed 11 damage programmes at a cheaper parent, so their `cost_to_reach`
# fell (Kinetic Amplifier 48,101 -> 12,653), which moves the band they land in
# and so the fit. Still within the 5% the drift assertion below allows.
TOTALS = {
    "ShipConvMissileDamage": 39.28,
    "ShipLaserDamage": 44.66,
    "ParticleLaserDamage": 46.83,
    "ShipMagDamage": 48.25,
}
# What each family shipped before the pass, for the drift assertion below.
BEFORE = {
    "ShipConvMissileDamage": 40.28,
    "ShipLaserDamage": 44.08,
    "ParticleLaserDamage": 45.48,
    "ShipMagDamage": 47.77,
}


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


@pytest.mark.parametrize("family", sorted(TOTALS))
def test_shipped_grants_never_pay_less_for_more_reach(grants, family):
    """The bonus must not fall as the reach grows."""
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


@pytest.mark.parametrize("family", sorted(TOTALS))
def test_one_reach_band_means_one_rung(grants, family):
    """Two projects in the same band must grant the same bonus.

    This is what makes the ladder a rule rather than a per-project judgement:
    the rung follows from the band alone.
    """
    seen: dict[int, float] = {}
    for reach, name, value in grants[family]:
        band = sum(1 for edge in BANDS if reach >= edge)
        if band in seen:
            assert seen[band] == value, (
                f"{family} band {band} grants {seen[band]} and {value} "
                f"({name})"
            )
        seen[band] = value


@pytest.mark.parametrize("family", sorted(TOTALS))
def test_each_band_doubles_the_one_below(grants, family):
    """The curve is a doubling ladder: that is where the slope comes from."""
    rungs = {}
    for reach, _name, value in grants[family]:
        rungs[sum(1 for edge in BANDS if reach >= edge)] = value
    ordered = [rungs[band] for band in sorted(rungs)]
    for low, high in zip(ordered, ordered[1:]):
        ratio = (high - 1) / (low - 1)
        # Whole-percent rungs cannot hold the ratio exactly: rounding a +3%
        # band down to +2% is a 1.5x error on the *step*, not on the bonus.
        assert 1.6 <= ratio <= 2.5, (
            f"{family} steps {low} -> {high} do not double"
        )


@pytest.mark.parametrize("family", sorted(TOTALS))
def test_the_family_stack_is_what_it_was(grants, family):
    """The ordering changed; the power level did not.

    Banding by reach without fitting is a 60-85% nerf (backlog #35(f)), which
    is why the multiplier is fitted per family. 5% is the width of the fit,
    against a stack of x40-48.
    """
    product = 1.0
    for _reach, _name, value in grants[family]:
        product *= value
    assert product == pytest.approx(TOTALS[family], abs=0.01)
    assert abs(product / BEFORE[family] - 1) < 0.05


def test_bare_run_reports_and_writes_nothing():
    """The command is an analyser first: no flag, no write.

    It is registered as a read-only command, so the harness's own "writing
    commands must refuse a bare run" test skips it. This is the check that
    keeps that exemption honest.
    """
    before = digest_mods()
    proc = run_tiv("analyze-weapon-depth")
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    assert "dry run: nothing written" in proc.stdout
    assert digest_mods() == before


def test_write_is_a_fixed_point_on_the_shipped_data():
    """A second pass must have nothing to do, and must not rewrite a file."""
    before = digest_mods()
    proc = run_tiv("analyze-weapon-depth", "--write")
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1500:]
    assert "nothing to write" in proc.stdout, proc.stdout[-1500:]
    assert digest_mods() == before


def test_the_script_is_reachable_from_the_front_door():
    proc = run_tiv("help")
    assert "analyze-weapon-depth" in proc.stdout
    assert Path(ANALYSIS / "weapon_depth.py").is_file()
