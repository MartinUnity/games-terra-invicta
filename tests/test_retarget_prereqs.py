"""`tiv retarget-prereqs`: a gate is replaced only by the same subject.

The tool writes prerequisites, so the thing worth testing is not the walk but
the *set* of edges it plans: which candidate a row is allowed to pick, what it
refuses to guess, and the one case where two correct-looking answers would
deadlock the graph. `plan` is pure for exactly this reason — the tests hand it
literals instead of the mod. `plan_map` is the same set with the parents
supplied by hand (`--map`), so the tests ask which hand-written edges survive
the graph guards.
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


def test_a_map_line_names_a_programme_and_its_parent(retarget_module,
                                                     tmp_path):
    """`--map` is two dataNames per line; `#` and blank lines are padding.

    The file is generated from the `prereq-fit --candidates` table, display
    names in a trailing comment so the audit trail can be read by a human.
    """
    path = tmp_path / "parents.txt"
    path.write_text(
        "# chosen 2026-11-30\n"
        "\n"
        "Project_B  Project_A\t# B -> A\n"
        "Project_C Project_A\n",
        encoding="utf-8")
    assert retarget_module.parse_map(str(path)) == [
        ("Project_B", "Project_A"), ("Project_C", "Project_A")]


def test_a_malformed_map_line_stops_the_run(retarget_module, tmp_path):
    """Half a decision applied is worse than none applied.

    One line with three fields is a typo in the audit trail, not something to
    skip: the tool would write 23 of 24 parents and report it as a clean run.
    """
    path = tmp_path / "parents.txt"
    path.write_text("Project_B Project_A Project_A\n", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        retarget_module.parse_map(str(path))
    assert "line 1" in str(excinfo.value)


def test_a_map_may_name_a_parent_the_subject_rule_would_refuse(
    retarget_module,
):
    """The map is the operator's decision, so the subject rule is not asked.

    "Claimstrands" hanging off "Prospector's Claim" is a meaning call the
    2026-11-30 table settled by hand; `plan` would have needed the words to
    agree, and here they do not have to.
    """
    claim = row("Project_Claimstrands", ["Effect_MiningVolatilesBonus_lvl1"],
                gates=("Part_ClaimStrands",))
    parent = candidate("Project_ProspectorsClaim", {"prospector", "claim"})
    changes, skipped = retarget_module.plan_map(
        {claim["dataName"]: claim},
        [(claim["dataName"], parent["dataName"])],
        lambda name: ["Part_ClaimStrands"],
        {parent["dataName"]: parent})
    assert [(c[0]["dataName"], c[1], c[2]["dataName"]) for c in changes] == [
        ("Project_Claimstrands", "Part_ClaimStrands",
         "Project_ProspectorsClaim")]
    assert skipped == []


def test_a_map_naming_a_part_as_the_parent_is_refused(retarget_module):
    """A part as a parent is the condition #44 exists to remove.

    The table offers only programmes and techs, so this is a hand-edit caught
    at the guard rather than in game: the row keeps the gate it already has.
    """
    claim = row("Project_Claimstrands", ["Effect_MiningVolatilesBonus_lvl1"],
                gates=("Part_ClaimStrands",))
    changes, skipped = retarget_module.plan_map(
        {claim["dataName"]: claim},
        [("Project_Claimstrands", "Part_Drive")],
        lambda name: ["Part_ClaimStrands"],
        {})
    assert changes == []
    assert skipped == [
        "Claimstrands (Part_Drive is not a programme or tech)"]


def test_a_map_naming_an_existing_prereq_changes_nothing(retarget_module):
    """A parent the row already has is a no-op, not a duplicated edge.

    `retarget` rewrites the gate line, so writing this row would *remove* the
    part gate and leave the same prereq twice in the walk — and the audit
    would report a fix that did not happen.
    """
    claim = row("Project_Claimstrands", ["Effect_MiningVolatilesBonus_lvl1"],
                gates=("Part_ClaimStrands",))
    parent = candidate("Project_ProspectorsClaim", {"prospector", "claim"})
    changes, skipped = retarget_module.plan_map(
        {claim["dataName"]: claim},
        [("Project_Claimstrands", parent["dataName"])],
        lambda name: ["Part_ClaimStrands", "Project_ProspectorsClaim"],
        {parent["dataName"]: parent})
    assert changes == []
    assert skipped == [
        "Claimstrands (Project_ProspectorsClaim is already a prereq)"]


def test_a_map_line_for_a_row_that_is_no_longer_gated_says_so(retarget_module):
    """Re-running the applied map is a no-op, not a wall of bad names.

    `rows` is the part-gated set, so a programme that has already been
    re-pointed is simply absent from it. Reporting that as "no such programme"
    would make the committed map (`data/prereq-parents.txt`, applied in
    v3.4.0) look broken to whoever runs it next.
    """
    parent = candidate("Project_AdministrativeAccord",
                       {"administrative", "accord"})
    changes, skipped = retarget_module.plan_map(
        {}, [("Project_StrategicPriorityExpansion", parent["dataName"])],
        lambda name: ["Project_AdministrativeAccord"],
        {parent["dataName"]: parent,
         "Project_StrategicPriorityExpansion": parent})
    assert changes == []
    assert skipped == ["Project_StrategicPriorityExpansion "
                       "(no part gate to replace)"]


def test_a_map_line_for_a_row_with_several_gates_is_refused(retarget_module):
    """One edge per row: a second gate is a second decision, not a side effect.

    `retarget` swaps one line, so writing a two-gate row from a one-parent map
    would silently drop the other gate's research chain.
    """
    two = row("Project_TwoGates", ["Effect_MiningWaterBonus_lvl1"],
              gates=("Part_A", "Part_B"))
    aqua = candidate("Project_HeuristicWaterMining",
                     {"heuristic", "water", "mining"})
    changes, skipped = retarget_module.plan_map(
        {two["dataName"]: two},
        [(two["dataName"], aqua["dataName"])],
        lambda name: ["Part_A", "Part_B"],
        {aqua["dataName"]: aqua})
    assert changes == []
    assert skipped == ["TwoGates (several gates)"]


def test_a_map_that_would_gate_a_row_off_its_own_child_is_refused(
    retarget_module,
):
    """The map's own edges count when the next line is judged, as in `plan`.

    `Laser Focus` and `Kinetic Amplifier` are each other's nearest match; a
    map that names both makes a research tree the game cannot open, and the
    second line is the one refused.
    """
    laser = row("Project_LaserFocus", ["Effect_ShipLaserDamage11"])
    kinetic = row("Project_KineticAmplifier", ["Effect_ShipLaserDamage11"])
    to_kinetic = candidate("Project_KineticAmplifier",
                           {"kinetic", "amplifier"})
    to_laser = candidate("Project_LaserFocus", {"laser", "focus"})
    rows = {laser["dataName"]: laser, kinetic["dataName"]: kinetic}
    parents = {to_kinetic["dataName"]: to_kinetic, to_laser["dataName"]:
               to_laser}
    changes, skipped = retarget_module.plan_map(
        rows,
        [("Project_LaserFocus", "Project_KineticAmplifier"),
         ("Project_KineticAmplifier", "Project_LaserFocus")],
        lambda name: ["Part_Lenses"],
        parents)
    assert [c[0]["dataName"] for c in changes] == ["Project_LaserFocus"]
    assert skipped == [
        "KineticAmplifier (would deadlock with Project_LaserFocus)"]


def test_a_repointed_row_is_not_skipped_for_being_reach_priced(
    retarget_module,
):
    """`plan` refuses the 11 reach-priced rows; a map is allowed to take them.

    Those rows were decided on 2026-11-30 with the consequence accepted:
    `analyze-weapon-depth --write` re-bands the family in the same release.
    """
    laser = row("Project_KineticAmplifier", ["Effect_ShipLaserDamage11"])
    parent = candidate("Project_ShipLaserPrecision",
                       {"ship", "laser", "precision"})
    changes, skipped = retarget_module.plan_map(
        {laser["dataName"]: laser},
        [(laser["dataName"], parent["dataName"])],
        lambda name: ["Part_Lenses"],
        {parent["dataName"]: parent})
    assert [c[2]["dataName"] for c in changes] == [
        "Project_ShipLaserPrecision"]
    assert skipped == []


def test_the_walk_cost_follows_the_new_parent(retarget_module):
    """What a player pays to reach a row is reported, not assumed.

    The rung of a reach-priced grant comes from this number, so the report has
    to show it moving before the write, not after.
    """
    costs = {"Project_A": 500, "Project_P": 700, "Project_G": 200}
    edges = {"Project_A": ["Project_P"], "Project_P": ["Project_G"],
             "Project_G": []}
    plain = retarget_module.walk_cost("Project_A",
                                      lambda n: edges[n], costs.get)
    deeper = retarget_module.walk_cost(
        "Project_A",
        lambda n: ["Project_G"] if n == "Project_A" else edges[n],
        costs.get)
    assert plain == 1400
    assert deeper == 700, "the old chain must not be counted twice"


def test_the_report_asks_the_walk_of_the_planned_graph(retarget_module):
    """The reach column is the walk *after* the map, not the shipped one.

    `Regional Command Structure` is a live case: its only gate is a part worth
    17,250 of walk, and the parent `prereq-fit --candidates` offers costs
    6,351, so reporting the shipped walk would show a decision that moves a
    rung as if it changed nothing. The expectation below is set arithmetic over
    the graph, written independently of the tool's stack walk.
    """
    fit = retarget_module.prereq_fit.Fit()
    row = next(r for r in fit.rows()
               if r["dataName"] == "Project_RegionalCommandStructure")
    gate = row["hardware_gates"][0]
    parent = fit.shortlist(row, top=1)[0]
    changes = [(row, gate, parent)]
    after = retarget_module.walk_cost(
        row["dataName"], retarget_module.planned_prereqs(changes, fit),
        lambda name: retarget_module.cost_of_node(fit, name))

    wanted = {parent["dataName"]}
    wanted |= set(fit.graph.ancestors(parent["dataName"]))
    for other in fit.graph.nodes[row["dataName"]].prereqs:
        if other == gate:
            continue
        wanted.add(other)
        wanted |= set(fit.graph.ancestors(other))
    expect = row["cost"] + sum(
        fit.graph.nodes[name].cost or 0
        for name in wanted
        if name in fit.graph.nodes and fit.graph.nodes[name].researchable)
    assert after == expect
    assert parent["dataName"] not in fit.graph.nodes[
        row["dataName"]].prereqs, "the planned edge must be a new one"


def test_a_map_run_writes_nothing_without_write(retarget_module, tmp_path,
                                                capsys):
    """`--map` is preview-first like every other write command in `tiv`.

    A map looks decided, which is exactly when a bare run is tempting; the
    guard is the same one `test_a_bare_run_writes_nothing` holds for the auto
    path. The row is taken from the real mod so the map really resolves.
    """
    fit = retarget_module.prereq_fit.Fit()
    target = next(row for row in fit.rows() if row["deep_gate"])
    parent = fit.shortlist(target, top=1)[0]["dataName"]
    path = tmp_path / "parents.txt"
    path.write_text("%s %s\n" % (target["dataName"], parent),
                    encoding="utf-8")
    before = hashlib.sha256(PROJECTS.read_bytes()).hexdigest()
    assert retarget_module.main(["--map", str(path)]) == 0
    after = hashlib.sha256(PROJECTS.read_bytes()).hexdigest()
    assert before == after, "a bare --map run wrote to Mods/"
    out = capsys.readouterr().out
    assert target["displayName"] in out, "the map resolved to nothing"
    assert "would be written" in out
