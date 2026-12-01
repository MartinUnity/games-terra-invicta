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


def _loc(**names):
    """Display names, the way the real localization file holds them."""
    return {"TIProjectTemplate.displayName.%s" % name: shown
            for name, shown in names.items()}


def _fit_with(fit_module, nodes, links=None, loc=None):
    graph = fit_module.graph_module.Graph(
        nodes={node.data_name: node for node in nodes},
        links=links or {}, base_available=False)
    return fit_module.Fit(graph=graph, loc=loc or {})


def row_of(fit, name):
    return next(row for row in fit.rows() if row["dataName"] == name)


def test_a_same_class_candidate_needs_no_word_in_common_with_the_name(
    fit_module
):
    """The subject rule is right when it fires and silent when names are
    thematic, which is the whole of #44's remaining 22.

    *Star's Bounty* grants an environment priority. Nothing it could hang off
    has "star" or "bounty" in its name, so `candidates()` proposes nothing --
    while the effect class `EnvironmentPriority` has neighbours to spare.
    """
    g = fit_module.graph_module
    part = _node(g, "Project_MassDriver", effects=())
    bounty = _node(g, "Project_StarsBounty", category="SpaceScience",
                   cost=114, prereqs=["Project_MassDriver"],
                   effects=("Effect_EnvironmentPriorityBonus05",))
    cousin = _node(g, "Project_TerraformingCorps", category="SpaceScience",
                   cost=60, prereqs=["Project_MassDriver"],
                   effects=("Effect_EnvironmentPriorityBonus02",))
    fit = _fit_with(
        fit_module, [part, bounty, cousin],
        links={"Project_MassDriver": ["TIDriveTemplate.x1"]},
        loc=_loc(Project_StarsBounty="Star's Bounty",
                 Project_TerraformingCorps="Terraforming Corps"))
    row = row_of(fit, "Project_StarsBounty")
    assert fit.candidates(row) == []            # the subject rule finds none
    hits = fit.class_candidates(row)
    assert [hit["dataName"] for hit in hits] == ["Project_TerraformingCorps"]
    assert hits[0]["match"] == "class"


def test_a_candidate_must_be_affordable_and_cannot_already_be_required(
    fit_module
):
    """Price decides affordability only; an ancestor adds nothing."""
    g = fit_module.graph_module
    part = _node(g, "Project_MassDriver", effects=())
    mid = _node(g, "Project_SolarSails", cost=800,
                prereqs=["Project_MassDriver"],
                effects=("Effect_EnvironmentPriorityBonus02",))
    bounty = _node(g, "Project_StarsBounty", cost=1200,
                   prereqs=["Project_MassDriver", "Project_SolarSails"],
                   effects=("Effect_EnvironmentPriorityBonus05",))
    dear = _node(g, "Project_DeepHabitats", cost=9000,
                 prereqs=["Project_MassDriver"],
                 effects=("Effect_EnvironmentPriorityBonus03",))
    below = _node(g, "Project_AfterBounty", cost=10,
                  prereqs=["Project_StarsBounty"],
                  effects=("Effect_EnvironmentPriorityBonus01",))
    fit = _fit_with(
        fit_module, [part, mid, bounty, dear, below],
        links={"Project_MassDriver": ["TIDriveTemplate.x1"]},
        loc=_loc(Project_StarsBounty="Star's Bounty",
                 Project_SolarSails="Solar Sails",
                 Project_DeepHabitats="Deep Habitats",
                 Project_AfterBounty="After the Bounty"))
    row = row_of(fit, "Project_StarsBounty")
    hits = fit.class_candidates(row)
    assert "Project_DeepHabitats" not in [h["dataName"] for h in hits]
    assert "Project_SolarSails" not in [h["dataName"] for h in hits]
    # A candidate below the row in the tree is refused by the same filter,
    # because reach is the sum of the whole ancestor set: this is the only
    # cycle guard `class_candidates` needs.
    assert "Project_AfterBounty" not in [h["dataName"] for h in hits]
    assert hits == []


def test_the_class_beats_the_coarse_family_and_a_shared_word_beats_price(
    fit_module
):
    """Ranking is not a choice: same line first, then any same-class
    neighbour, then the dearest affordable one. A coarse-family candidate
    only appears when asked for."""
    g = fit_module.graph_module
    part = _node(g, "Project_MassDriver", effects=())
    bounty = _node(g, "Project_StarsBounty", cost=3000,
                   prereqs=["Project_MassDriver"],
                   effects=("Effect_EnvironmentPriorityBonus05",))
    plain = _node(g, "Project_TerraformingCorps", cost=2000,
                  prereqs=["Project_MassDriver"],
                  effects=("Effect_EnvironmentPriorityBonus02",))
    same_line = _node(g, "Project_EnvironmentCharter", cost=500,
                      prereqs=["Project_MassDriver"],
                      effects=("Effect_EnvironmentPriorityBonus03",))
    coarse = _node(g, "Project_CivicDeck", cost=1200,
                   prereqs=["Project_MassDriver"],
                   effects=("Effect_GovernmentPriorityBonus01",))
    fit = _fit_with(
        fit_module, [part, bounty, plain, same_line, coarse],
        links={"Project_MassDriver": ["TIDriveTemplate.x1"]},
        loc=_loc(Project_StarsBounty="Star's Bounty",
                 Project_TerraformingCorps="Terraforming Corps",
                 Project_EnvironmentCharter="Environment Charter",
                 Project_CivicDeck="Civic Deck"))
    row = row_of(fit, "Project_StarsBounty")
    assert [h["dataName"] for h in fit.class_candidates(row)] == [
        "Project_EnvironmentCharter", "Project_TerraformingCorps"]
    wide = fit.class_candidates(row, width="coarse")
    assert [h["dataName"] for h in wide] == [
        "Project_EnvironmentCharter", "Project_TerraformingCorps",
        "Project_CivicDeck"]
    assert wide[-1]["match"] == "coarse"
    assert fit.class_candidates(row) == fit.shortlist(row, top=2)


def test_the_shortlist_falls_back_to_the_coarse_family_only_when_needed(
    fit_module
):
    """`shortlist` answers "what could this hang off" even for a row with no
    same-class neighbour, and says so with the `coarse` mark."""
    g = fit_module.graph_module
    part = _node(g, "Project_MassDriver", effects=())
    bounty = _node(g, "Project_StarsBounty", cost=3000,
                   prereqs=["Project_MassDriver"],
                   effects=("Effect_EnvironmentPriorityBonus05",))
    coarse = _node(g, "Project_CivicDeck", cost=1200,
                   prereqs=["Project_MassDriver"],
                   effects=("Effect_GovernmentPriorityBonus01",))
    fit = _fit_with(
        fit_module, [part, bounty, coarse],
        links={"Project_MassDriver": ["TIDriveTemplate.x1"]},
        loc=_loc(Project_StarsBounty="Star's Bounty",
                 Project_CivicDeck="Civic Deck"))
    row = row_of(fit, "Project_StarsBounty")
    hits = fit.shortlist(row)
    assert [h["dataName"] for h in hits] == ["Project_CivicDeck"]
    assert hits[0]["match"] == "coarse"
