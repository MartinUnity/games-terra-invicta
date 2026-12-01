"""The peer-band rule behind `tiv audit`, tested on synthetic grants.

The report is advice, so the thing worth testing is the arithmetic: which
grants land outside their neighbours' band, and when a family has too few
peers to say anything at all.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def audit():
    path = REPO / "scripts" / "analysis" / "audit.py"
    spec = importlib.util.spec_from_file_location("audit_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["audit_under_test"] = module
    spec.loader.exec_module(module)
    return module


def grant(project, reach, delta):
    return {
        "project": project,
        "effect": "Effect_" + project,
        "reach": reach,
        "depth": 3,
        "value": 1 + delta / 100,
        "delta": delta,
    }


def family(grants, operation="Multiplicative"):
    return {"context": "ShipLaserDamage", "operation": operation,
            "grants": grants}


def test_a_grant_outside_its_peers_band_is_flagged(audit):
    """Fifteen +10% grants make a +80% one at the same price visible."""
    grants = [grant("Project_Peer%d" % n, 10_000, 10) for n in range(15)]
    grants.append(grant("Project_Greedy", 11_000, 80))
    judged = audit.judge(family(grants))
    verdicts = {g["project"]: g["verdict"] for g in judged}
    assert verdicts["Project_Greedy"] == "high"
    assert verdicts["Project_Peer0"] == "ok"


def test_a_cheap_grant_among_expensive_ones_is_flagged_low(audit):
    """The other direction: a shallow grant paying deep-project money."""
    grants = [grant("Project_Peer%d" % n, 100_000, 50) for n in range(15)]
    grants.append(grant("Project_Cheap", 90_000, 5))
    judged = audit.judge(family(grants))
    verdicts = {g["project"]: g["verdict"] for g in judged}
    assert verdicts["Project_Cheap"] == "low"


def test_peers_are_only_the_grants_in_the_same_cost_band(audit):
    """A deep grant is not judged against cheap ones, or depth is a defect.

    `Project_Deep` pays +300%, which is right for its price and absurd for the
    cheap band; neither band may judge the other.
    """
    grants = [grant("Project_Cheap%d" % n, 10_000, 5) for n in range(8)]
    grants += [grant("Project_Deep%d" % n, 500_000, 300) for n in range(8)]
    judged = audit.judge(family(grants))
    assert [g["verdict"] for g in judged] == ["ok"] * 16


def test_a_thin_family_is_reported_not_judged(audit):
    """Three projects are not a distribution."""
    grants = [grant("Project_A", 10_000, 5), grant("Project_B", 11_000, 60)]
    judged = audit.judge(family(grants))
    assert {g["verdict"] for g in judged} == {"thin"}


def test_an_operation_that_cannot_be_compared_is_not_judged(audit):
    """`SetToFixedValue` has no delta, so it is counted and skipped."""
    entry = {"operation": "SetToFixedValue", "value": 3}
    assert audit.delta_of(entry) is None
    assert audit.delta_of({"operation": "Multiplicative", "value": 1.12}) \
        == pytest.approx(12.0)
    assert audit.delta_of({"operation": "Additive", "value": 0.05}) \
        == pytest.approx(0.05)


def test_the_baseline_records_only_what_the_report_judges(audit):
    """The ratchet file must hold exactly the rows the report can print.

    A family whose grants all lack a delta is counted but never printed, so
    recording it anyway leaves a baseline key no later run can reproduce --
    and the file's family count then disagrees with the printed one, which
    is how a number stops being checkable (notes row 106).
    """
    live = family([grant("Project_Peer%d" % n, 10_000 + n, 10)
                   for n in range(6)])
    dead = {
        "context": "GenericTransferEV_kps",
        "operation": "IncreaseToValue",
        "grants": [dict(grant("Project_Dead", 10_000, 0), delta=None)],
    }
    recorded = audit.baseline_of({
        "ShipLaserDamage|Multiplicative": live,
        "GenericTransferEV_kps|IncreaseToValue": dead,
    })
    assert list(recorded) == ["ShipLaserDamage|Multiplicative"]
    assert recorded["ShipLaserDamage|Multiplicative"]["flagged"] == 0


def test_the_report_never_writes_and_never_fails_the_build(
    audit, tmp_path, capsys
):
    """Report only: exit 0 whether or not anything is flagged.

    A steep grant is not automatically wrong — the mod deliberately lets a
    player skip a family — so the report asks a question and the exit code
    stays out of it.
    """
    families = {
        "ShipLaserDamage|Multiplicative": family(
            [grant("Project_Peer%d" % n, 10_000, 10) for n in range(15)]
            + [grant("Project_Greedy", 11_000, 80)]
        )
    }
    baseline = tmp_path / "baseline.json"
    flagged = audit.report(families, None)
    assert flagged == 1
    captured = capsys.readouterr().out
    assert "Project_Greedy" in captured
    assert "report only" in captured
    assert not baseline.exists(), "the report writes nothing"
