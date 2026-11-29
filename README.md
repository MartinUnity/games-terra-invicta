# LongWar — Terra Invicta mod

A content-expansion mod for [Terra Invicta](https://www.terrainvicta.com/):
~1,100 new research projects, new weapons, drives, power plants, armour,
hulls and hab modules, plus a reworked mining economy. For what the mod
*does*, read **[MOD_SUMMARY.md](MOD_SUMMARY.md)** (the player-facing
description). This file is the developer front door.

> **Working in this repo?** Read [AGENTS.md](AGENTS.md) first — it holds the
> rules that are true in every session, and the three Golden Rules each
> exist because of a specific bug. Then read the current task in
> [BACKLOG.md](BACKLOG.md).

## Layout

```
Mods/                     the mod itself: template JSON + Localization/en
scripts/
  data/                   savegame pipeline (extraction, dashboard, cleanup)
  ai/                     LLM content generation: code + config together
  mods/                   validation, reporting, fixers
  analysis/               read-only balance reports (tiv analyze-*)
  content/                bulk content generation and balancing (writes Mods/)
  deprecated/             finished scripts, kept for reference only
  tools/                  small helpers (outline generator, backup audit)
data/                     generated CSVs and effect-tracking input lists
assets/                   images
docs/                     evidence log, module contracts, script index, history
tools/                    version gate, lint ratchet, backup, git hooks
tests/                    the harness
backup/                   local snapshots + git bundles (gitignored, see its README)
```

Two symlinks point into the game install and are read-only from our side:
`Game-ModsDir` (base-game templates, needed for cross-checks) and
`Game-ModsDir-Localization`. `GameLog.log` points at the game's
`Player.log`. `sync_mods.sh` is the only thing that writes to the game.

## Quick start

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt -r requirements-dev.txt

./scripts/tiv.py                 # list every tool, grouped by risk
./scripts/tiv.py test            # the harness over the real mod data
./scripts/tiv.py lint            # flake8 with a ratchet
./scripts/tiv.py release         # version == ModInfo == changelog
```

No tests or packaging beyond that — there is no `pip install -e .`, and
nothing here is published as a library.

## Everyday commands

| I want to... | Run |
|---|---|
| See every available tool | `./scripts/tiv.py` |
| Validate all mod JSON | `./scripts/tiv.py validate` |
| Audit localization | `./scripts/tiv.py loc` |
| See which script does what | [docs/SCRIPTS.md](docs/SCRIPTS.md) |
| Push the mod into the game | `./scripts/tiv.py sync` (dry-run) then `--apply` |
| Back up the mod before a bulk edit | `tools/backup_data.sh --archive <label>` |
| Run the savegame dashboard | `./scripts/tiv.py start streamlit` |
| Extract savegame data | `./scripts/tiv.py start extraction` |
| Stop everything | `./scripts/tiv.py stop` |

`tiv` refuses to run a `Mods/`-writing command unless you pass its
`--dry-run` or `--apply` flag, and never pushes to the game install
without `--apply`.

`runme.sh` still supervises exactly three long-running processes:
`extraction`, `cleanup`, `streamlit`. `tiv` delegates to it — one-shot
commands go through `tiv`, daemons through `runme.sh`.

## Where things are written down

| Doc | Read it when |
|---|---|
| [AGENTS.md](AGENTS.md) | before doing anything — rules, commands, conventions |
| [BACKLOG.md](BACKLOG.md) | before starting work — numbered items + session handovers |
| [docs/notes.md](docs/notes.md) | before trusting recall about the game or the data |
| [docs/MODULES.md](docs/MODULES.md) | before touching data shapes or a script's contract |
| [docs/SCRIPTS.md](docs/SCRIPTS.md) | choosing which script to run (and whether it writes) |
| [docs/CONTENT_PLAN.md](docs/CONTENT_PLAN.md) | before content work — phases, decisions, how it is verified |
| [docs/PLAYTEST.md](docs/PLAYTEST.md) | before launching the game — what to look for, in the order the game shows it |
| [docs/history/CHANGELOG.md](docs/history/CHANGELOG.md) | when asking "why is this rule here" |

Nothing is a fact about the game until one of our own probes confirmed it;
the evidence log is where those live, with the command output that proved
them.

## Adding a project

See the recipe at the end of [docs/MODULES.md](docs/MODULES.md) — it lists
the fields, the required localization keys, and the check to run. In short:
edit `Mods/TIProjectTemplate.json`, add the matching `.en` keys, run
`pytest`, then `./sync_mods.sh --dry-run`.

`{N}` placeholders (`{3}`, `{8}`, `{18}`…) belong to **effect
descriptions only** — `Mods/Localization/en/TIEffectTemplate.en`. Do not
add them to project or weapon text.

## Adding nations for data capture

Set in `scripts/data/extraction.py`:

```python
AUTO_PERSIST_MY_NATIONS = True
ALWAYS_OVERWRITE_MY_NATIONS = True
```

Or set both to `False` and list nations in `config.yml`:

```yaml
my_nations:
  - United Kingdom
  - Germany
  - Mauritius
```

## AI content generation

The pipeline lives in `scripts/ai/` (code, config, prompts and schema
together) and stages candidates for review; nothing reaches `Mods/`
without an explicit apply. It talks to the project's model endpoint
(`https://ai.skytech.dk`, model `qwen3.8-flash-next-iq3_s`) through
`scripts/ai/client.py`, which is OpenAI-compatible and reads the answer
from `content` while ignoring `reasoning_content`. `./scripts/tiv.py ai
--dry-run --once` runs one cycle; see `docs/notes.md` rows 9-11 and 30.
