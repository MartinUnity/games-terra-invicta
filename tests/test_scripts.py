"""Behavioural tests for the tooling itself -- `scripts/` and `tools/`.

`test_mod_integrity.py` covers the data. This module covers the other half
of the harness's job: the programs that read and write that data. Every
check here runs the real command through the real entry point, because the
failures worth catching only appear when it runs -- a path that resolves one
level too high (notes row 13), a flag that silently changes a default, an
override-aware check that stopped being override-aware.

Nothing here touches the game installation or rewrites `Mods/`: the sync
tests aim the real script at a temporary destination via `SYNC_DEST`, which
is the same code path with a different path in it.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MODS = REPO / "Mods"
TIV = REPO / "scripts" / "tiv.py"
GAME_LOG = REPO / "scripts" / "analysis" / "game_log.py"


def run_tiv(
    *args: str, env: dict[str, str] | None = None, timeout: int = 120
):
    """Run the entry point exactly as a maintainer would.

    The timeout is deliberately short: a command that waits for input or
    loops forever is a harness bug, and it must fail the suite rather than
    stall it (v1.4.0 -- a bare `tiv cleanup-saves` did exactly that).
    """
    full_env = os.environ.copy()
    full_env.update(env or {})
    return subprocess.run(
        [sys.executable, str(TIV), *args],
        cwd=REPO,
        env=full_env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def snapshot(root: Path) -> dict[str, str]:
    """Content hash of every file under `root`, keyed by relative path.

    Content, not mtime: rsync preserves timestamps and several scripts
    rewrite a file with identical bytes, so a timestamp would report a
    change that did not happen.
    """
    out: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = str(path.relative_to(root))
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


@pytest.fixture(scope="session")
def tiv():
    """The command table, imported rather than scraped from the usage text."""
    spec = importlib.util.spec_from_file_location("tiv_under_test", TIV)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mods_copy(tmp_path):
    """A throwaway copy of `Mods/` for tests that need to break something."""
    dest = tmp_path / "Mods"
    shutil.copytree(MODS, dest)
    return dest


def test_every_script_parses():
    """A syntax error in any script fails here, not at 2am in a sync.

    `scripts/` is ~40 files edited by bulk rewrites; the cheapest guard is
    to compile them all. `compile()` rather than `py_compile` so no
    `__pycache__` is written into the repo as a side effect of testing.
    """
    problems = []
    for path in sorted((REPO / "scripts").rglob("*.py")):
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            problems.append(
                f"{path.relative_to(REPO)}:{exc.lineno}: {exc.msg}"
            )
    assert not problems, (
        f"{len(problems)} script(s) do not parse: {problems}"
    )


def test_usage_lists_every_command(tiv):
    """`tiv` with no arguments must document the whole command table.

    The table is the only inventory of the tooling; a command missing from
    the listing is a command nobody finds. This is the drift guard for the
    listing, `test_tiv_dispatches_only_to_files_that_exist` is the one for
    the targets.
    """
    proc = run_tiv()
    assert proc.returncode == 0, proc.stderr[-2000:]
    missing = [name for name in tiv.COMMANDS if name not in proc.stdout]
    assert not missing, f"command(s) absent from the usage text: {missing}"


def test_every_writing_command_refuses_a_bare_run(tiv):
    """No command that writes may run without an explicit flag.

    Covers both flavours of the guard: the `Mods/` writers that demand
    `--dry-run`/`--apply`, and the destructive ones that demand their own
    switch (backlog #15). `sync` is excluded because its own default is a
    dry run, which the sync tests below prove end to end.

    The stronger claim is the second assertion: refusing has to mean
    refusing, so `Mods/` must be byte-identical afterwards.

    `cleanup-saves` is in scope on purpose. It writes the save directory,
    not `Mods/`, and the guard originally only covered `Mods/` writers, so
    a bare `tiv cleanup-saves` started the archiver's endless
    every-5-minutes loop with real savegames in reach (notes row 28).
    """
    before = snapshot(MODS)
    offenders = []
    for name, cmd in tiv.COMMANDS.items():
        if cmd.writes == tiv.READS or name == "sync":
            continue
        try:
            proc = run_tiv(name, timeout=30)
        except subprocess.TimeoutExpired:
            # Worse than a non-zero exit: the command started doing work.
            offenders.append((name, "did not refuse, timed out"))
            continue
        if proc.returncode != 2:
            offenders.append((name, proc.returncode))
    assert not offenders, (
        "command(s) ran without a write flag "
        f"(name, exit code): {offenders}"
    )
    after = snapshot(MODS)
    changed = sorted(set(before) ^ set(after)) + sorted(
        k for k in before.keys() & after.keys() if before[k] != after[k]
    )
    assert not changed, f"refused runs still changed Mods/: {changed}"


def test_sync_dry_run_is_the_default(tmp_path):
    """`tiv sync` must preview, not apply -- it is the one game-install write.

    Aimed at a temporary destination so the real install is untouched: the
    sentinel files exist only in the destination, exactly like the workshop
    metadata they stand in for.
    """
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / "WorkshopItemInfo.xml").write_text("workshop\n")
    (dest / "ItemData.txt").write_text("item\n")

    proc = run_tiv("sync", env={"SYNC_DEST": str(dest)})
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert "dry run" in (proc.stdout + proc.stderr).lower(), proc.stdout
    assert sorted(p.name for p in dest.iterdir()) == [
        "ItemData.txt",
        "WorkshopItemInfo.xml",
    ], "a bare `tiv sync` wrote into the destination"


def test_sync_apply_preserves_workshop_metadata(tmp_path):
    """A real sync copies the mod and deletes nothing it does not own.

    This is notes row 22 as an executable contract: `--delete` plus no
    excludes removed `WorkshopItemInfo.xml` and `ItemData.txt` from the
    installed mod, which is how Steam knows the item's identity and size.
    Until now that was proven by hand once; now it is proven on every run.
    """
    dest = tmp_path / "dest"
    dest.mkdir()
    (dest / "WorkshopItemInfo.xml").write_text("workshop\n")
    (dest / "ItemData.txt").write_text("item\n")
    (dest / "TIRegionTemplate.json").write_text("[]\n")

    proc = run_tiv("sync", "--apply", env={"SYNC_DEST": str(dest)})
    assert proc.returncode == 0, proc.stderr[-2000:]

    assert (dest / "WorkshopItemInfo.xml").exists()
    assert (dest / "ItemData.txt").exists()
    assert (dest / "TIProjectTemplate.json").exists()
    assert not (dest / "TIRegionTemplate.json").exists(), (
        "the sync did not delete a file the repo no longer has"
    )


def test_validate_accepts_the_partial_overrides(mods_copy):
    """Override-aware validation must pass on the shipped data.

    A partial override has no `friendlyName`/`AI_*` of its own, and
    `validate.py` used to demand them and exit 1 (v1.3.0). Running it over
    a copy proves the exemption without depending on the repo's state.
    """
    proc = run_tiv("validate", "--mods-dir", str(mods_copy))
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-1000:]


def test_validate_rejects_a_new_entry_missing_required_fields(mods_copy):
    """The exemption is scoped to base-derived entries only.

    Mutation of the fix above: a mod-authored entry that omits
    `friendlyName` and `AI_techRole` must still be an error, otherwise the
    override exemption quietly disabled the check it was carved out of.
    """
    path = mods_copy / "TIProjectTemplate.json"
    text = path.read_text(encoding="utf-8")
    marker = '{"dataName": "Project_ZzBogusNew"}'
    assert marker not in text
    path.write_text(
        text.rstrip().rstrip("]").rstrip().rstrip(",")
        + ",\n"
        + marker
        + "\n]\n",
        encoding="utf-8",
    )

    proc = run_tiv("validate", "--mods-dir", str(mods_copy))
    assert proc.returncode == 1, proc.stdout[-3000:]
    assert "Project_ZzBogusNew" in proc.stdout
    assert "missing friendlyName" in proc.stdout


def test_loc_audit_flags_an_orphan_key(mods_copy):
    """A localization key with no template entry is an active override.

    v1.3.0 shipped that bug: deleting an effect override left its `.en`
    line behind, still overriding base text (notes row 27). The audit
    caught it, so the audit itself must keep catching it.
    """
    loc = mods_copy / "Localization" / "en" / "TIEffectTemplate.en"
    orphan = "TIEffectTemplate.description.Effect_ZzOrphanKey=-orphan\n"
    loc.write_text(
        loc.read_text(encoding="utf-8") + orphan, encoding="utf-8"
    )

    proc = run_tiv("loc", "--mods-dir", str(mods_copy))
    assert proc.returncode == 1, proc.stdout[-3000:]
    assert "Effect_ZzOrphanKey" in proc.stdout


def test_no_script_points_at_a_dead_home_directory():
    """No script may reference a ~/Games/TerraInvicta or /home path.

    That path does not exist on this machine. It caused three analysis
    scripts to crash on every run and, worse, made `ai/runner.py` and
    `generate_content.py` run with an empty base-game data set: their loaders
    return [] for a missing file, so nothing looked broken (notes row 32).
    A dead path must fail here, not degrade silently in production.
    """
    dead = ("/home/martin/Games", "~/Games")
    offenders = []
    for path in sorted((REPO / "scripts").rglob("*.py")):
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            code = line.split("#", 1)[0]
            if any(marker in code for marker in dead):
                offenders.append(
                    f"{path.relative_to(REPO)}:{lineno}: {line.strip()}"
                )
    assert not offenders, (
        "script(s) use a path that does not exist on this machine: "
        f"{offenders}"
    )


def test_deprecated_scripts_are_referenced_by_nothing(tiv):
    """`scripts/deprecated/` is a museum, not a toolbox.

    Every script in there is finished, superseded, or unsafe to rerun (see
    its README). Pointing the entry point at one again would be a silent
    regression, so this asserts that no `tiv` command targets that directory
    and no supervisor script mentions it.
    """
    targeted = [
        name
        for name, cmd in tiv.COMMANDS.items()
        if any("scripts/deprecated" in str(part) for part in cmd.target)
    ]
    assert not targeted, (
        f"tiv command(s) target scripts/deprecated/: {targeted}"
    )

    for name in ("runme.sh", "sync_mods.sh"):
        text = (REPO / name).read_text(encoding="utf-8")
        assert "scripts/deprecated" not in text, (
            f"{name} references scripts/deprecated/"
        )


def test_deprecated_scripts_still_parse():
    """A museum piece must stay readable: no syntax errors in there."""
    problems = []
    for path in sorted((REPO / "scripts" / "deprecated").glob("*.py")):
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            problems.append(f"{path.name}:{exc.lineno}: {exc.msg}")
    assert not problems, problems


def test_every_script_is_named_in_the_module_doc():
    """`AGENTS.md` sends anyone touching a script to `docs/MODULES.md` first,
    so a script with no row there is a contract nobody can read.

    Measured while closing v3: 15 modules added since v2.x had no row, and
    the two index docs each covered what the other did not -- which is how
    "what goes where" becomes unanswerable again. Filename only, so a row
    that describes the wrong module still fails; `__init__.py` is exempt
    because it is a package marker with no behaviour of its own.
    """
    doc = (REPO / "docs" / "MODULES.md").read_text(encoding="utf-8")
    undocumented = [
        path.relative_to(REPO).as_posix()
        for path in sorted((REPO / "scripts").rglob("*.py"))
        if "__pycache__" not in path.parts
        and path.name != "__init__.py"
        and path.name not in doc
    ]
    assert not undocumented, (
        "no row in docs/MODULES.md for: " + ", ".join(undocumented)
    )


# A log shaped like the real one, trimmed to the lines this tool reads. The
# live file is machine state (it changes every launch), so the parser is
# pinned against this and the real path is exercised only when present.
BACKUP_AUDIT = REPO / "scripts" / "tools" / "backup_audit.py"


FINDER = REPO / "scripts" / "analysis" / "find_project.py"


def test_find_project_reports_the_in_game_name():
    """The finder must show the display name, which is what the game displays.

    A maintainer holds a name from the research screen, not a `dataName`;
    v2.60.0 the two shared nothing, so searching for what the game showed found
    nothing (notes rows 38, 99).
    """
    proc = subprocess.run(
        [sys.executable, str(FINDER), "masked"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert "Project_MissionControlUsageMasked_Basic" in proc.stdout
    assert "Mission Control Usage Masked - Basic" in proc.stdout
    # The finder flags a `friendlyName` that disagrees with the displayed name.
    # It does not for this family: the flag exists for the case where the JSON
    # carried a neighbour's name, which v2.47.0 repaired (notes row 86).
    assert "[name mismatch]" not in proc.stdout.split(
        "Project_MissionControlUsageMasked_Basic"
    )[0]


def test_find_project_suggests_a_near_miss():
    """A typo must get a suggestion, not a blank screen."""
    proc = subprocess.run(
        [sys.executable, str(FINDER), "SpacTugs"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 1
    assert "Project_SpaceTugs" in proc.stderr


def test_backup_dir_holds_only_approved_artefacts():
    """`backup/` is gitignored, so the harness is the only thing watching it.

    Nothing else reviews that directory: it is invisible to `git status`, to
    a diff, and to code review. A stray file there is future archaeology, which
    is why only date-stamped recovery artefacts are allowed (backup/README.md).
    """
    proc = subprocess.run(
        [sys.executable, str(BACKUP_AUDIT), "--strict"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, (
        "backup/ contains files that are not approved snapshots:\n"
        f"{proc.stdout}\n{proc.stderr}"
    )


def test_backup_audit_flags_a_stray_file(tmp_path):
    """The rule has to bite: an unexpected name is reported, not tolerated.

    Mutation of the check above, on a throwaway directory so the real one is
    never touched.
    """
    (tmp_path / "README.md").write_text("ok\n", encoding="utf-8")
    (tmp_path / "refs-20260101.bundle").write_text("ok\n", encoding="utf-8")
    (tmp_path / "notes.json").write_text("{}\n", encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(BACKUP_AUDIT), "--dir", str(tmp_path),
         "--strict"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 1, proc.stdout
    assert "notes.json" in proc.stderr
    assert "refs-20260101.bundle" in proc.stdout


SYNTHETIC_LOG = """Mono path[0] = 'S:/steamapps/common/Terra Invicta/x'
Initialize engine version: 2020.3.49f1 (18249dd5551b)
Adding Enabled Mod Directory: Mods/Enabled/LongWar
Mods/Enabled/LongWar/TIProjectTemplate.json
Mods/Enabled/LongWar/TIEffectTemplate.json
Mods/Enabled/LongWar/Localization
Previous launch failed due to bad mod templates: False
Successfully Merged Mod Template: Mods/Enabled/LongWar/TIProjectTemplate.json
Successfully Merged Mod Template: Mods/Enabled/LongWar/TIEffectTemplate.json
Error initializing animator: null _animator
OnApplicationQuit
"""


def write_log(tmp_path: Path, text: str = SYNTHETIC_LOG) -> Path:
    path = tmp_path / "Player.log"
    path.write_text(text, encoding="utf-8")
    return path


def test_game_log_reads_merge_confirmations_and_verdict(tmp_path):
    """The engine's own words: templates are MERGED, and whether they were bad.

    `Successfully Merged Mod Template: <path>` is the game confirming, per
    file, that it merged our entry into the base one -- the same conclusion
    the v1.2.1 in-game probe reached, this time logged on every launch (notes
    rows 24, 34). `Previous launch failed due to bad mod templates: False` is
    the game's verdict on the previous session, which no amount of local
    validation can substitute for.
    """
    log = write_log(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(GAME_LOG), "--path", str(log), "--mod"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert "Successfully" not in proc.stdout or "Templates:" in proc.stdout
    assert "TIProjectTemplate.json" in proc.stdout
    assert "reported False" in proc.stdout
    assert "2 merge(s) of 2 file(s)" in proc.stdout


def test_game_log_reports_errors_and_context(tmp_path):
    """An error line is worth its following lines, not just its own text."""
    log = write_log(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(GAME_LOG), "--path", str(log), "--errors"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert "Error initializing animator" in proc.stdout
    assert "OnApplicationQuit" in proc.stdout, "context lines were not printed"


def test_game_log_missing_explicit_path_fails(tmp_path):
    """An explicitly passed log must not silently fall back to another one.

    Falling back would report a different session's errors as if they were
    the ones just produced -- the whole class of mistake this tool exists to
    remove (the pasted `log_errors.txt` was six builds stale).
    """
    proc = subprocess.run(
        [
            sys.executable,
            str(GAME_LOG),
            "--path",
            str(tmp_path / "definitely-not-here.log"),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2, proc.stdout[-1500:]
    assert "No game log found" in proc.stderr


@pytest.mark.parametrize(
    "command",
    [
        "graph",
        "style",
        "exotic",
        "analyze-effects",
        "analyze-priority",
        "analyze-weapons",
        "analyze-powerplants",
        "analyze-radiators",
        "analyze-heatsinks",
    ],
)
def test_analysis_commands_run_clean(command):
    """Every read-only report must exit 0 against the shipped data.

    Three of these crashed on every invocation before v1.6.0 (a dead
    `~/Games` path for the base-game half of the comparison), which no
    amount of data validation could have caught: the mod data was fine, the
    report was broken (notes row 32).
    """
    proc = run_tiv(command)
    assert proc.returncode == 0, (
        f"`tiv {command}` exited {proc.returncode}:\n"
        f"{proc.stdout[-1500:]}\n{proc.stderr[-1500:]}"
    )


@pytest.mark.parametrize("command", ["validate", "loc"])
def test_read_only_commands_are_clean_on_the_real_data(command):
    """The two auditors must pass through the entry point, exit code and all.

    They are run against the real `Mods/` on purpose: this is the check a
    maintainer runs before a release, and a green suite that never executes
    it can ship an auditor that exits 1.
    """
    proc = run_tiv(command)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-1000:]


def test_release_lockstep_gate_passes():
    """Version file, ModInfo, changelog head and tag must agree (Phase 0).

    Plain mode, not `--tag`: the tag check only makes sense while cutting a
    release, but the other three have to agree at every commit.
    """
    proc = subprocess.run(
        [str(REPO / "tools" / "check_structure.sh")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-1000:]


def test_lint_ratchet_holds():
    """The ratchet may fall, never rise (Phase 3).

    Fails when a change adds violations above the recorded baseline, which
    is the only thing stopping lint debt from creeping back in through
    scripts/ that the strict `tests/` rule does not cover.
    """
    proc = subprocess.run(
        [str(REPO / "tools" / "lint.sh")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-1000:]


GRAPH = REPO / "scripts" / "analysis" / "graph.py"
HAVE_BASE = (REPO / "Game-ModsDir" / "TIProjectTemplate.json").exists()


@pytest.fixture(scope="module")
def graph_module():
    spec = importlib.util.spec_from_file_location("graph_under_test", GRAPH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def graph(graph_module):
    return graph_module.Graph()


@pytest.mark.skipif(not HAVE_BASE, reason="base game not installed")
def test_graph_resolves_every_prereq(graph):
    """A prereq resolves against the four-part namespace (golden rule 1).

    Checking only `Mods/TIProjectTemplate.json` once reported 225 phantom
    dangling refs (notes rows 2-3). The graph resolves mod projects, mod
    techs, base projects and base techs; anything left over is a real
    dangling reference and must be empty.
    """
    stats = graph.stats()
    assert stats["unresolved_prereqs"] == []
    assert stats["nodes"] > stats["mod_nodes"], (
        "the merged graph should be larger than the mod's own contribution"
    )


@pytest.mark.skipif(not HAVE_BASE, reason="base game not installed")
def test_graph_depth_needs_the_base_game(graph_module, graph):
    """Mod-only data collapses the tree; the base game supplies the depth.

    This is the measurement that made the graph layer step A1: over the mod
    alone, 968 of 1164 nodes look like depth 1 because their prereqs are
    base-game nodes. The assertion is a pair on purpose -- a version that
    passes both before and after a regression protects nothing.
    """
    merged = graph.depth("Project_25mmLightRapidAutocannon")
    mod_only = graph_module.Graph(
        nodes=graph_module.load_nodes(base=str(REPO / "no-such-dir")),
        links={},
        base_available=False,
    )
    assert merged > mod_only.depth("Project_25mmLightRapidAutocannon"), (
        "merging the base game must not leave the depth unchanged"
    )
    assert merged == 3


@pytest.mark.skipif(not HAVE_BASE, reason="base game not installed")
def test_graph_unlocks_include_required_project_name(graph):
    """Unlocks are not only `prereqs`: hardware points back at the project.

    192 links in the mod (1356 across the merged tables) live in 13
    non-project templates behind `requiredProjectName`. A consumer that
    reads only `prereqs` describes a project without knowing it unlocks the
    25mm gun.
    """
    unlocks = graph.unlocks("Project_25mmLightRapidAutocannon")
    assert "TIGunTemplate.25mmAutocannon_LightRapid" in unlocks
    assert unlocks != [
        n for n in unlocks if not n.startswith("TI")
    ], "hardware links must be distinguishable from successor nodes"


@pytest.mark.skipif(not HAVE_BASE, reason="base game not installed")
def test_graph_cost_to_reach_covers_the_chain(graph):
    """Cost-to-reach is the whole chain, not the project's own price.

    The number a balance judgement needs is what a player pays to arrive:
    summing the node alone would make a deep project look as cheap as a
    shallow one.
    """
    name = "Project_MissionControlUsageMasked_Expert"
    node = graph.nodes[name]
    total = graph.cost_to_reach(name)
    assert total is not None and total > node.cost
    expected = sum(
        graph.nodes[a].cost or 0
        for a in graph.ancestors(name)
        if a in graph.nodes and graph.nodes[a].researchable
    ) + (node.cost or 0)
    assert total == expected


@pytest.mark.skipif(not HAVE_BASE, reason="base game not installed")
def test_graph_peers_share_category_depth_and_cost_band(graph):
    """A peer set is comparable: same category, neighbouring depth and cost."""
    name = "Project_MissionControlUsageMasked_Expert"
    node = graph.nodes[name]
    peers = graph.peers(name)
    assert peers, "the cohort must not be empty for a normal project"
    assert name not in peers
    for peer in peers:
        other = graph.nodes[peer]
        assert other.category == node.category
        assert abs(graph.depth(peer) - graph.depth(name)) <= 1
        assert 0.5 * node.cost <= other.cost <= 1.5 * node.cost


def test_graph_parses_the_base_games_trailing_commas(graph_module, tmp_path):
    """Six base-game templates are not strict JSON; reading them must work.

    Python rejects a trailing comma, the game does not. Whitespace-exact
    tolerance matters: a template we cannot read would silently contribute
    zero nodes, which looks exactly like a template with no content.
    """
    broken = tmp_path / "TIFakeTemplate.json"
    broken.write_text('[{"dataName": "A", "requiredProjectName": "P",},]\n')
    entries = graph_module.load_entries(str(broken))
    assert entries == [{"dataName": "A", "requiredProjectName": "P"}]
    assert "TIFakeTemplate.json" in graph_module.LENIENT_FILES


def test_graph_command_reports_a_node():
    """The CLI is the inventory: an unregistered tool is invisible."""
    proc = run_tiv(
        "graph", "--node", "Project_MissionControlUsageMasked_Expert"
    )
    assert proc.returncode == 0, proc.stdout[-1500:] + proc.stderr[-1000:]
    assert "cost to reach:" in proc.stdout
    assert "unlocks:" in proc.stdout


JOB = REPO / "scripts" / "ai" / "job.py"
DESCRIBE = REPO / "scripts" / "ai" / "describe.py"
BUNDLE = REPO / "scripts" / "analysis" / "bundle.py"
STYLE = REPO / "scripts" / "analysis" / "style.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def job():
    sys.path.insert(0, str(REPO / "scripts" / "ai"))
    return _load("job_under_test", JOB)


@pytest.fixture(scope="module")
def describe(job):
    sys.path.insert(0, str(REPO / "scripts" / "ai"))
    sys.path.insert(0, str(REPO / "scripts" / "analysis"))
    return _load("describe_under_test", DESCRIBE)


GOOD_ANSWER = {
    "displayName": "Intermediate Signal Masking",
    "summary": (
        "We spread command traffic across autonomous routines so our orbital "
        "presence reads as ordinary commerce."
    ),
    "description": (
        "Masking command traffic is no longer a matter of hiding a single "
        "transmission. By distributing routine tasking across autonomous "
        "routines, our control network stops looking like a control network: "
        "the volume of orders drops, and what remains resembles the ordinary "
        "chatter of a commercial concern.<br/><br/>The arrangement costs us "
        "nothing in tempo. Our fleets still move where we send them, but the "
        "signature they leave behind no longer scales with the size of the "
        "presence we maintain, which is what the aliens appear to measure."
    ),
}


def test_job_resumes_after_an_interrupted_run(job, tmp_path):
    """Progress is the filesystem: a restart continues from the gap.

    The endpoint serves one caller and the job is ~29 hours, so an
    interrupted run is the normal case, not the failure case.
    """
    run = job.Run.create(
        ["A", "B", "C"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    assert run.pending() == ["A", "B", "C"]
    run.record("A", {"dataName": "A", "status": job.DONE, "verdict": "pass"})
    reopened = job.Run.open(run.root)
    assert reopened.pending() == ["B", "C"]
    assert reopened.result("A")["verdict"] == "pass"


def test_job_never_persists_a_running_state(job, tmp_path):
    """A killed process must not leave an entry stuck 'in progress'.

    There is deliberately no state a resume could misread: an item file means
    done, its absence means try again.
    """
    run = job.Run.create(
        ["A"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    assert not os.listdir(os.path.join(run.root, "items"))
    assert all(
        item["status"] == "pending" for item in run.manifest["items"].values()
    )
    # A file on disk wins over a manifest that disagrees (crash between the
    # two writes), so the work is not repeated.
    run.record("A", {"dataName": "A", "status": job.DONE})
    run.manifest["items"]["A"]["status"] = "pending"
    run.save()
    assert job.Run.open(run.root).pending() == []


def test_job_gives_up_after_the_attempt_limit(job, tmp_path):
    """A model that keeps failing must not be retried forever."""
    run = job.Run.create(
        ["A"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    for _ in range(job.MAX_ATTEMPTS - 1):
        run.record("A", {"dataName": "A", "status": job.FAILED})
        assert run.pending() == ["A"]
    run.record("A", {"dataName": "A", "status": job.FAILED})
    assert run.pending() == []
    assert run.counts()["done"] == 0


def test_job_lock_refuses_a_second_writer(job, tmp_path):
    """Two runs against the shared endpoint is the collision to avoid."""
    run = job.Run.create(
        ["A"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    lock_path = os.path.join(run.root, ".lock")
    Path(lock_path).write_text('{"pid": 1, "since": "now"}')
    with pytest.raises(job.RunLocked):
        run.lock().acquire()


def test_job_takes_over_a_stale_lock(job, tmp_path):
    """A crashed run must not block the next one."""
    run = job.Run.create(
        ["A"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    Path(os.path.join(run.root, ".lock")).write_text(
        '{"pid": 999999, "since": "then"}'
    )
    with run.lock() as lock:
        assert lock.acquired


def test_describe_records_a_passing_candidate(describe, job, tmp_path):
    """The happy path writes to reviews/ and leaves Mods/ untouched."""
    before = snapshot(MODS)
    code = describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1"],
        chat=lambda prompt, **k: json.dumps(GOOD_ANSWER),
        reviews=str(tmp_path),
    )
    assert code == 0
    run = job.Run.latest(str(tmp_path))
    assert run.counts()["done"] == 1
    item = run.result("Project_BiosphereGenesis")
    assert item["verdict"] == "pass"
    assert item["candidate"]["displayName"] == GOOD_ANSWER["displayName"]
    assert item["raw"].strip().startswith("{")
    assert snapshot(MODS) == before, "describe must never write Mods/"


def test_describe_fails_a_candidate_quoting_numbers(describe, job,
                                                    tmp_path):
    """The model's real habit -- restating percentages -- must not pass.

    Measured on five live calls: it wrote "cuts the signal by 28%" when the
    effect line already prints that. The gate has to catch it, because the
    reviewer should be reading prose, not auditing arithmetic.
    """
    bad = dict(GOOD_ANSWER)
    bad["description"] = (
        "We cut the retaliation signal by 28% while raising presence by "
        "39%.<br/><br/>That margin holds as long as our fleets stay inside "
        "the modelled envelope, and it does not require new hulls or new "
        "weapons, only a different way of issuing orders to the ones we "
        "already have in service across the system."
    )
    describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1"],
        chat=lambda prompt, **k: json.dumps(bad),
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    item = run.result("Project_BiosphereGenesis")
    assert item["verdict"] == "fail"
    assert "T2" in [problem["rule"] for problem in item["problems"]]


def test_describe_repair_shows_the_model_its_rejection(describe, job,
                                                       tmp_path):
    """A retry must carry the reason, not just repeat the request.

    Measured on the Inkling batch: three of sixteen failures were the same
    mistake (T4 stat dumps), which a blind re-roll reproduces. Quoting the
    rule and the offending text is the only thing that differs between a
    retry and a re-roll, so it is what the test pins down.
    """
    bad = dict(GOOD_ANSWER)
    bad["description"] = (
        "We cut the retaliation signal by 28% while raising presence by "
        "39%.<br/><br/>That margin holds as long as our fleets stay inside "
        "the modelled envelope, and it does not require new hulls or new "
        "weapons, only a different way of issuing orders to the ones we "
        "already have in service across the system."
    )
    seen = {}

    def first(prompt, **k):
        seen["first"] = prompt
        return json.dumps(bad)

    describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1"],
        chat=first,
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    assert run.result("Project_BiosphereGenesis")["verdict"] \
        == "fail"

    def second(prompt, **k):
        seen["repair"] = prompt
        return json.dumps(GOOD_ANSWER)

    describe.main(
        ["--new", "Project_BiosphereGenesis", "--repair",
         "--limit", "1"],
        chat=second,
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    item = run.result("Project_BiosphereGenesis")
    assert item["verdict"] == "pass"
    assert item["attempt"] == 2
    assert "PREVIOUS ATTEMPT WAS REJECTED" in seen["repair"]
    assert "T2" in seen["repair"], "the rule id must be named"
    assert "cut the retaliation signal by 28%" in seen["repair"], \
        "the offending text must be quoted back"
    assert "PREVIOUS ATTEMPT" not in seen["first"], \
        "a first attempt has nothing to repair"
    assert item["history"][0]["candidate"]["description"] == bad["description"]
    assert "T2" in [p["rule"] for p in item["history"][0]["problems"]]


def test_describe_repair_leaves_passing_entries_alone(describe, job, tmp_path):
    """`--repair` must not re-roll work that already passed the gate.

    Re-asking a passing entry spends a call, produces different prose and
    gives the reviewer a second opinion nobody requested.
    """
    describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1"],
        chat=lambda prompt, **k: json.dumps(GOOD_ANSWER),
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    assert run.result("Project_BiosphereGenesis")["verdict"] \
        == "pass"

    describe.main(
        ["--new", "Project_BiosphereGenesis", "--repair",
         "--limit", "1"],
        chat=lambda *a, **k: pytest.fail("nothing left to repair"),
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    item = run.result("Project_BiosphereGenesis")
    assert item["attempt"] == 1, "the passing attempt must be left in place"


def test_describe_dry_run_writes_nothing(describe, tmp_path):
    """`--dry-run` must not create a run, a lock or an item."""
    describe.main(
        ["--new", "Project_25mmLightRapidAutocannon", "--dry-run"],
        chat=lambda *a, **k: pytest.fail("dry run must not call the model"),
        reviews=str(tmp_path),
    )
    assert not os.path.exists(os.path.join(str(tmp_path), "")) or not [
        name for name in os.listdir(str(tmp_path)) if name != ""
    ]


def test_reviews_dir_is_not_shipped():
    """`reviews/` is a working area, like `backup/`: never in the repo."""
    text = (REPO / ".gitignore").read_text()
    assert "/reviews/" in text


def test_describe_all_queues_only_mod_authored_entries(describe, tmp_path):
    """`--all` must not rewrite the base game.

    The bundle merges base and mod so prereqs resolve, but only the mod's own
    1128 projects and 25 techs are ours to rename. Queueing the merged table
    would have added 739 base-game projects -- found while drawing the first
    review sample, not by a test (v2.2.1).
    """
    bundle_module = sys.modules["bundle"]
    context = bundle_module.Context()
    names = context.mod_names()
    # 1,137 since v2.51.0 deleted the two oversized station lasers and the
    # projects that only unlocked them (notes row 90).
    assert len(context.mod_projects) == 1137
    assert len(context.mod_techs) == 25
    assert len(names) == len(context.mod_projects) + len(context.mod_techs)
    base_only = set(context.projects) - set(context.mod_projects)
    assert base_only, "the fixture assumes a base game is installed"
    assert not base_only & set(names)


def test_describe_sends_the_model_it_records(describe, job, tmp_path):
    """`--model` must reach the request, not just the manifest.

    It was recorded and never sent, so a run labelled with one model was
    actually produced by whichever model the environment pointed at -- which
    would have silently invalidated a model comparison (v2.6.0).
    """
    seen = {}

    def fake_chat(prompt, **kwargs):
        seen.update(kwargs)
        return json.dumps(GOOD_ANSWER)

    describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1",
         "--model", "some-other-model"],
        chat=fake_chat,
        reviews=str(tmp_path),
    )
    assert seen.get("model") == "some-other-model"
    run = job.Run.latest(str(tmp_path))
    assert run.manifest["model"] == "some-other-model"


def test_job_counts_add_up(job, tmp_path):
    """done + pending + exhausted == total, always.

    A negative `exhausted` was printed when a failure was counted twice; the
    number answers "how much is left", so it has to be a partition.
    """
    run = job.Run.create(
        ["A", "B", "C"], model="m", style_version="s", prompt_sha="p",
        parent=str(tmp_path),
    )
    run.record("A", {"dataName": "A", "status": job.DONE})
    run.record("B", {"dataName": "B", "status": job.FAILED})
    counts = run.counts()
    assert counts["total"] == 3
    assert counts["done"] == 1
    assert counts["pending"] == 2
    assert counts["exhausted"] == 0
    assert counts["done"] + counts["pending"] + counts["exhausted"] == 3


def test_describe_survives_an_endpoint_error(describe, job, tmp_path):
    """One failed call records an error and the loop carries on.

    A read timeout killed a 16-entry batch at entry 7. The endpoint is shared
    and will time out again; the run must lose the call, not the batch.
    """

    def flaky(prompt, **kwargs):
        # Match the bundle's dataName, not "25mm": the style prompt mentions a
        # 25mm autocannon as an example, so a loose match fails both entries.
        if '"dataName": "Project_25mmLightRapidAutocannon"' in prompt:
            raise RuntimeError("read timed out")
        return json.dumps(GOOD_ANSWER)

    describe.main(
        ["--new", "Project_25mmLightRapidAutocannon",
         "Project_BiosphereGenesis", "--limit", "2"],
        chat=flaky,
        reviews=str(tmp_path),
    )
    run = job.Run.latest(str(tmp_path))
    counts = run.counts()
    assert counts["done"] == 1, "the second entry must still be processed"
    errored = run.result("Project_25mmLightRapidAutocannon")
    assert errored["verdict"] == "error"
    assert "read timed out" in errored["error"]
    assert counts["pending"] == 1, "a failed call stays retryable"


def test_style_rejects_stat_sheets_but_allows_designations():
    """A calibre is a name; a salvo size is a statistic.

    Inkling wrote "fires a salvo of 8 shots with a 4 s cooldown, drawing from a
    magazine of 8000 ... The weapon itself comes in at 2 tons". Every one of
    those numbers was in the bundle, so the old rule (numbers must appear in
    the facts) allowed the whole spec sheet through (v2.8.0).
    """
    style = _load("style_under_test", STYLE)
    facts = "25mm Light Rapid Autocannon TIGunTemplate"
    clean_text = (
        "We fit a 25mm autocannon to our hulls, trading magazine depth for "
        "reach on the hulls that can carry it.<br/><br/>The weapon suits "
        "commanders who expect to close with the enemy rather than trade fire "
        "across a system, and it keeps our screening ships useful long after "
        "the first exchange."
    )
    clean = style.check(
        "25mm Light Rapid Autocannon",
        "A 25mm autocannon for hull mounts.",
        clean_text,
        facts=facts,
    )
    assert clean == [], clean

    statsheet = style.check(
        "25mm Light Rapid Autocannon",
        "A 25mm autocannon for hull mounts.",
        clean_text + "<br/><br/>It fires a salvo of 8 shots with a 4 s "
        "cooldown from a magazine of 8000, and the weapon weighs 2 tons.",
        facts=facts + " 8 4 8000 2",
    )
    assert any(p["rule"] == "T4" for p in statsheet), statsheet


def test_style_allows_acronyms_the_game_itself_uses():
    """`N5` was rejecting the game's own vocabulary.

    "Gibraltar GDP Surge" failed because GDP was not in the allowlist, although
    the effect it describes is literally a GDP effect. If the acronym appears
    in the entry's facts, it is vocabulary (v2.10.0).
    """
    style = _load("style_under_test2", STYLE)
    problems = style.check(
        "Gibraltar GDP Surge",
        "A one-time GDP lift for the region.",
        "A fixed crossing turns a maritime barrier into a land route, and the "
        "regional economy grows with it.<br/><br/>Trade that used to cross by "
        "sea now moves overland, and the corridor supports the industries "
        "already established on both shores.",
        facts="<region> gains a one-time 10% increase in GDP",
    )
    assert not [p for p in problems if p["rule"] == "N5"], problems

    unknown = style.check("Gibraltar QXV Surge", "A one-time lift.", None)
    assert any(p["rule"] == "N5" for p in unknown), unknown


APPLY = REPO / "scripts" / "mods" / "apply_drafts.py"


@pytest.fixture(scope="module")
def apply_module():
    sys.path.insert(0, str(REPO / "scripts" / "ai"))
    sys.path.insert(0, str(REPO / "scripts" / "analysis"))
    sys.path.insert(0, str(REPO / "scripts" / "mods"))
    return _load("apply_under_test", APPLY)


def _fake_run(job, reviews: Path, candidate: dict, verdict: str = "pass",
              current: dict | None = None):
    """A one-entry run on disk, so `apply` reads a real run directory."""
    run = job.Run.create(
        ["Project_BiosphereGenesis"],
        model="test", style_version="test", prompt_sha="0",
        parent=str(reviews),
    )
    item = {
        "dataName": "Project_BiosphereGenesis",
        "status": "done" if verdict == "pass" else "failed",
        "verdict": verdict,
        "flags": [],
        "bundle": {
            "kind": "project", "description_needed": False,
            "prereqs": [], "unlocks": [], "effects": [],
            "in_game_name": "Biosphere Genesis",
        },
        "candidate": candidate,
        "problems": [] if verdict == "pass" else [
            {"rule": "T2", "message": "states a percentage"}
        ],
        "raw": "{}",
    }
    if current is not None:
        item["current"] = current
    run.record("Project_BiosphereGenesis", item)
    return run


def test_apply_dry_run_changes_nothing(apply_module, job, mods_copy, tmp_path):
    """The default must be a preview: this is the step players feel."""
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    })
    before = snapshot(mods_copy)
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"),
    ])
    assert code == 0
    assert snapshot(mods_copy) == before
    assert not (tmp_path / "backup").exists(), "a dry run takes no snapshot"


def test_apply_writes_name_and_summary_and_drops_the_description(
    apply_module, job, mods_copy, tmp_path
):
    """`D0`: a draft with no description removes the old paragraph."""
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    })
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"), "--write", "--quiet",
    ])
    assert code == 0
    style = _load("style_under_test3", STYLE)
    loc = style.load_loc(
        str(mods_copy / "Localization" / "en" / "TIProjectTemplate.en")
    )
    key = "Project_BiosphereGenesis"
    assert loc[f"TIProjectTemplate.displayName.{key}"] == \
        "Masked Mission Control - Intermediate"
    assert loc[f"TIProjectTemplate.summary.{key}"].startswith("We hide")
    assert f"TIProjectTemplate.description.{key}" not in loc, \
        "the description line should be gone, not left stale"


def test_apply_snapshots_mods_before_writing(apply_module, job, mods_copy,
                                             tmp_path):
    """A rewrite that goes wrong has to be recoverable from `backup/`."""
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    })
    backup = tmp_path / "backup"
    apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(backup), "--write", "--quiet",
    ])
    archives = list(backup.glob("data-*.tar.gz"))
    assert len(archives) == 1
    import tarfile
    with tarfile.open(archives[0]) as archive:
        names = archive.getnames()
    assert any(name.endswith("TIProjectTemplate.en") for name in names), \
        "the snapshot must contain the file that was rewritten"


def test_apply_refuses_a_failed_draft(apply_module, job, mods_copy, tmp_path):
    """A gate failure is a decision for a human, not a line to write."""
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masking",
        "summary": "We mask.",
        "description": None,
    }, verdict="fail")
    before = snapshot(mods_copy)
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"), "--write", "--quiet",
    ])
    assert code == 1
    assert snapshot(mods_copy) == before


def test_apply_leaves_a_line_that_moved_since_the_draft(
    apply_module, job, mods_copy, tmp_path, capsys
):
    """A draft is older than the file, and `current` is the text it saw.

    v2.50.0's three deliberate names were reverted by the v2.55.0 deslop apply
    for exactly this reason: its drafts predated the edits, and `apply` only
    asked whether a draft differs from the file, never whether its premise
    still holds (notes row 97). The answer is per field, so a summary that
    still matches is written while the name that moved is left alone.
    """
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    }, current={
        # The title is not what the file says: somebody renamed this entry
        # after the draft was written, so the draft's premise is gone. The
        # summary below IS what the file says, so that field still lands.
        "displayName": "Masked Mission Control",
        "summary": "A heavier share of national investment directed toward "
                   "the Environment priority.",
    })
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"), "--write", "--quiet",
    ])
    assert code == 0
    out = capsys.readouterr().out
    assert "stale Project_BiosphereGenesis displayName" in out
    style = _load("style_under_test_stale", STYLE)
    loc = style.load_loc(
        str(mods_copy / "Localization" / "en" / "TIProjectTemplate.en")
    )
    key = "Project_BiosphereGenesis"
    assert loc[f"TIProjectTemplate.displayName.{key}"] == \
        "Biosphere Genesis", \
        "the line is not the one the draft was written against"
    assert loc[f"TIProjectTemplate.summary.{key}"].startswith("We hide"), \
        "the fields the draft still matches are written"


def test_apply_writes_a_draft_the_file_still_matches(
    apply_module, job, mods_copy, tmp_path
):
    """The guard must not block the ordinary case: a fresh draft lands."""
    reviews = tmp_path / "reviews"
    _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    }, current={
        "displayName": "Biosphere Genesis",
        "summary": "A heavier share of national investment directed toward "
                   "the Environment priority.",
    })
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"), "--write", "--quiet",
    ])
    assert code == 0
    style = _load("style_under_test_fresh", STYLE)
    loc = style.load_loc(
        str(mods_copy / "Localization" / "en" / "TIProjectTemplate.en")
    )
    key = "Project_BiosphereGenesis"
    assert loc[f"TIProjectTemplate.displayName.{key}"] == \
        "Masked Mission Control - Intermediate"


def test_n7_rejects_a_name_that_ends_in_technology():
    """The base game says "Technology" in a name 1 time in 947 entries.

    Measured on both localization trees (0/193 base techs, 1/754 base
    projects). The model kept "Advanced Quantum Core Fission Reactor
    Technology" verbatim, which is the shape that reads as generated, so the
    gate has to say so rather than relying on the prompt (notes row 52).
    """
    style = _load("style_under_test4", STYLE)
    summary = "We build a reactor around a quantum core."
    problems = style.check(
        "Advanced Quantum Core Fission Reactor Technology", summary, None,
        facts="",
    )
    assert [p["rule"] for p in problems] == ["N7"], problems
    assert not style.check("Quantum Core Reactor", summary, None, facts="")
    assert not style.check("Applied Quantum Technology Group", summary, None,
                           facts=""), "only the trailing word is a tell"


def test_n8_rejects_a_name_that_names_a_tier():
    """No base template names anything by tier: 0 of 947 across 72 files.

    The mod does it 33 times ("Point Defense Array - Tier 0"), and "Tier 0" is
    our bookkeeping rather than a thing in the world. Each tier is its own
    project, so it is also the shape that produced near-identical names.
    """
    style = _load("style_under_test5", STYLE)
    summary = "A basic point defense battery for outposts."
    description = (
        "We field a battery of defensive weaponry to protect the hab from "
        "attack.<br/><br/>It stands watch over the outpost and answers "
        "incoming threats without waiting for a human decision, so the "
        "defense keeps pace with our wider work rather than falling behind."
    )
    problems = style.check("Point Defense Array - Tier 0", summary,
                           description, facts="Tier 0")
    assert "N8" in [p["rule"] for p in problems], problems
    assert not [
        p for p in style.check("Outpost Point Defense Array", summary,
                               description, facts="")
        if p["rule"] == "N8"
    ]


def test_t4_ignores_a_digit_that_is_the_entry_s_own_name():
    """The model repeats the name it was given; that is not a statistic.

    "Micro Missile Bay MRK1" failed `T4` because prose echoed "MRK1" -- a
    designation, exactly like the "25mm" the rule already allowed. Measured on
    the Inkling batch: this was one of two false positives among 39 passes.
    """
    style = _load("style_under_test6", STYLE)
    text = (
        "We build the Micro Missile Bay MRK1 as a compact launcher for fast "
        "micro missiles, mounted on a single hull.<br/><br/>It is meant to "
        "deliver repeated small explosive hits rather than one heavy strike, "
        "giving a ship a swarm-like capability without the weight of a larger "
        "weapon system, and it rides a hull as a dedicated offensive module."
    )
    problems = style.check("Micro Missile Bay MRK1",
                           "A compact launcher for fast micro missiles.",
                           text, facts="MRK1")
    assert not [p for p in problems if p["rule"] == "T4"], problems
    # A real statistic in the same paragraph is still caught.
    dumped = text + " It carries a magazine of 400 and a cooldown of 45 s."
    assert "T4" in [
        p["rule"] for p in style.check("Micro Missile Bay MRK1", "A launcher.",
                                       dumped, facts="MRK1")
    ]


def test_t4_strips_a_two_character_designation_but_not_a_decimal():
    """"Model 01" is a name; "0.6 GW" is a statistic, and both contain digits.

    The first allowance used a length guard, which missed "01" and left one
    repaired entry failing for its own name (v2.16.0). A boundary guard is
    what makes a short token safe: replacing "0" as a bare substring would eat
    the zero in "0.6" and hide the statistic the rule exists to catch.
    """
    style = _load("style_under_test7", STYLE)
    prose = (
        "Model 01 is the opening step in that effort: a controlled approach "
        "to plasma cannon development rather than a finished weapon."
    )
    problems = style.check("Prototype Plasma Cannon - Model 01",
                           "A first step toward plasma cannons.", prose,
                           facts="")
    assert not [p for p in problems if p["rule"] == "T4"], problems
    leaked = prose + " It draws 0.6 GW at peak and holds a charge for 400 s."
    assert "T4" in [
        p["rule"] for p in style.check("Prototype Plasma Cannon - Model 01",
                                       "A first step.", leaked, facts="")
    ]


def test_t2_allows_a_hardpoint_count_in_the_name():
    """`x1`..`x6` says how many units share the mount, and it scales them.

    Measured on the mod's drives: `PebbleBedTorchx1` is 450 kN, `x2` 900 kN,
    `x6` 2.7 MN; `QuantumFluxAccelerator_Mk5x1` is 88,128 N against 528,768 N
    for `Mk5x6`. The count is therefore part of the machine's name, and a
    draft that keeps it is not inventing a figure. Counting it as one refused
    67 of 68 `T2` failures in the first 164 hardware attempts, every time for
    a name the mod already ships -- and the one leftover was `Mk4x5`, the
    closed-up spelling of the same label.
    """
    style = _load("style_under_test8", STYLE)
    line = "A pebble-bed fusion torch that trades fuel for enormous thrust."
    for name in ("Pebble Bed Torch x1", "Quantum Cascade Drive Mk1 x1",
                 "Quantum Flux Accelerator Mk4x5"):
        problems = style.check(name, None, line, facts="thrust 450000 EV 2500",
                               summary_required=False, shape="line")
        assert not [p for p in problems if p["rule"] == "T2"], (name, problems)
    # A figure that is not a label is still an invented statistic.
    invented = style.check("Pebble Bed Torch 4000", None, line,
                           facts="thrust 450000 EV 2500",
                           summary_required=False, shape="line")
    assert "T2" in [p["rule"] for p in invented], invented


@pytest.fixture(scope="module")
def context():
    """One merged `Context` for the tests that need real data."""
    sys.path.insert(0, str(REPO / "scripts" / "analysis"))
    return _load("bundle_under_test", BUNDLE).Context()


def test_ladder_rung_is_read_from_the_data_name(context):
    """The rung number is data, so four spellings must agree on it.

    Measured across the mod: 161 rungs were written as "Mk3" (98), "IV" (32),
    with no mark at all (29) and "Turret. Version Three" (2) -- one family,
    four styles, which is what players read as inconsistency (notes row 71).
    """
    assert context.ladder_rung("Project_CascadeExtractionMetals_Mk3") == 3
    assert context.ladder_rung("Project_MediumMiningRefiningModule_Mk2") == 2
    assert context.ladder_rung("Project_Twinspire_Mk2") == 2
    assert context.ladder_rung("Project_ResonantTurret_Mk3") == 3
    assert context.ladder_rung("ResonantMaelstrom_Three") == 3
    assert context.ladder_rung(
        "Project_BiosphereGenesis"
    ) is None
    assert context.ladder_rung("QuantumFluxAccelerator_Mk5x1") is None
    # Closed-up form: no separator, so the numeral is only visible by the
    # lowercase letter in front of it.
    assert context.ladder_rung("Project_QuantumCoreFissionReactor_Mk1") == 1
    assert (
        context.ladder_rung("Project_AdvancedQuantumCoreFissionReactor_Mk2")
        == 2
    )


def test_gate_requires_the_rung_mark(context):
    """A rung without its mark is refused, whether a project or hardware."""
    bundle = context.rich_bundle("Project_CascadeExtractionMetals_Mk3")
    prose = {
        "summary": "A cascade that lifts metal yield from every mine we run.",
        "description": None,
    }
    ok = context.grade("Project_CascadeExtractionMetals_Mk3", bundle,
                       {"displayName": "Cascade Extraction: Metals Mk3",
                        **prose})
    assert not [p for p in ok if p["rule"] == "N10"], ok
    for bad in ("Cascade Extraction Metals IV", "Cascade Metal Processing"):
        problems = context.grade("Project_CascadeExtractionMetals_Mk3", bundle,
                                 {"displayName": bad, **prose})
        assert "N10" in [p["rule"] for p in problems], (bad, problems)

    hardware = context.hardware_bundle("ResonantMaelstrom_Three")
    line = {
        "summary": None,
        "description": (
            "A turret that fires resonant kinetic slugs at close range."
        ),
    }
    current = {"displayName": "Resonant Maelstrom Turret Mk3", **line}
    assert not [p for p in context.grade("ResonantMaelstrom_Three", hardware,
                                         current) if p["rule"] == "N10"]
    stale = context.grade(
        "ResonantMaelstrom_Three", hardware,
        {"displayName": "Resonant Maelstrom Turret. Version Three", **line},
    )
    assert "N10" in [p["rule"] for p in stale], stale


TIER_ITEM = {
    "dataName": "Project_EarlyPointDefenseArray",
    "verdict": "pass",
    "flags": [],
    "candidate": {
        "displayName": "Point Defense Array - Tier 0",
        "summary": "A basic point defense battery for habitat outposts.",
        "description": (
            "We field a battery of defensive weaponry to protect the hab "
            "from attack.<br/><br/>It stands watch over the outpost and "
            "answers incoming threats without waiting for a human decision, "
            "so the defense keeps pace with our wider work rather than "
            "falling behind as new technologies come online and the threat "
            "grows heavier."
        ),
    },
    "problems": [],
    "bundle": {
        "kind": "project",
        "description_needed": True,
        "in_game_name": "Point Defense Array - Tier 0",
        "prereqs": [],
        "unlocks": [],
        "effects": [],
    },
}


def test_recheck_grades_a_draft_with_today_s_rules(describe, context):
    """"How much residue is left" is a question for today's gate.

    Eleven entries of the first bulk batch were graded before `N7` and `N8`
    existed; trusting their recorded verdict would leave drafts in place that
    the current rules reject, and would under-report the repair queue.
    """
    problems = context.recheck(TIER_ITEM)
    assert [p["rule"] for p in problems] == ["N8"], problems


def test_rejected_items_reaches_a_draft_that_only_fails_today(
    describe, job, context, tmp_path
):
    """`--repair` must not trust a verdict written this morning."""
    reviews = tmp_path / "reviews"
    run = job.Run.create(
        ["Project_EarlyPointDefenseArray"], model="test", style_version="test",
        prompt_sha="0", parent=str(reviews),
    )
    run.record("Project_EarlyPointDefenseArray", dict(TIER_ITEM))
    assert describe.rejected_items(run, context) == [
        "Project_EarlyPointDefenseArray"
    ]
    assert describe.rejected_items(run) == [], \
        "without a context it can only trust the recorded verdict"


def test_rename_candidates_are_only_the_names_that_break_a_rule(describe,
                                                                context):
    """A rename pass must be narrow, or it churns names that are fine.

    Measured: the model keeps a name unless it is clearly wrong, so asking all
    1,153 entries to reconsider produces 42 kept names out of 69 and a handful
    of new defects. Asking only the entries that fail a naming rule today
    produces only work that is needed.

    Driven from a stub rather than from whatever Mods/ currently ships. This
    test used to assert that the shipped "... - Tier 0" name was a candidate,
    which stopped being true the moment that name was fixed -- it was measuring
    the data instead of the rule.
    """

    class _Stub:
        def __init__(self, names):
            self.names = names

        def mod_names(self):
            return list(self.names)

        def in_game_name(self, name):
            return self.names[name]

        def bundle(self, name):
            # The queue also asks `N12`, which needs the entry's effects; a
            # stub with none is the case where only the name rules apply.
            return {"affects": []}

    stub = _Stub({
        "Project_Tiered": "Point Defense Array - Tier 0",
        "Project_Plain": "Signal Masking",
    })
    candidates = describe.rename_candidates(stub)
    assert list(candidates) == ["Project_Tiered"], candidates
    problems = candidates["Project_Tiered"]["problems"]
    assert "N8" in [p["rule"] for p in problems], problems

    prompt = describe.build_prompt(
        context.bundle("Project_EarlyPointDefenseArray"), context,
        candidates["Project_Tiered"],
    )
    assert "PREVIOUS ATTEMPT WAS REJECTED" in prompt
    assert "N8" in prompt, "the rename prompt names the rule that failed"
    assert "summary" not in prompt.split("Previous answer:")[1].split(
        "\n\n"
    )[0], "no empty fields are quoted back"


def test_exclude_recorded_skips_finished_entries(describe, job, tmp_path):
    """Chunking a 1,153-entry bulk must not re-draft finished entries."""
    reviews = tmp_path / "reviews"
    run = job.Run.create(["Project_Accordance"], model="test",
                         style_version="test", prompt_sha="0",
                         parent=str(reviews))
    run.record("Project_Accordance",
               dict(TIER_ITEM, dataName="Project_Accordance"))
    kept = describe.exclude_recorded(
        ["Project_Accordance", "Project_BastionProtocols"],
        [str(run.root)], str(reviews),
    )
    assert kept == ["Project_BastionProtocols"]


def test_n9_refuses_a_name_another_entry_already_uses(describe, context):
    """The mod ships 1,153 names with 0 duplicates; drafts must not add any.

    Measured on the rename pass: three entries came back as "Control Point
    Capacity" in one batch, because each draft was only compared against the
    shipped text and never against its siblings. The base game tolerates
    duplicates (7 projects called "Talent Development"); this mod does not, and
    a duplicate row in the research list is exactly the "these all read the
    same" complaint that started the phase (notes row 56).
    """
    shipped = context.in_game_name("Project_Accordance")
    clash = context.name_collision("Project_BastionProtocols", shipped)
    assert clash == "Project_Accordance", clash
    assert context.name_collision("Project_Accordance", shipped) is None, \
        "an entry may keep its own name"

    taken = {"control point capacity": "Project_ControlPointLedgerExpansion"}
    prompt_context = {"displayName": "Control Point Capacity"}
    assert style_fold(prompt_context["displayName"]) in taken
    problems = context.recheck(dict(
        TIER_ITEM,
        dataName="Project_BastionProtocols",
        candidate={"displayName": shipped, "summary": "A wall of protocols.",
                   "description": TIER_ITEM["candidate"]["description"]},
    ))
    assert "N9" in [p["rule"] for p in problems], problems


def style_fold(name: str) -> str:
    return _load("style_under_test8", STYLE).fold_name(name)


def test_apply_merges_a_chain_of_runs(apply_module, job, mods_copy, tmp_path):
    """The final text for one entry can live in any run of the chain.

    A bulk run, then its repair, then the repair of the repair: reading only
    the newest run would ship nothing for entries that passed on the first
    attempt, and reading only the oldest would ship text the gate has since
    rejected.
    """
    reviews = tmp_path / "reviews"
    first = _fake_run(job, reviews, {
        "displayName": "Masked Mission Control - Intermediate",
        "summary": "We hide command traffic inside ordinary orbital business.",
        "description": None,
    })
    second = _fake_run(job, reviews, {
        "displayName": "Mission Control Masking - Intermediate",
        "summary": "We spread command traffic to read as ordinary traffic.",
        "description": None,
    })
    merged, failed = apply_module.merge_runs([first, second])
    entry = merged["Project_BiosphereGenesis"]
    assert entry["candidate"]["displayName"].startswith("Mission Control"), \
        "the newest accepted draft wins"
    assert not failed

    older_pass = _fake_run(job, reviews, {
        "displayName": "Third Try", "summary": "A third summary of the work.",
        "description": None,
    })
    broken = _fake_run(job, reviews, {
        "displayName": "Masking", "summary": "We mask.", "description": None,
    }, verdict="fail")
    merged, failed = apply_module.merge_runs([older_pass, broken])
    assert merged["Project_BiosphereGenesis"]["verdict"] == \
        "pass", "a newer failure must not erase an accepted draft"
    assert not failed


def test_apply_refuses_a_duplicate_name(apply_module, job, mods_copy,
                                        tmp_path):
    """Two rows with one name is what the players complained about.

    The gate compares drafts inside a run and `recheck` compares against the
    shipped text, so a chain where run A's final name equals run B's slips
    through both. The door checks the finished set (notes row 58).
    """
    reviews = tmp_path / "reviews"
    run = job.Run.create(
        ["Project_BiosphereGenesis", "Project_Accordance"],
        model="test", style_version="test", prompt_sha="0",
        parent=str(reviews),
    )
    shared = "Masked Mission Control"
    for name in run.manifest["items"]:
        run.record(name, {
            "dataName": name, "status": "done", "verdict": "pass",
            "flags": [], "problems": [],
            "bundle": {"kind": "project", "description_needed": False,
                       "prereqs": [], "unlocks": [], "effects": [],
                       "in_game_name": shared},
            "candidate": {
                "displayName": shared,
                "summary": "We hide command traffic in plain sight.",
                "description": None,
            },
        })
    before = snapshot(mods_copy)
    code = apply_module.main([
        "--reviews", str(reviews), "--mods", str(mods_copy),
        "--backup", str(tmp_path / "backup"), "--write", "--quiet",
    ])
    assert code == 0, "the first of a colliding pair is written"
    style = _load("style_under_test9", STYLE)
    loc = style.load_loc(
        str(mods_copy / "Localization" / "en" / "TIProjectTemplate.en")
    )
    claimed = [
        key for key, value in loc.items()
        if value == shared and key.split(".")[-1] in run.manifest["items"]
    ]
    assert len(claimed) == 1, (
        "exactly one row may take the shared name; the other was refused, "
        f"not silently duplicated ({claimed})"
    )
    assert snapshot(mods_copy) != before, "the accepted draft is written"


REFERENCE = REPO / "scripts" / "analysis" / "reference.py"


@pytest.fixture(scope="module")
def reference():
    return _load("reference_under_test", REFERENCE)


def test_reference_table_lists_every_kind_with_its_text(reference, context):
    """One table for the whole mod, hardware included.

    The greps that end a phase need everything the player can read in one
    place. Drafts only exist for projects and techs, so hardware rows carry the
    shipped text -- and the `was` column is what makes a rename reviewable.
    """
    items = reference.rows(context, {})
    kinds = {item["kind"] for item in items}
    assert {"project", "tech"} <= kinds, kinds
    assert "gun" in kinds or "tigun" in kinds, kinds
    project = [i for i in items if i["kind"] == "project"][0]
    assert project["dataName"] and project["displayName"]
    assert project["source"] == "shipped"

    table = reference.render_tsv(items[:3])
    assert table.splitlines()[0].startswith("kind\tdataName")


def test_duplicate_names_only_compare_within_a_kind():
    """A technology and the project that unlocks it share a name on purpose.

    Three `Quantum Cascade Drive Mk I/II/III` pairs ship that way, so a
    cross-kind rule would refuse a rename that the mod has always done. Within
    a kind the mod has no duplicates at all (notes row 60).
    """
    style = _load("style_under_test10", STYLE)
    pairs = [
        ("Project_A", "Quantum Cascade Drive Mk I", "project"),
        ("Tech_A", "Quantum Cascade Drive Mk I", "tech"),
        ("Project_B", "Quantum Cascade Drive Mk I", "project"),
    ]
    duplicates = style.duplicate_names(pairs)
    assert duplicates == {"Project_B": "Project_A"}, duplicates


def test_hardware_gets_one_line_not_a_paragraph(context):
    """The base game describes hardware in one sentence: median 81 characters.

    Measured across the base templates: 0 of 233 gun descriptions use
    `<br/><br/>`, while mod projects get 2-3 paragraphs. A gun described like a
    project is the "these don't sound like the game" complaint in reverse
    (notes row 61).
    """
    bundle = context.hardware_bundle("HypervelocityKineticCannon_Maelstrom")
    assert bundle["kind"] == "hardware"
    assert bundle["stats"]["salvo_shots"] == 3
    assert bundle["unlocked_by"]["name"]

    line = ("A spinal kinetic cannon that trades rate of fire for a single "
            "heavy strike against armoured targets.")
    problems = context.recheck({
        "dataName": "HypervelocityKineticCannon_Maelstrom",
        "candidate": {"displayName": "Hypervelocity Kinetic Cannon Mk1",
                      "description": line},
        "bundle": bundle,
    })
    assert not problems, problems

    essay = line + "<br/><br/>" + line
    problems = context.recheck({
        "dataName": "HypervelocityKineticCannon_Maelstrom",
        "candidate": {"displayName": "Hypervelocity Kinetic Cannon Mk1",
                      "description": essay},
        "bundle": bundle,
    })
    assert "D3" in [p["rule"] for p in problems], problems


def test_apply_writes_hardware_text_into_its_own_template(apply_module,
                                                          context):
    """Hardware lives in its own `.en` and JSON, not the project file."""
    edits = apply_module.plan_entry(context, {
        "dataName": "HypervelocityKineticCannon_Maelstrom",
        "candidate": {
            "displayName": "Hypervelocity Kinetic Cannon Mk1",
            "description": "A spinal kinetic cannon built around one heavy "
                           "strike against armoured hulls.",
        },
    })
    keys = {edit["key"] for edit in edits}
    assert keys == {
        "TIGunTemplate.displayName.HypervelocityKineticCannon_Maelstrom",
        "TIGunTemplate.description.HypervelocityKineticCannon_Maelstrom",
    }, keys
    assert apply_module.template_for(
        context, "HypervelocityKineticCannon_Maelstrom") == "TIGunTemplate"


def test_t1_matches_whole_words_not_substrings():
    """'the heuristic models' is English; 'the model' is internal vocabulary.

    A substring test failed a correct entry in the bulk run, because "the
    model" sits inside "the models". The ban is about a model talking about
    itself, and it has to be matched as words (notes row 62).
    """
    style = _load("style_under_test11", STYLE)
    prose = ("The heuristic models weigh the character of a vein before any "
             "drill turns.")
    problems = style.check("Aristocratic Prospecting",
                           "A judgement-led survey of new deposits.", prose,
                           facts="")
    assert not [p for p in problems if p["rule"] == "T1"], problems
    leaked = "Here the model decides which vein to drill first."
    assert "T1" in [
        p["rule"] for p in style.check("Aristocratic Prospecting",
                                       "A judgement-led survey.", leaked,
                                       facts="")
    ]


def test_openings_report_counts_a_habit_across_the_batch():
    """A gate judges one entry; only a batch view sees 99 openings alike.

    Measured in the 1,044-entry run: 305 descriptions opened with one of six
    phrases the base game never uses (0 of 60). That is the "one author on one
    afternoon" complaint, so it needs a number, not a feeling (notes row 64).
    """
    review = _load("review_under_test", REPO / "scripts" / "analysis"
                   / "review.py")
    items = [
        {"dataName": f"Project_{n}", "verdict": "pass",
         "candidate": {"description":
                       "We refine the ore curve.<br/><br/>More."}}
        for n in range(3)
    ] + [{"dataName": "Project_Other", "verdict": "pass",
          "candidate": {"description":
                        "A bridge of steel across the strait."}}]
    groups = review.openings_report(items, 2)
    assert len(groups) == 1
    phrase, names = groups[0]
    assert phrase == "we refine" and len(names) == 3
    assert review.openings_report(items, 5) == [], "the threshold is honoured"
    mixed = [dict(i, verdict="fail") for i in items[:3]]
    assert review.openings_report(mixed, 2) == [], \
        "only accepted drafts count"


def test_deslop_flags_a_measured_opening_without_needing_company(describe):
    """The phrase list is the measurement, so one entry is enough.

    This used to require twenty entries *in the same run*; a run holds sixteen,
    so a small repair pass could never flag anything and reported "nothing to
    repair" for seven real offenders (notes row 87).
    """
    def result(n):
        return {"verdict": "pass",
                "candidate": {"description": f"We refine the seam {n}."}}

    one = {"P0": (result(0), [])}
    problems = describe.cliche_problems(one)
    assert list(problems) == ["P0"]
    assert problems["P0"][0]["rule"] == "S6"
    assert "measured filler opening" in problems["P0"][0]["message"]

    clean = {"P0": ({"verdict": "pass",
                     "candidate": {"description": "The seam is welded."}}, [])}
    assert describe.cliche_problems(clean) == {}

    # A draft that already has a reason is not double-charged for its opening.
    charged = {"P0": (result(0), [{"rule": "D2", "message": "too short"}])}
    assert describe.cliche_problems(charged) == {}


def test_live_grading_and_recheck_agree_on_shape(context):
    """One decision, one place: the live gate and the reviewer must match.

    They disagreed once: hardware was graded by project rules live (`S1`
    "summary missing", `D2` "too short") while `recheck` used the hardware
    shape, so five correct entries failed and then passed a re-grade
    (notes row 65).
    """
    bundle = context.hardware_bundle("140mmTungstenAutocannon_ETC")
    candidate = {
        "displayName": "140mm Tungsten Autocannon",
        "description": "Hull-mounted autocannon firing tungsten rounds at "
                       "high velocity for improved armour penetration.",
    }
    live = context.grade("140mmTungstenAutocannon_ETC", bundle, candidate)
    stored = context.recheck({
        "dataName": "140mmTungstenAutocannon_ETC",
        "bundle": bundle, "candidate": candidate,
    })
    assert live == stored == [], (live, stored)
    assert not [p for p in live if p["rule"] in ("S1", "D2")], live


def test_a_dead_endpoint_stops_the_run(describe, job, tmp_path):
    """186 requests against a 504 proxy is 186 attempts spent on nothing.

    Each entry may be tried three times, so a batch that keeps calling a dead
    backend does not just waste time -- it retires work that would have
    succeeded an hour later (notes row 66).
    """
    def dead(prompt, **kwargs):
        raise RuntimeError("HTTP 504: upstream request timeout")

    code = describe.main(
        ["--new", "Project_25mmLightRapidAutocannon",
         "Project_BiosphereGenesis", "--limit", "2",
         "--max-errors", "2"],
        chat=dead,
        reviews=str(tmp_path),
    )
    assert code == 1, "a broken run has to report itself"
    run = job.Run.latest(str(tmp_path))
    assert run.counts()["done"] == 0
    assert len([n for n in run.manifest["items"]
                if run.result(n)]) == 2, "it stopped at the threshold"


def test_retry_exhausted_gives_an_outage_victim_another_go(describe, job,
                                                           tmp_path):
    """An entry retired by an outage is not an entry that failed the gate."""
    reviews = tmp_path / "reviews"
    run = job.Run.create(["Project_25mmLightRapidAutocannon"], model="test",
                         style_version="test", prompt_sha="0",
                         parent=str(reviews))
    for _ in range(job.MAX_ATTEMPTS):
        run.record("Project_25mmLightRapidAutocannon", {
            "dataName": "Project_25mmLightRapidAutocannon", "status": "failed",
            "verdict": "error",
            "problems": [{"rule": "X3", "message": "down"}],
            "error": "ModelError: HTTP 504", "raw": "",
        })
    item = run.manifest["items"]["Project_25mmLightRapidAutocannon"]
    assert item["attempts"] == 3
    assert run.pending() == [], "the entry is retired"

    describe.main(["--retry-exhausted", "--dry-run",
                   "--run", str(run.root)], reviews=str(reviews))
    fresh = job.Run.open(str(run.root))
    fresh_item = fresh.manifest["items"]["Project_25mmLightRapidAutocannon"]
    assert fresh_item["attempts"] == 0
    assert fresh.pending() == ["Project_25mmLightRapidAutocannon"]


def test_regrade_accepts_a_failure_the_fixed_gate_passes(describe, job,
                                                         tmp_path):
    """A stale verdict must not cost a re-draft of work that is already right.

    Measured on the hardware batch: `T2` refused 67 drafts for keeping the
    `xN` their shipped name carries, and the fix cleared 163 of the 164
    failures in one go. A resume without this pays the model to rewrite every
    one of them -- and a second draft is not the first, so the batch drifts
    for no reason.
    """
    reviews = tmp_path / "reviews"
    name = "Project_XenologyFieldStation"
    run = job.Run.create([name], model="test", style_version="test",
                         prompt_sha="0", parent=str(reviews))
    run.record(name, {
        "dataName": name, "status": "failed", "verdict": "fail",
        "problems": [{"rule": "T2", "message": "states number(s) absent"}],
        "candidate": {
            "displayName": "Xenology Field Station",
            "summary": "A field station that studies alien biology in safety.",
            "description": None,
        },
        "bundle": {"kind": "project", "prereqs": [], "unlocks": [],
                   "effects": [], "stats": {}},
        "raw": "{}",
    })
    assert run.pending() == [name]

    describe.main(["--regrade", "--dry-run", "--run", str(run.root)],
                  reviews=str(reviews))
    fresh = job.Run.open(str(run.root))
    assert fresh.is_done(name), "today's gate passes it, so the work stands"
    assert fresh.manifest["items"][name]["attempts"] == 1, "nothing was called"
    item = fresh.result(name)
    assert item["regrade"]["cleared"] == ["T2"], "the old verdict is evidence"
    assert item["candidate"]["displayName"] == "Xenology Field Station"


def test_taken_from_stops_a_redraft_reusing_another_run_s_name(describe, job,
                                                               tmp_path):
    """Two runs drafted the same name; only the chain can see the clash.

    Measured at the door: `Project_ResourceFocus` and
    `Project_EconomyInvestmentFocus`
    were drafted in different runs and both came back "Economy Investment
    Focus", which `apply` refuses and no single run can notice.
    """
    reviews = tmp_path / "reviews"
    other = job.Run.create(["Project_XenologyFieldStation"], model="test",
                           style_version="test", prompt_sha="0",
                           parent=str(reviews))
    other.record("Project_XenologyFieldStation", {
        "dataName": "Project_XenologyFieldStation", "status": "done",
        "verdict": "pass",
        "candidate": {"displayName": "Xenology Field Station",
                      "summary": "A station that studies alien biology.",
                      "description": None},
        "bundle": {}, "raw": "{}",
    })
    duplicate = dict(GOOD_ANSWER)
    duplicate["displayName"] = "Xenology Field Station"

    describe.main(
        ["--new", "Project_BiosphereGenesis", "--limit", "1",
         "--taken-from", str(other.root)],
        chat=lambda prompt, **k: json.dumps(duplicate),
        reviews=str(reviews),
    )
    run = job.Run.latest(str(reviews))
    item = run.result("Project_BiosphereGenesis")
    assert item["verdict"] == "fail"
    names = [p["message"] for p in item["problems"] if p["rule"] == "N9"]
    assert names and "Project_XenologyFieldStation" in names[0], (
        item["problems"]
    )


def test_repair_treats_a_chain_taken_name_as_a_rejection(describe, job,
                                                         tmp_path):
    """A repair must see the collisions the live gate already refuses.

    Measured after seeding the chain: four entries whose names another run
    already owned were still reported "1 of 1 rejected", because the selector
    re-graded against shipped text alone while the drafting gate also checked
    the seeded registry (notes row 70).
    """
    reviews = tmp_path / "reviews"
    name = "Project_BiosphereGenesis"
    owner = job.Run.create(["Project_XenologyFieldStation"], model="test",
                           style_version="test", prompt_sha="0",
                           parent=str(reviews))
    owner.record("Project_XenologyFieldStation", {
        "dataName": "Project_XenologyFieldStation", "status": "done",
        "verdict": "pass",
        "candidate": {"displayName": "Xenology Field Station",
                      "summary": "A station that studies alien biology.",
                      "description": None},
        "bundle": {}, "raw": "{}",
    })
    stale = job.Run.create([name], model="test", style_version="test",
                           prompt_sha="0", parent=str(reviews))
    stale.record(name, {
        "dataName": name, "status": "done", "verdict": "pass",
        "candidate": {"displayName": "Xenology Field Station",
                      "summary": "A station that studies alien biology.",
                      "description": None},
        "bundle": {"kind": "project", "prereqs": [], "unlocks": [],
                   "effects": [], "stats": {}},
        "raw": "{}",
    })

    describe.main(
        ["--repair", "--run", str(stale.root), "--limit", "1",
         "--taken-from", str(owner.root)],
        chat=lambda prompt, **k: json.dumps(GOOD_ANSWER),
        reviews=str(reviews),
    )
    repair = job.Run.latest(str(reviews))
    assert repair.root != stale.root, (
        "the collision was not seen as a rejection"
    )
    item = repair.result(name)
    assert item["verdict"] == "pass"
    assert item["candidate"]["displayName"] == "Intermediate Signal Masking"


def test_only_selects_targets_beyond_the_limit_s_alphabetical_cut(
        describe, job, tmp_path):
    """`--only` has to filter before `--limit`, or it silently does nothing.

    Measured: repairing 52 stranded rungs with `--only` reported "nothing
    pending" for most of them, because the limit sliced the alphabetical
    rejected list first and the wanted names fell outside it (notes row 72).
    """
    reviews = tmp_path / "reviews"
    names = ["Project_A_First", "Project_Z_Last"]
    stale = job.Run.create(names, model="test", style_version="test",
                           prompt_sha="0", parent=str(reviews))
    empty = {"kind": "project", "prereqs": [], "unlocks": [],
             "effects": [], "stats": {}}
    for name in names:
        stale.record(name, {
            "dataName": name, "status": "failed", "verdict": "fail",
            "problems": [{"rule": "T2", "message": "stale"}],
            "candidate": {"displayName": "Xenology Field Station",
                          "summary": "A station that studies alien biology.",
                          "description": None},
            "bundle": empty, "raw": "{}",
        })

    describe.main(
        ["--repair", "--run", str(stale.root), "--limit", "1",
         "--only", "Project_Z_Last"],
        chat=lambda prompt, **k: json.dumps(GOOD_ANSWER),
        reviews=str(reviews),
    )
    repair = job.Run.latest(str(reviews))
    assert repair.manifest["items"].keys() == {"Project_Z_Last"}


def test_retired_name_is_refused_anywhere_it_appears():
    """Maelstrom was retired as a content decision, so it is a gate rule.

    18 entries carried it -- as a name, as a quoted marketing nickname and
    inside prose -- and a re-draft that quietly reintroduced it would undo
    the decision without anyone noticing (notes row 73).
    """
    style = _load("style_under_test9", STYLE)
    line = "A turret that fires resonant kinetic slugs at close range."
    for name, text in (
        ("Resonant Maelstrom Turret Mk3", line),
        ("Resonant Array Turret Mk3",
         "A turret that carries the old Maelstrom lineage forward."),
    ):
        problems = style.check(name, None, text, facts="",
                               summary_required=False, shape="line")
        assert "N11" in [p["rule"] for p in problems], (name, problems)
    clean = style.check("Resonant Array Turret Mk3", None, line, facts="",
                        summary_required=False, shape="line")
    assert not [p for p in clean if p["rule"] == "N11"], clean


def test_a_project_may_carry_its_hardware_item_s_name(describe, job, tmp_path):
    """Uniqueness is per kind; a project naming its own gun is the house rule.

    Measured: "Hypervelocity Kinetic Cannon Mk2" was refused as a duplicate
    of the *hardware item of the same name* — the very pairing the base game
    uses in 214 of 246 single-hardware projects (notes row 75).
    """
    reviews = tmp_path / "reviews"
    owner = job.Run.create(["HypervelocityKineticCannon_Maelstrom_Two"],
                           model="test", style_version="test",
                           prompt_sha="0", parent=str(reviews))
    owner.record("HypervelocityKineticCannon_Maelstrom_Two", {
        "dataName": "HypervelocityKineticCannon_Maelstrom_Two",
        "status": "done", "verdict": "pass",
        "candidate": {"displayName": "Hypervelocity Kinetic Cannon Mk2",
                      "summary": None,
                      "description": "A kinetic cannon for close action."},
        "bundle": {"kind": "hardware", "prereqs": [], "unlocks": [],
                   "effects": [], "stats": {}},
        "raw": "{}",
    })
    answer = dict(GOOD_ANSWER)
    answer["displayName"] = "Hypervelocity Kinetic Cannon Mk2"
    describe.main(
        ["--new", "Project_HypervelocityKineticCannon_Mk2",
         "--limit", "1", "--taken-from", str(owner.root)],
        chat=lambda prompt, **k: json.dumps(answer),
        reviews=str(reviews),
    )
    run = job.Run.latest(str(reviews))
    item = run.result("Project_HypervelocityKineticCannon_Mk2")
    clashes = [p for p in item["problems"] if p["rule"] == "N9"]
    assert not clashes, clashes


def _tiny_template(fields):
    """A template file pretty-printed like the real ones."""
    lines = ["[", "  {"]
    for index, (key, value) in enumerate(fields):
        comma = "," if index + 1 < len(fields) else ""
        lines.append('    "%s": "%s"%s' % (key, value, comma))
    return lines + ["  }", "]"]


def test_json_edits_keep_the_file_parseable(apply_module):
    """A comma after the last property made 30 templates unloadable.

    The first real apply wrote every field with a trailing comma, so an
    entry's final property ended `...,` before `}` and the game could not read
    the file. Nothing checked the output (notes row 76).
    """
    module = apply_module
    base = _tiny_template([("dataName", "X"), ("friendlyName", "Old")])
    span = module.json_blocks(base)["X"]

    out, action = module.set_json_field(
        list(base), span, "friendlyName", "New"
    )
    assert action == "replaced"
    assert json.loads(chr(10).join(out))[0]["friendlyName"] == "New"

    added, action = module.set_json_field(
        list(base), span, "description", "One line."
    )
    assert action == "added"
    parsed = json.loads(chr(10).join(added))[0]
    assert parsed["description"] == "One line."
    assert list(parsed) == ["dataName", "description", "friendlyName"]

    removed, action = module.set_json_field(
        list(base), span, "friendlyName", None
    )
    assert action == "removed"
    assert json.loads(chr(10).join(removed)) == [{"dataName": "X"}]

    middle = _tiny_template(
        [("dataName", "X"), ("friendlyName", "Old"), ("cost", "5")]
    )
    span = module.json_blocks(middle)["X"]
    kept, _ = module.set_json_field(list(middle), span, "friendlyName", None)
    assert json.loads(chr(10).join(kept))[0]["cost"] == "5"


def _two_entry_template(first_fields, second_fields):
    """Two blocks, pretty-printed like the real ones."""
    lines = ["["]
    for position, fields in enumerate((first_fields, second_fields)):
        lines.append("  {")
        for index, (key, value) in enumerate(fields):
            comma = "," if index + 1 < len(fields) else ""
            lines.append('    "%s": "%s"%s' % (key, value, comma))
        lines.append("  }" + ("," if position == 0 else ""))
    return lines + ["]"]


def test_a_block_starts_at_its_brace_not_its_dataname(apply_module):
    """A `friendlyName` above `dataName` belongs to that entry, not the
    one above.

    Some real blocks open with `friendlyName`, so a span that began at the
    `dataName` line did not contain the entry's own name: `apply` wrote each
    draft one entry up, and 213 shipped entries carried their neighbour's name
    (notes row 86). The span has to open at the brace.
    """
    module = apply_module
    lines = _two_entry_template(
        [("friendlyName", "First"), ("dataName", "A")],
        [("friendlyName", "Second"), ("dataName", "B")],
    )
    blocks = module.json_blocks(lines)
    assert lines[blocks["A"][0]].strip() == "{"
    assert blocks["A"][1] == blocks["B"][0]

    out, action = module.set_json_field(
        list(lines), blocks["A"], "friendlyName", "Renamed"
    )
    assert action == "replaced"
    parsed = json.loads(chr(10).join(out))
    assert [entry["friendlyName"] for entry in parsed] == ["Renamed", "Second"]

    described, action = module.set_json_field(
        list(lines), blocks["B"], "description", "Second prose."
    )
    assert action == "added"
    parsed = json.loads(chr(10).join(described))
    assert parsed[1]["description"] == "Second prose."
    assert "description" not in parsed[0]
    assert list(parsed[1]) == ["friendlyName", "dataName", "description"]


def test_gate_refuses_a_name_that_is_the_bonus_it_grants(context):
    """A name says what the thing is; `N12` refuses its own effect label.

    Five projects shipped named after the effect underneath them ("Ship Laser
    Damage"), which is how a laser project came to be *called* magnetic damage
    in v2.44.0: a name taken from an effect follows the effect when the effect
    moves. The measure is the entry's own `affects`, and the comparison undoes
    the shorthand effect contexts use (`ShipMagDamage` -> "ship mag damage").
    """
    bundle = context.bundle("Project_CelestialForge")
    prose = {
        "summary": "A forge that focuses laser light to one cutting edge.",
        "description": None,
    }
    shipped = context.grade(
        "Project_CelestialForge", bundle,
        {"displayName": "Ship Laser Damage", **prose},
    )
    assert "N12" in [p["rule"] for p in shipped], shipped
    assert "not the bonus" in next(
        p["message"] for p in shipped if p["rule"] == "N12"
    )

    renamed = context.grade(
        "Project_CelestialForge", bundle,
        {"displayName": "Celestial Forge", **prose},
    )
    assert "N12" not in [p["rule"] for p in renamed], renamed

    # Shorthand is undone on both sides, or "Shipboard" vs "Ship Mag" misses.
    magnetic = context.bundle("Project_AdvancedMagneticArmament")
    assert context.effect_label_clash(
        "Shipboard Magnetic Damage", magnetic["affects"]
    )
    # A name may describe an outcome; it may not be the bonus's own label.
    assert context.effect_label_clash(
        "Asteroid Yield", context.bundle("Project_AsteroidYield")["affects"]
    ) is None


def test_no_shipped_name_is_the_label_of_its_own_effect(context):
    """`N12` is satisfied by the data, and stays that way.

    Seven names were their own effect's label ("Ship Laser Damage"); they were
    re-drafted in v2.55.0. The check walks every mod entry rather than a
    fixture, because the rule depends on each entry's own effects.
    """
    offenders = []
    for name in context.mod_names():
        shown = context.in_game_name(name)
        if not shown:
            continue
        clash = context.effect_label_clash(
            shown, context.bundle(name).get("affects")
        )
        if clash:
            offenders.append((name, shown, clash))
    assert not offenders, (
        f"{len(offenders)} name(s) are the label of an effect they grant: "
        f"{offenders[:5]}"
    )


def test_rename_run_is_created_from_the_filtered_list(describe, job,
                                                      tmp_path):
    """`--only` must shape the manifest, not just the queue.

    A run is a record of work: if `--only` only filtered the queue, the
    manifest would keep every candidate and `--status` would report entries as
    `pending` that can never be processed. That happened in v2.55.0, where a
    ten-name rename run processed seven and left three pending forever
    (notes row 95, backlog #40).
    """
    context = describe.bundle_module.Context()
    candidates = describe.rename_candidates(context)
    assert len(candidates) >= 2, "needs two shipped names breaking a rule"
    wanted = sorted(candidates)[0]

    code = describe.main(
        ["--rename", "--only", wanted, "--limit", "5"],
        chat=lambda prompt, **k: json.dumps(GOOD_ANSWER),
        reviews=str(tmp_path),
    )
    assert code == 0
    run = job.Run.latest(str(tmp_path))
    assert list(run.manifest["items"]) == [wanted]
