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
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MODS = REPO / "Mods"
TIV = REPO / "scripts" / "tiv.py"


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
