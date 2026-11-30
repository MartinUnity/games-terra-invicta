"""`tiv retarget-prereqs`: a gate is replaced only by the same subject.

The tool writes prerequisites, so the thing worth testing is not the walk but
the *set* of edges it plans: which candidate a row is allowed to pick, what it
refuses to guess, and the one case where two correct-looking answers would
deadlock the graph. `plan` is pure for exactly this reason — the tests hand it
literals instead of the mod.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
import pytest

from conftest import MODS, REPO

SCRIPT = REPO / "scripts" / "mods" / "retarget_prereqs.py"
PROJECTS = MODS / "TIProjectTemplate.json"


@pytest.fixture(scope="module")
def retarget_module():
    sys.path.insert(0, str(REPO / "scripts" / "analysis"))
    sys.path.insert(0, str(REPO / "scripts" / "mods"))
    spec = importlib.util.spec_from_file_location(
        "retarget_prereqs_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def row(name, effects, gates=("Part_Drive",), cost=500, reach=9_000):
    return {
        "dataName": name,
        "displayName": name.removeprefix("Project_"),
        "category": "Materials",
        "cost": cost,
        "cost_to_reach": reach,
        "effects": list(effects),
        "hardware_gates": list(gates),
        "hardware_only": True,
        "worst_gate": {"dataName": gates[0] if gates else None,
                       "cost": 2_000, "share_of_walk": 0.4},
        "deep_gate": True,
    }


def candidate(name, words):
    return {
        "dataName": name,
        "displayName": name,
        "kind": "project",
        "cost_to_reach": 7_000,
        "subject": ["shared"],
        "words": sorted(words),
        "extra": [],
    }


def test_a_row_picks_the_candidate_that_shares_its_subject(retarget_module):
    """Water extraction is re-pointed at water extraction, not at metals."""
    water = row("Project_AquiferProspector", ["Effect_MiningWaterBonus_lvl3"])
    metals = candidate("Project_HeuristicMetalMining",
                       {"heuristic", "metal", "mining"})
    aqua = candidate("Project_HeuristicWaterMining",
                     {"heuristic", "water", "mining"})
    chosen = retarget_module.choose(water, [metals, aqua])
    assert chosen is aqua, "the ranked list order must not override subject"


def test_a_noble_metal_programme_never_inherits_the_plain_metal_parent(
    retarget_module,
):
    """The contrast rule: same category, different line (notes row 103)."""
    plain = row("Project_CascadeExtractionMetals_Mk2",
                ["Effect_MiningMetalsBonus_lvl2"])
    noble = candidate("Project_CascadeExtractionNobleMetals",
                      {"cascade", "extraction", "noble", "metal"})
    plain_parent = candidate("Project_HeuristicMetalMining",
                             {"heuristic", "metal", "mining"})
    chosen = retarget_module.choose(plain, [noble, plain_parent])
    assert chosen is plain_parent


def test_a_grant_priced_by_its_reach_is_not_repointed(retarget_module):
    """The weapon-damage ladder derives its rung from cost-to-reach.

    Re-pointing one of those gates moved 9 effects to a different rung and
    shifted the family stacks by up to 4%, so the tool leaves them alone: a
    grant priced by its own price is a balance decision, not a topology fix.
    """
    laser = row("Project_KineticAmplifier", ["Effect_ShipLaserDamage11"])
    parent = candidate("Project_ShipLaserPrecision",
                       {"ship", "laser", "precision"})
    changes, skipped = retarget_module.plan(
        [laser], lambda row: [parent], lambda name: [])
    assert changes == []
    assert skipped == [
        "KineticAmplifier (price follows reach: ShipLaserDamage)"]


def test_a_row_with_no_same_subject_candidate_is_reported_not_guessed(
    retarget_module,
):
    """No candidate, no change: the report names the row as a decision."""
    shielding = row("Project_SymbioticShielding",
                    ["Effect_AlienHateFromMCUsage_lvl1"])
    changes, skipped = retarget_module.plan(
        [shielding], lambda row: [], lambda name: [])
    assert changes == []
    assert skipped == ["SymbioticShielding"]


def test_a_row_with_several_gates_is_not_touched(retarget_module):
    """Two gates mean two decisions; the tool writes one edge or none."""
    two = row("Project_TwoGates", ["Effect_MiningWaterBonus_lvl1"],
              gates=("Part_A", "Part_B"))
    aqua = candidate("Project_HeuristicWaterMining",
                     {"heuristic", "water", "mining"})
    changes, skipped = retarget_module.plan(
        [two], lambda row: [aqua], lambda name: [])
    assert changes == []
    assert skipped == ["TwoGates (several gates)"]


def test_two_rows_that_would_gate_each_other_are_not_both_written(
    retarget_module,
):
    """The deadlock guard: a planned edge counts when the next row is judged.

    "Heuristic Volatile Optimization Mk1" and "Cascade Extraction: Volatiles
    Mk1" are each other's best subject match. Writing both makes a cycle the
    game cannot resolve, so the second one is left as a decision.
    """
    first = row("Project_HeuristicVolatileOptimization_Mk1",
                ["Effect_MiningVolatilesBonus_lvl1"])
    second = row("Project_CascadeExtractionVolatiles_Mk1",
                 ["Effect_MiningVolatilesBonus_lvl1"])
    to_second = candidate("Project_CascadeExtractionVolatiles_Mk1",
                          {"cascade", "extraction", "volatile", "mining"})
    to_first = candidate("Project_HeuristicVolatileOptimization_Mk1",
                         {"heuristic", "volatile", "optimization", "mining"})

    def candidates_of(entry):
        return [to_second] if entry is first else [to_first]

    changes, skipped = retarget_module.plan([first, second], candidates_of,
                                            lambda name: [])
    assert [change[0]["dataName"] for change in changes] == [
        "Project_HeuristicVolatileOptimization_Mk1"]
    assert skipped == [
        "CascadeExtractionVolatiles_Mk1 (would deadlock with "
        "Project_HeuristicVolatileOptimization_Mk1)"]


def test_a_bare_run_writes_nothing(retarget_module, capsys):
    """The preview is the default: the file is byte-identical afterwards.

    Same contract `tiv analyze-weapon-depth` carries: the command is listed as
    read-only because a bare run only reads, and the one write sits behind its
    own `--write`.
    """
    before = hashlib.sha256(PROJECTS.read_bytes()).hexdigest()
    assert retarget_module.main([]) == 0
    after = hashlib.sha256(PROJECTS.read_bytes()).hexdigest()
    assert before == after, "a bare run wrote to Mods/"
    assert "nothing written" in capsys.readouterr().out
