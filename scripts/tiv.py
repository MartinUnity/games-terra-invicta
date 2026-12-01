#!/usr/bin/env python3
"""tiv -- the single entry point for this repository's tooling.

Every script in `scripts/` is still runnable on its own; this just gives
one documented front door, one naming convention, and one place that
knows which commands WRITE (to Mods/, to the save directory, or to the
game install) and which only read.

    ./scripts/tiv.py                  list commands
    ./scripts/tiv.py help             same, with descriptions
    ./scripts/tiv.py validate         run a command
    ./scripts/tiv.py generate --help  pass flags through to the script

Two deliberate safety behaviours, because they are the two commands that
can surprise you:

  * `tiv sync` runs `sync_mods.sh --dry-run` unless you pass `--apply`.
    It is the only command that writes into the game installation.
  * every command marked WRITES prints what it will touch, and refuses to
    run unless the script's own `--dry-run`/`--apply` flag is present.
    That guard covers every write target, not just `Mods/`: a bare
    `tiv cleanup-saves` used to start the save archiver's infinite
    every-5-minutes loop and move real savegames (v1.4.0).

Exit codes are the underlying script's. Nothing here reimplements a
check: it only dispatches, so each script stays the single source of
truth for its own rules.
"""

from __future__ import annotations

import difflib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Sentinel for "this command modifies authored data or the game install".
READS, WRITES_MODS, WRITES_SAVES, WRITES_GAME = (
    "reads",
    "Mods/",
    "save directory",
    "game install",
)


def _py(*paths: str) -> list[str]:
    return [sys.executable, *paths]


class Command:
    def __init__(
        self,
        target: list[str],
        desc: str,
        writes: str = READS,
        syspath: str | None = None,
        requires_flag: str | None = None,
    ) -> None:
        self.target = target
        self.desc = desc
        self.writes = writes
        # Extra directory on PYTHONPATH, for scripts that import a
        # sibling package by bare name (balance_checker).
        self.syspath = syspath
        self.requires_flag = requires_flag


MODS = "scripts/mods"
ANALYSIS = "scripts/analysis"
CONTENT = "scripts/content"

COMMANDS: dict[str, Command] = {
    # --- validation and reporting (read-only) -------------------------
    "validate": Command(
        _py(f"{MODS}/validate.py"),
        "validate all mod JSON: duplicates, prereqs, effects, loc, "
        "cross-checks against the base game",
    ),
    "loc": Command(
        _py(f"{MODS}/loc_audit.py"),
        "audit localization: orphans, missing, partial, bad placeholders",
    ),
    "cost": Command(
        _py(f"{MODS}/prereq_cost.py"),
        "total prereq cost per project; suggests chains",
    ),
    "effects": Command(
        _py(f"{MODS}/scan_effects.py"),
        "count effect occurrences across projects",
    ),
    "exotic": Command(
        _py(f"{ANALYSIS}/validate_exotic_prereqs.py"),
        "check exotic-material items have Exotics in their prereq chain",
    ),
    "outline": Command(
        _py("scripts/tools/generate_outline.py"),
        "regenerate docs/Projects_Outline.md (generated, gitignored)",
    ),
    "weapons": Command(
        _py("-m", "balance_checker.weapons"),
        "score weapons by capability; flag prereq-cost outliers",
        syspath=MODS,
    ),
    "armor": Command(
        _py("-m", "balance_checker.armor"),
        "score armour by capability; flag prereq-cost outliers",
        syspath=MODS,
    ),
    "drives": Command(
        _py("-m", "balance_checker.drives"),
        "score drives by capability; flag prereq-cost outliers",
        syspath=MODS,
    ),
    "analyze-effects": Command(
        _py(f"{ANALYSIS}/analyze_all_effects.py"),
        "all effects across every project, with value conversion",
    ),
    "backup": Command(
        _py("scripts/tools/backup_audit.py"),
        "audit backup/ against its approved snapshot names (--strict)",
    ),
    "find": Command(
        _py(f"{ANALYSIS}/find_project.py"),
        "find a project by dataName, friendlyName or in-game display name",
    ),
    "bundle": Command(
        _py(f"{ANALYSIS}/bundle.py"),
        "context package for one entry: facts, effects, family, current text",
    ),
    "compare": Command(
        _py(f"{ANALYSIS}/compare.py"),
        "compare two describe runs: names, lengths, openings, latency",
    ),
    "review": Command(
        _py(f"{ANALYSIS}/review.py"),
        "render a describe batch for review (drift stats, flags, --md)",
    ),
    "reference": Command(
        _py(f"{ANALYSIS}/reference.py"),
        "every name and description in one table (--out/--grep), or where a "
        "string still lives (--where)",
    ),
    "style": Command(
        _py(f"{ANALYSIS}/style.py"),
        "house-style rules and the measurements they come from (--measure)",
    ),
    "describe": Command(
        _py("scripts/ai/describe.py"),
        "draft names/summaries/descriptions into reviews/ (resumable)",
    ),
    "graph": Command(
        _py(f"{ANALYSIS}/graph.py"),
        "merged tech/project graph: depth, unlocks, cost-to-reach, peers",
    ),
    "game-log": Command(
        _py(f"{ANALYSIS}/game_log.py"),
        "read the game's live Player.log: mod load, merged templates, "
        "errors, verdict",
    ),
    "analyze-priority": Command(
        _py(f"{ANALYSIS}/analyze_effects.py"),
        "priority-effect distribution from data/project_effects.txt",
    ),
    "analyze-weapons": Command(
        _py(f"{ANALYSIS}/analyze_weapon_balance.py"),
        "weapon DPS vs research cost, mounts, PD vulnerability",
    ),
    "analyze-powerplants": Command(
        _py(f"{ANALYSIS}/analyze_powerplant_balance.py"),
        "power plant output, efficiency, density vs base game",
    ),
    "analyze-radiators": Command(
        _py(f"{ANALYSIS}/analyze_radiator_balance.py"),
        "radiator power/temp/vulnerability vs base game",
    ),
    "analyze-heatsinks": Command(
        _py(f"{ANALYSIS}/analyze_heatsink_balance.py"),
        "heatsink capacity/mass ratio vs base game",
    ),
    # Reads by default and warns `dry run: nothing written`; the only write
    # is behind its own --write, which the test suite proves a bare run
    # cannot take (tests/test_weapon_depth.py).
    "analyze-weapon-depth": Command(
        _py(f"{ANALYSIS}/weapon_depth.py"),
        "weapon-damage rungs by cost-to-reach: is depth paying more? "
        "(--write reassigns)",
    ),
    "audit": Command(
        _py(f"{ANALYSIS}/audit.py"),
        "peer-level balance: is a grant worth what its neighbours cost?",
    ),
    "rungs": Command(
        _py(f"{ANALYSIS}/ladder_gaps.py"),
        "numbered families that start above Mk1, skip a rung, or double one",
    ),
    "prereq-fit": Command(
        _py(f"{ANALYSIS}/prereq_fit.py"),
        "programmes gated by a part instead of by a programme "
        "(--deep: only gates dearer than what they gate; --candidates: "
        "what each open row could hang off instead)",
    ),
    # The preview is the point: it prints every proposed gate and every row
    # it will not touch, and a bare run only reads. The one write is behind
    # its own --write, which the test suite proves a bare run cannot take
    # (tests/test_retarget_prereqs.py).
    "retarget-prereqs": Command(
        _py(f"{MODS}/retarget_prereqs.py"),
        "re-point part-gated programmes at a same-subject programme "
        "(--write applies, --all includes shallow gates, --map FILE takes "
        "parents a person chose)",
    ),
    "rename-datanames": Command(
        _py(f"{MODS}/migrate_datanames.py"),
        "the dataName migration (one-shot, v2.60.0): map and collisions; "
        "--write re-derives new entries",
    ),
    # --- writes Mods/ -------------------------------------------------
    "apply": Command(
        _py(f"{MODS}/apply_drafts.py"),
        "write accepted describe drafts into Mods/ localization "
        "(dry run; --write)",
        writes=WRITES_MODS,
        requires_flag="--write",
    ),
    "descriptions": Command(
        _py(f"{MODS}/update_descriptions.py"),
        "rewrite project summaries with the LLM (ARCHIVE FIRST)",
        writes=WRITES_MODS,
    ),
    "fix-unlocks": Command(
        _py(f"{MODS}/fix_unlock_chance.py"),
        "clamp maxUnlockChance values",
        writes=WRITES_MODS,
    ),
    "loc-prune": Command(
        _py(f"{MODS}/loc_audit.py"),
        "delete orphan localization entries (pass --delete)",
        writes=WRITES_MODS,
        requires_flag="--delete",
    ),
    "balance-effects": Command(
        _py(f"{CONTENT}/balance_effects.py"),
        "lift effect tiers below 400% into range and adjust cost",
        writes=WRITES_MODS,
    ),
    "balance-prereqs": Command(
        _py(f"{CONTENT}/balance_prereqs.py"),
        "redistribute prerequisites for progression spread (hours)",
        writes=WRITES_MODS,
    ),
    "generate": Command(
        _py(f"{CONTENT}/generate_content.py"),
        "generate new content (easy/middle/full tiers)",
        writes=WRITES_MODS,
    ),
    "ai": Command(
        _py("scripts/ai/worker.py"),
        "generate staged project candidates with the local model "
        "(needs --dry-run/--apply)",
        writes=WRITES_MODS,
    ),
    # --- writes the save directory ------------------------------------
    "cleanup-saves": Command(
        _py("scripts/data/cleanup_saves.py"),
        "archive/tidy savegames, keeping the newest N per type",
        writes=WRITES_SAVES,
    ),
    # --- writes the game install --------------------------------------
    "sync": Command(
        ["./sync_mods.sh"],
        "push Mods/ into the game's enabled-mod dir (dry-run by "
        "default; pass --apply)",
        writes=WRITES_GAME,
    ),
    # --- repo hygiene -------------------------------------------------
    "test": Command(
        _py("-m", "pytest"),
        "run the harness (all checks over the real mod data)",
    ),
    "lint": Command(
        ["./tools/lint.sh"],
        "flake8 ratchet (--strict tests/ | --update | --report)",
    ),
    "release": Command(
        ["./tools/check_structure.sh"],
        "version/tag/changelog lockstep gate (--tag for release mode)",
    ),
    # --- long-running processes (supervised by runme.sh) --------------
    "start": Command(["./runme.sh", "start"], "start a process (or all)"),
    "stop": Command(["./runme.sh", "stop"], "stop a process (or all)"),
    "restart": Command(["./runme.sh", "restart"], "restart a process"),
    "status": Command(["./runme.sh", "status"], "process status"),
    "logs": Command(["./runme.sh", "logs"], "tail a process log"),
}

GROUPS = [
    ("Validation and reporting (read-only)", [
        "validate", "loc", "cost", "effects", "exotic", "outline",
        "find", "graph", "bundle", "style", "review", "compare", "reference",
        "game-log",
        "backup",
        "weapons", "armor",
        "drives",
        "analyze-effects", "analyze-priority", "analyze-weapons",
        "analyze-powerplants", "analyze-radiators", "analyze-heatsinks",
        "analyze-weapon-depth", "audit", "rungs", "prereq-fit",
        "retarget-prereqs", "rename-datanames",
    ]),
    ("Writes Mods/ -- archive first, dry-run first", [
        "apply", "descriptions", "fix-unlocks", "loc-prune",
        "balance-effects",
        "balance-prereqs", "generate", "ai",
    ]),
    ("Writes reviews/ only -- drafts, never Mods/", ["describe"]),
    ("Writes the save directory", ["cleanup-saves"]),
    ("Writes the game install", ["sync"]),
    ("Repo hygiene", ["test", "lint", "release"]),
    ("Long-running processes (via runme.sh)", [
        "start", "stop", "restart", "status", "logs",
    ]),
]


def _usage() -> int:
    print("tiv -- single entry point for this repository's tooling\n")
    print("usage: ./scripts/tiv.py <command> [flags...]\n")
    for title, names in GROUPS:
        print(f"{title}:")
        width = max(len(n) for n in names)
        for name in names:
            cmd = COMMANDS[name]
            print(f"  {name:<{width}}  {cmd.desc}")
        print()
    print("Run `./scripts/tiv.py <command> --help` for a command's own "
          "flags.")
    print("Two paths resolve from the repo root regardless of your CWD.")
    return 0


def _unknown(name: str) -> int:
    print(f"tiv: unknown command {name!r}\n", file=sys.stderr)
    close = difflib.get_close_matches(name, COMMANDS, n=3, cutoff=0.5)
    if close:
        print(f"did you mean: {', '.join(close)}?", file=sys.stderr)
    print("Run `./scripts/tiv.py` to list commands.", file=sys.stderr)
    return 2


def _run(name: str, cmd: Command, rest: list[str]) -> int:
    if cmd.writes != READS:
        print(f"tiv: {name} WRITES to {cmd.writes}", file=sys.stderr)

    if name == "sync":
        # The only command that touches the game install: preview unless
        # the caller explicitly asks to apply.
        if rest == ["--apply"] or "--apply" in rest:
            rest = [a for a in rest if a != "--apply"]
        else:
            print("tiv: dry run; pass --apply to actually sync\n",
                  file=sys.stderr)
            rest = ["--dry-run", *rest]

    if cmd.requires_flag and cmd.requires_flag not in rest:
        print(
            f"tiv: {name} refuses to run without {cmd.requires_flag}\n"
            f"     it changes files; preview first with "
            f"`tiv {name}` --help",
            file=sys.stderr,
        )
        return 2

    # `sync` is excluded: it is guarded above by defaulting to --dry-run.
    if cmd.requires_flag is None and cmd.writes not in (READS, WRITES_GAME):
        has_switch = any(
            a in ("--dry-run", "--apply", "--auto-apply") for a in rest
        )
        if not has_switch and "--help" not in rest and "-h" not in rest:
            # Every write target needs the guard, not just Mods/: a bare
            # `tiv cleanup-saves` started the save archiver's endless
            # 5-minute loop and would have moved real savegames.
            backup = (
                "     and take `tools/backup_data.sh --archive <label>` "
                "before --apply.\n"
                if cmd.writes == WRITES_MODS
                else ""
            )
            print(
                f"tiv: this command can write {cmd.writes}. Run it with "
                "--dry-run first,\n"
                f"{backup}"
                "     (add --dry-run/--apply to proceed)",
                file=sys.stderr,
            )
            return 2

    env = None
    if cmd.syspath:
        import os

        env = os.environ.copy()
        extra = str(REPO / cmd.syspath)
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = (
            f"{extra}{os.pathsep}{existing}" if existing else extra
        )
    try:
        proc = subprocess.run([*cmd.target, *rest], cwd=REPO, env=env)
    except FileNotFoundError as exc:
        print(f"tiv: cannot run {cmd.target[0]}: {exc}", file=sys.stderr)
        return 127
    return proc.returncode


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("help", "-h", "--help", "list"):
        return _usage()

    name, rest = argv[0], argv[1:]
    cmd = COMMANDS.get(name)
    if cmd is None:
        return _unknown(name)
    return _run(name, cmd, rest)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
