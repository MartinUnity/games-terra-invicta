# LongWar (Terra Invicta mod) — agent rules

LongWar is a content-expansion mod for Terra Invicta: ~1,100 new research
projects, new weapons/drives/power plants/armor/hulls, and a reworked
mining economy. The source of truth is the JSON in `Mods/` plus its
companion `.en` localization in `Mods/Localization/en/`. Python in
`scripts/` builds, validates and balances that data; the savegame
pipeline lives in `scripts/data/` for playtesting analysis.

This file holds only rules that are true in EVERY session. Everything
else lives in the docs index at the bottom — read those on demand.

## Golden Rules (invariants — each exists because of a real bug)

1. **A prereq resolves against the four-part namespace, never against
   projects alone.** Project `prereqs` may name a mod project, a mod
   tech gate (`Mods/TITechTemplate.json`), a base-game project, or a
   base-game tech. Checking only `Mods/TIProjectTemplate.json` reports
   bogus dangling refs — it claimed 225 broken prereqs where the true
   answer is 0 (notes rows 2-3). Always widen the namespace before
   "fixing" data.

2. **The game shows `displayName`, never `friendlyName`.** A project's
   in-game name comes from `TIProjectTemplate.displayName.<dataName>`; the
   `friendlyName` field in the JSON is not displayed. Since v2.60.0 the
   `dataName` is *derived from* the display name, and since v2.62.0 the
   derivation is frozen: **a `dataName` never changes again**, because a
   changed or missing `dataName` is the one thing that breaks a save (notes row
   101). New entries must still derive theirs — `tiv rename-datanames` re-plans
   to zero moves while every name still matches its own derivation, so a move
   means one of two things: someone added an entry by hand (fix the name), or a
   display name was renamed after the freeze (leave it — the two now differ, by
   design). A display-name change is save-safe and always allowed. Use `tiv find <pattern>` — it searches all
   three names — before telling anyone a project "does not exist".

3. **`{N}` localization specifiers appear in effect descriptions and
   nowhere else.** They were found only in
   `Mods/Localization/en/TIEffectTemplate.en` (73×`{3}`, 28×`{8}`,
   8×`{18}`, 14×`{0}`); the other 15 `.en` files contain zero (notes
   row 4). Multiplicative effects (`value: 1.12`) need `{8}`, not
   `{3}`, or the game renders `112%` (notes row 5). `{18}` is the
   inverse form `(1/value − 1) × 100`, verified in game against two
   effects (0.85 → `18%`, 0.77 → `30%`; notes row 39) — the vanilla
   `// 18:` comment says "value as percentage increase" and is wrong.
   Do not add placeholders to project/weapon/drive summary text.

4. **`Mods/` is the only writable mod location.** `Game-ModsDir` and
   `Game-ModsDir-Localization` are symlinks into the game's
   `StreamingAssets` — the installation, read-only from our side.
   `sync_mods.sh` then pushes `Mods/` into the live
   `Mods/Enabled/LongWar` with `rsync -a --delete`. A write to a
   symlinked path edits the game install instead of the repo, and a
   sync with a wrong source deletes the player's installed mod.

## Build / test / tools

| Command | What it does / when to run it |
|---|---|
| `./scripts/tiv.py` | **the entry point** — lists every tool, grouped by whether it writes |
| `./scripts/tiv.py validate` | read-only validator over all mod JSON + localization |
| `./scripts/tiv.py test` | test harness; run after ANY change to `Mods/` or `scripts/` |
| `tools/lint.sh` | flake8 with a ratchet — the violation count may fall, never rise |
| `tools/lint.sh --strict` | fail on any violation in `tests/` (new code stays clean) |
| `tools/lint.sh --report` | worst-offending files; changes nothing |
| `./scripts/tiv.py sync` | preview the push of `Mods/` into the game (dry-run by default) |
| `./scripts/tiv.py sync --apply` | push `Mods/` to the game's enabled-mod dir |
| `tools/check_structure.sh` | version/tag/changelog lockstep gate |

Python lives in `.venv/` (`./.venv/bin/python`). Dev deps:
`pip install -r requirements-dev.txt`. Lint config is `.flake8`; pytest
config is `pyproject.toml`.

**Adding a tool means adding a `tiv` command.** A script with no entry
in `scripts/tiv.py` is invisible, and one that points at a moved file
fails the harness (`test_tiv_dispatches_only_to_files_that_exist`).
The command table is the inventory; keep it honest.

Lint debt is a **ratchet**: 1298 pre-existing violations are recorded in
`tools/lint_baseline.txt` and new code must not add to that number. Fix
some, run `tools/lint.sh --update`, lock in the gain. Style: 4 spaces,
79 columns, `black .` and `isort .` before committing, snake_case
functions, PascalCase classes, UPPERCASE constants.

## Environment (the sandbox, and what it cannot do)

Agents run inside a **bubblewrap sandbox** as the repo owner: the repo is
writable and `~/.config/gh` plus `~/.git-credentials` are readable, but
**there is no ssh-agent and there are no ssh keys**. This bites every
git remote operation, so it is a rule rather than a footnote (notes row 36):

- **Use the HTTPS remote.** `origin` must be
  `https://github.com/<owner>/<repo>.git`. SSH fails with
  `Permission denied (publickey)` because `~/.ssh` holds only
  `known_hosts`; this machine's `ssh` also refuses to start at all
  (`Bad owner or permissions on
  /etc/ssh/ssh_config.d/20-systemd-ssh-proxy.conf`, a symlink owned by
  `nobody:nogroup`). Neither is a repository problem — HTTPS sidesteps
  both, so check `git remote -v` before blaming auth and fix it with
  `git remote set-url origin https://github.com/<owner>/<repo>.git`.
- **Credentials come from `gh`.** `git config --global` sets
  `credential.helper=store` and
  `credential.https://github.com.helper=!/usr/bin/gh auth git-credential`;
  `gh auth status` reports the logged-in account (protocol `https`), so
  `git fetch`/`push` work unauthenticated-by-design with no prompt. Verify
  with `gh auth status`; never print a token.
- **Remote-side actions are still shared-system actions.** The sandbox can
  now push, delete remote branches and open PRs — which is exactly why
  they stay behind explicit user approval, one target at a time.
- **Anything uncommittable still needs a home.** Recovery bundles and data
  snapshots go in `backup/` (gitignored, audited by `tiv backup`), never
  next to the repo where nobody finds them.

## The knowledge model

- `Mods/*.json` is authored data and the source of truth.
  `docs/Projects_Outline.md` and `campaign_history.csv` /
  `space_infrastructure.csv` are **generated** — never hand-edit, rerun
  the generator instead.
- `Mods/Localization/en/*.en` is flat `key=value` text, keys of the form
  `<Template>.<field>.<dataName>`. `sync_mods.sh` excludes `*.bak*`, so a
  stray backup cannot ship; the three that had accumulated were deleted in
  v2.61.0.
- Base-game definitions for cross-checks live behind the
  `Game-ModsDir` / `Game-ModsDir-Localization` symlinks. They require
  the game to be installed; tests must skip cleanly when they are
  absent.
- `Mods/ModInfo.json` `Version` is what players see in the mod manager
  and must equal the `VERSION` file and the changelog head.
- Nothing is a fact about the game engine until one of our own probes
  answered on it; cite a `docs/notes.md` row.

## Versioning & commits

- Every logical commit is a **version**: message starts `vX.Y.Z: ` and
  gets an annotated tag of the same name. The `VERSION` file,
  `Mods/ModInfo.json`, the newest tag and the changelog head must all
  agree — `tools/check_structure.sh` enforces this and the pre-commit
  hook runs it.
- Patch `x.Y.Z` = fixes/tweaks/docs; minor `X.y.0` = new features.
- Each version appends an entry to `docs/history/CHANGELOG.md`, newest
  first: why the change exists, what was actually asked for, what was
  rejected and why — not a diff summary.
- **Before a destructive change** to `Mods/` (bulk regeneration, a
  rebalancing pass that rewrites costs, anything a script `--apply`s
  over many entries), take an archive copy via
  `tools/backup_data.sh --archive <label>` and dry-run the script
  first.
- Never revert a change you did not make. New work goes on a task
  branch; `main` is for merged, verified work.

## Git workflow (from v2.0.0 onward)

`main` is release-only. Every change surfaces through a pull request, even a
one-line one, so the history answers "why" without archaeology.

- **Branch per task**, named `<type>-<topic>`: `refactor-repo-surface`,
  `fix-techs-01`, `feat-missiles`. Cut it from an up-to-date `main`; never
  commit to `main` directly.
- **One PR, one purpose.** The body names the backlog item, says what was
  verified and how, and lists anything deliberately left out. If the PR is
  not self-contained, it is two PRs.
- **Merge with a merge commit, never squash.** Annotated release tags point at
  commits inside the branch; squashing orphans every one of them. The repo's
  history is already merge commits, and `git log --first-parent main` is then
  the release list.
- **Tags are cut at release time and pushed with the merge**, annotated, via
  `git tag -a vX.Y.Z -m "..."`. `tools/check_structure.sh --tag` must be green
  before the push.
- **The agent asks before anything leaves the machine**: pushes, merges, tag
  pushes, PR creation and branch deletion are each authorized per target, not
  once for the session. Read-only remote commands (`git ls-remote`,
  `gh pr view`) need no approval.
- **After a merge**: commit nothing else to the branch, delete it locally once
  the PR is closed (the refs are already in `backup/`), and start the next task
  from a fresh `git pull` on `main`.

## Testing

- `python3 -m pytest`. Run after **any** change; extend the harness with
  a new check whenever a bug is fixed.
- **Mutation rule:** every bug fix ships assertions that FAIL against the
  pre-fix code (verify by reverting the fix locally). A fix whose tests
  pass before and after protects nothing.
- The harness mirrors the real data, never a friendlier version of it:
  load the actual `Mods/*.json`, assert against real counts and real
  key names. A hand-built fixture that "looks like" the mod is the bug
  class that only ships broken.
- Execution evidence or it did not happen: "verified", "tested" and
  "works" may only be claimed with the corresponding run in the
  transcript and its output read.

## Where things live (read on demand)

| Doc | Read it when... |
|---|---|
| `BACKLOG.md` | before starting a task — numbered items + handovers |
| `docs/notes.md` | before trusting recall about game-engine behavior or data shapes |
| `docs/MODULES.md` | before touching a script — what it owns, what it may write |
| `docs/SCRIPTS.md` | choosing which script to run for a job |
| `docs/CONTENT_PLAN.md` | before any content work — the v2.x programme and its decisions |
| `docs/history/CHANGELOG.md` | when asking "why does this rule exist" |

## Session protocol

- **Before starting:** read the `BACKLOG.md` row; before trusting a
  recalled fact about the game, check `docs/notes.md`.
- **Ending a session:** append a handover to `BACKLOG.md`; new
  game-engine findings go to `docs/notes.md` (dated, evidence cited); a
  new version gets its CHANGELOG entry + commit + tag.
- **Discipline:** never grow THIS file with state, findings or history —
  put them in the doc they belong to.
