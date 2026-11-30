"""`tiv prereq-fit`: a programme should be gated by a programme, not by a part.

The author's example from a playtest: "Citizen's Ascent" (+10% welfare) had
*Pebble Drive* as its only prerequisite. The test worth writing is the reading
of the data, not the count: what counts as a part, when a gate counts as dear,
and the fact that the base game is the band this is measured against.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analysis" / "prereq_fit.py"


@pytest.fixture(scope="module")
def fit_module():
    sys.path.insert(0, str(REPO / "scripts" / "analysis"))
    spec = importlib.util.spec_from_file_location(
        "prereq_fit_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _node(graph_module, name, kind="project", source="mod",
          category="Materials", cost=500, prereqs=(),
          effects=("Effect_MiningWaterBonus_lvl1",)):
    node = graph_module.Node(name, kind)
    node.source = source
    node.category = category
    node.cost = cost
    node.prereqs = list(prereqs)
    node.effects = list(effects)
    return node


def test_a_part_is_a_project_some_hardware_points_at(fit_module):
    """`graph.links` is the only definition of hardware in the repo.

    Pebble Drive is not a mod entry in any hardware template *we* ship — the
    base game's six `PebbleDrivexN` parts point at it — which is why a
    mod-only reading of the link table missed it and reported zero rows.
    """
    graph = fit_module.graph_module.Graph()
    assert "Project_PebbleDrive" in graph.links
    assert fit_module.Fit(graph=graph).hardware >= {"Project_PebbleDrive"}


def test_a_programme_gated_only_by_a_part_is_reported(fit_module):
    graph_module = fit_module.graph_module
    part = _node(graph_module, "Project_CavityImpeller", effects=())
    bonus = _node(graph_module, "Project_CitizensAscent",
                  category="SpaceScience", cost=3203,
                  prereqs=["Project_CavityImpeller"],
                  effects=("Effect_WelfarePriorityBonus05",))
    graph = graph_module.Graph(nodes={part.data_name: part,
                                      bonus.data_name: bonus},
                               links={part.data_name: ["TIDriveTemplate.x1"]},
                               base_available=False)
    rows = fit_module.Fit(graph=graph, loc={}).rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["dataName"] == "Project_CitizensAscent"
    assert row["hardware_only"] is True
    assert row["hardware_gates"] == ["Project_CavityImpeller"]


def test_a_programme_gated_by_a_programme_is_not_reported(fit_module):
    """The whole mod is like this; only part-gated programmes are reported."""
    graph_module = fit_module.graph_module
    parent = _node(graph_module, "Project_HeuristicMining")
    child = _node(graph_module, "Project_OreBloom",
                  prereqs=["Project_HeuristicMining"])
    graph = graph_module.Graph(nodes={parent.data_name: parent,
                                      child.data_name: child}, links={},
                               base_available=False)
    assert fit_module.Fit(graph=graph, loc={}).rows() == []


def test_a_gate_is_deep_only_when_it_costs_more_than_the_gatee(fit_module):
    """`cost_to_reach` always contains the gate, so it cannot answer this.

    The gate's own price is compared with the programme's own price: paying
    more to open the door than for what is behind it is the defect worth
    listing first. An earlier version compared the walk against itself and
    could never fire.
    """
    graph_module = fit_module.graph_module
    cheap_gate = _node(graph_module, "Project_CheapGate", cost=100, effects=())
    pricey_gate = _node(graph_module, "Project_PriceyGate", cost=9000,
                        effects=())
    small = _node(graph_module, "Project_SmallProgramme", cost=200,
                  prereqs=["Project_CheapGate"])
    behind = _node(graph_module, "Project_BehindPricey", cost=200,
                   prereqs=["Project_PriceyGate"])
    graph = graph_module.Graph(
        nodes={node.data_name: node for node in
               (cheap_gate, pricey_gate, small, behind)},
        links={cheap_gate.data_name: ["TIDriveTemplate.a"],
               pricey_gate.data_name: ["TIDriveTemplate.b"]},
        base_available=False,
    )
    fit = fit_module.Fit(graph=graph, loc={})
    rows = {row["dataName"]: row for row in fit.rows()}
    assert rows["Project_SmallProgramme"]["deep_gate"] is False
    assert rows["Project_BehindPricey"]["deep_gate"] is True


def test_effect_class_drops_the_rung_and_the_bonus_word(fit_module):
    assert fit_module.effect_class("Effect_MiningWaterBonus_lvl4") == (
        "MiningWaterBonus")
    assert fit_module.effect_class("Effect_ShipLaserDamage11") == (
        "ShipLaserDamage")
    coarse = fit_module.coarse_class
    assert coarse("Effect_WelfarePriorityBonus05") == "priority"
    assert fit_module.coarse_class("Effect_MiningMetalsBonus_lvl1") == "mining"
    assert fit_module.coarse_class("Effect_ShipLaserDamage11") == "weapons"


def test_the_report_says_which_gates_are_wrong_not_which_are_right(fit_module):
    """A shipped tool must not pretend to know the right parent.

    Two cost-based selectors were measured and dropped: the dearest
    same-category tech offered "Titanic Spacecraft" to a metals programme, the
    cheapest offered "Twinspire Hulls" to every materials programme. If a
    proposal engine comes back it has to earn its place with meaning, not
    arithmetic.
    """
    assert not hasattr(fit_module.Fit, "propose")
