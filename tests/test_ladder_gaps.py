"""`tiv rungs`: does a family start where its rung number says it does?

The author's probe after finding a lone "Aquatic Wealth Mk4": a rung
number is a promise that the earlier rungs exist. Two things are worth
testing — that the four spellings the tree uses are read as the same mark,
and that the shipped families do not grow new offenders without someone
recording them.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analysis" / "ladder_gaps.py"
BASELINE = REPO / "data" / "rungs-baseline.json"


@pytest.fixture(scope="module")
def gaps():
    spec = importlib.util.spec_from_file_location(
        "ladder_gaps_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_four_spellings_read_as_one_mark(gaps):
    """The tree writes rungs four ways; all four have to land on a number.

    Measured across the mod when the rung rule was written: 98 as "Mk3", 32 as
    a roman numeral, 29 with no mark at all and 2 as "Version Three".
    """
    assert gaps.split("Aquatic Wealth Mk4") == ("aquatic wealth", 4)
    assert gaps.split("Quantum Flux Accelerator Mk. 5") == (
        "quantum flux accelerator", 5)
    assert gaps.split("Twinspire Mk2") == ("twinspire", 2)
    assert gaps.split(
        "Mission Control Usage Masked - Advanced") == (
            "mission control usage masked", 3)
    assert gaps.split("Resonant Turret Mk3") == ("resonant turret", 3)


def test_an_unmarked_name_belongs_to_no_family(gaps):
    """No mark is the base game's own convention for the first rung.

    Reading "Aquatic Vein" as rung 1 would invent a ladder out of every name
    in the mod and bury the real offenders.
    """
    assert gaps.split("Aquatic Vein") is None
    assert gaps.split("") is None
    assert gaps.split("Mk4") is None


def test_punctuation_is_not_part_of_a_stem(gaps):
    """`Cascade Extraction Metals` / `Cascade Extraction: Metals`: one family.

    The mod ships both spellings, written by two different passes. Without
    folding the colon they look like two honest ladders instead of one ladder
    with a hole -- which is the defect the report exists to find.
    """
    flat = gaps.split("Cascade Extraction Metals Mk1")
    colon = gaps.split("Cascade Extraction: Metals Mk2")
    assert flat[0] == colon[0]
    assert (flat[1], colon[1]) == (1, 2)


def test_a_technology_and_its_project_may_share_a_rung(gaps, monkeypatch):
    """Three Quantum Cascade Drive pairs ship that way on purpose (row 60)."""
    shown = {
        "TIProjectTemplate": {"Project_X_Mk1": "X Mk1"},
        "TITechTemplate": {"X_Mk1": "X Mk1"},
        "base:TIProjectTemplate": {},
        "base:TITechTemplate": {},
    }

    def fake_names(directory, template):
        # `BASE` is "Game-ModsDir-Localization", so match the path exactly:
        # "Mods" is a substring of it.
        key = template if directory == gaps.MODS else "base:" + template
        return shown.get(key, {})

    monkeypatch.setattr(gaps, "display_names", fake_names)
    assert gaps.rows() == [], "a tech and its project are not a duplicate rung"


def test_a_hole_is_reported_with_the_rung_that_is_missing(gaps, monkeypatch):
    shown = {"TIProjectTemplate": {
        "Project_Y_Mk1": "Y Mk1", "Project_Y_Mk4": "Y Mk4"}, }

    def fake_names(directory, template):
        return shown.get(template, {}) if directory == gaps.MODS else {}

    monkeypatch.setattr(gaps, "display_names", fake_names)
    rows = gaps.rows()
    assert len(rows) == 1
    assert rows[0]["stem"] == "y"
    assert rows[0]["problem"] == "missing 2, 3"


def test_no_new_orphan_family_appears_without_a_recorded_decision():
    """A ratchet, like the lint baseline: the count may fall, never rise.

    Recording a new offender is a deliberate `tiv rungs --record`, so a family
    that slips in with a hand-added entry fails here instead of shipping.
    """
    recorded = set(json.loads(BASELINE.read_text(encoding="utf-8")))
    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--json"],
        cwd=REPO, capture_output=True, text=True, timeout=120,
    )
    assert out.returncode == 0, out.stderr[-800:]
    stems = {row["stem"] for row in json.loads(out.stdout)}
    new = sorted(stems - recorded)
    assert not new, (
        "numbered families with a rung missing at the start or in the middle, "
        f"not in {BASELINE.name}: {new}. Renumber the entry, or run "
        "`tiv rungs --record data/rungs-baseline.json` if it is accepted."
    )
    gone = sorted(recorded - stems)
    assert not gone, (
        f"{gone} no longer offend, so the baseline is stale: "
        "`tiv rungs --record data/rungs-baseline.json` lowers it"
    )
