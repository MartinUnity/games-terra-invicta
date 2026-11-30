# SCRIPTS — which script for which job

**Start here: `./scripts/tiv.py`.** It is the single entry point, and it
knows which commands read and which write. Every script below is still
runnable directly; `tiv` just gives one naming convention and one place
that lists them.

```bash
./scripts/tiv.py                 # list commands, grouped by risk
./scripts/tiv.py validate        # run one
./scripts/tiv.py generate --help # flags pass through unchanged
```

Two deliberate safety behaviours live in the dispatcher:

- `tiv sync` runs `sync_mods.sh --dry-run` unless you pass `--apply`. It
  is the only command that writes into the game installation.
- a command that rewrites `Mods/` **refuses to run** unless you pass the
  script's own `--dry-run` or `--apply`. It cannot be run bare by
  accident.

`runme.sh` is not replaced: it supervises the three long-running
processes (PID files, logs, restart). `tiv start|stop|restart|status|logs`
delegates to it. Division: `tiv` = one-shot commands, `runme.sh` = daemons.

## The rule that matters

Before running anything that writes `Mods/`:

```bash
tools/backup_data.sh --archive before-<script-name>
./scripts/tiv.py sync          # dry-run by default; --apply to push
```

A `--dry-run` that prints nothing is a bug in the script, not a no-op.

## Savegame pipeline — `scripts/data/`

Reads savegames and writes tables/dashboards. Source of truth for the
generated CSVs; see `scripts/data/config.py` for every path constant.

| Script | Writes | Purpose |
|---|---|---|
| `scripts/data/extraction.py` | no (writes CSVs) | Parse savegames into `campaign_history.csv` / `space_infrastructure.csv` for playtest analysis. |
| `scripts/data/show-data.py` | no | Streamlit dashboard over those CSVs. |
| `scripts/data/config.py` | no | Central path constants, derived from the
file's own location. The other three import it. |
| `runme.sh` | no | Starts/stops three processes: `extraction`, `cleanup`, `streamlit`. |
| `sync_mods.sh` | **the game install** | `rsync -a --delete Mods/` → game's `Mods/Enabled/LongWar`. Dry-run first. |

## Validation and reporting — safe to run any time

| Script | Writes | Purpose |
|---|---|---|
| `scripts/mods/validate.py` | no | The main read-only validator over all mod JSON. Run this first. |
| `scripts/mods/scan_effects.py` | no | Count effect occurrences across projects. |
| `scripts/mods/balance_checker/{weapons,armor,drives}.py` | no | Capability scoring + prereq-cost outliers. **Run as modules** (`tiv weapons`): they use relative imports, so `python -m balance_checker.weapons` with `PYTHONPATH=scripts/mods`. |
| `scripts/mods/prereq_cost.py` | no | Total prereq cost per project; suggests chains. |
| `scripts/mods/generate_weapon.py` | no | Computes weapon templates and **prints** them; you paste or pipe. |
| `scripts/analysis/analyze_*.py` (6 files) | no | Balance analysis: all effects, priority effects, weapons, heatsinks, radiators, power plants. All wired into `tiv` as `analyze-*`.
| `scripts/analysis/audit.py` | no | **`tiv audit`** — peer-level balance: each grant against the ones a player could pick instead (same effect context, reach within ±50%), flagged below p10 or above p90. Report only: never writes, never fails the build. `--baseline data/audit-baseline.json` marks new flags `NEW`; `--write-baseline` records today's. |
| `scripts/analysis/validate_exotic_prereqs.py` | no | Verifies exotic-material items have Exotics in their transitive prereq chain (`tiv exotic`). |
| `scripts/analysis/find_project.py` | no | Look up a project by dataName, `friendlyName` or the name the game shows (`tiv find`). |
| `scripts/analysis/game_log.py` | no | Reads the live `Player.log` via the `GameLog.log` symlink: mod files loaded, merged templates, errors, and the engine's `bad mod templates` verdict (`tiv game-log`). |
| `scripts/analysis/graph.py` | no | The merged tech/project graph: depth (tier), unlocks including `requiredProjectName` hardware links, cost-to-reach, peer cohorts (`tiv graph`). |
| `scripts/tools/generate_outline.py` | no (writes `docs/Projects_Outline.md`) | Regenerate the mermaid dependency map of the research tree. Output is gitignored: it is generated, never hand-edited. |
| `scripts/tools/backup_audit.py` | no | Audits `backup/` against its approved name patterns; `--strict` exits 1 on strays, warn-only otherwise (`tiv backup`). |
| `scripts/tools/mining_bonus.sh` | no | Dump mining bonus data. |
| `scripts/tools/project_list.sh` | no | Project list for the AI worker. |

## Writes `Mods/` — dry-run, then archive, then apply

| Script | Writes | Purpose |
|---|---|---|
| `scripts/data/cleanup_saves.py` | save dir | Archive/tidy savegames, keeps newest N per type. |
| `scripts/mods/update_descriptions.py` | **yes**, 18 call sites | Rewrite project summaries via the LLM. Highest-blast-radius script here. |
| `scripts/mods/fix_unlock_chance.py` | **yes** | Clamp `maxUnlockChance` values. |
| `scripts/mods/loc_audit.py` | **yes, with `--delete`** | Find orphan/missing/partial localization. Read-only without `--delete`. |
| `scripts/mods/retarget_prereqs.py` | **yes, with `--write`** | Replace a programme's *part* gate with a programme of the same subject (#44 option A): 73 of the 106 deep rows, 33 left as decisions (22 with no same-subject candidate, 11 priced by their reach). Bare run prints the whole plan and writes nothing. |
| `scripts/content/balance_prereqs.py` | **yes**, with `--apply` | Redistribute prerequisites for progression spread. `--analyze` and `--dry-run` are safe. Hours long, resumable. |
| `scripts/content/balance_effects.py` | **yes**, with `--apply` | Lift effect tiers below 400% into range, adjust cost. |
| `scripts/content/generate_content.py` | **yes**, with `--apply` | The main content generator: `easy`/`middle`/`full` tiers. `--dry-run` first, always. |

`scripts/deprecated/` holds five finished or unsafe-to-rerun scripts that
built the current data (`consolidate_mc_hl`, `consolidate_military`,
`generate_funding_effects`, `reduce_effects`, `update_research_costs`).
They are reachable from nothing; read `scripts/deprecated/README.md` before
even thinking about running one.

## AI pipeline — `scripts/ai/` (code and config together)

Generates staged candidate projects for review. All model traffic goes
through `client.py`, which speaks the OpenAI-compatible API of the
project's endpoint (`https://ai.skytech.dk`, model
`qwen3.8-flash-next-iq3_s`) and reads the answer from `content`, ignoring
`reasoning_content` (notes rows 9-11, 30). Endpoint and model resolve as
argument > `TI_AI_BASE_URL`/`TI_AI_MODEL` > `llm-config.yml` > default.

| Script | Writes | Purpose |
|---|---|---|
| `scripts/ai/worker.py` | staging only | Generate candidate projects for one cycle. |
| `scripts/ai/swarm.py` | staging only | Multi-model orchestrator. |
| `scripts/ai/runner.py` | staging only | Core `run_cycle` orchestration. |
| `scripts/ai/helpers.py` | no | JSON extraction, HTTP/CLI model calls, staging, validation. **The file to change for item #5.** |
| `scripts/ai/prompts.py` | no | Prompt building. |
| `scripts/ai/selection.py` | no | Template/effect selection. |
| `scripts/ai/mining_leveler.py` | no | Mining bonus level suffix mapping. |

Candidates land in `scripts/ai/staging/` (gitignored). Nothing reaches
`Mods/` without an explicit `--auto-apply`.

## Savegame housekeeping

| Script | Writes | Purpose |
|---|---|---|

## Recipes that were previously in `docs/one_off_docs.md`

That file is gone; its commands live here. Both scripts rewrite `Mods/`
— archive first (`tools/backup_data.sh --archive <label>`).

### Rebalancing research progression by effect tier

```bash
# 1. See the current skew. No AI, no writes.
python3 scripts/content/balance_prereqs.py --analyze

# 2. Full dry-run with AI scoring. Hours long, resumable via
#    scripts/content/.balance_cache.json -- do not delete that cache.
python3 scripts/content/balance_prereqs.py --dry-run

# 3. Only once the preview reads correctly.
python3 scripts/content/balance_prereqs.py --apply
```

### Generating new content

```bash
# Easy -- new projects reusing existing effects
python3 scripts/content/generate_content.py --tier easy --count 20 --dry-run
python3 scripts/content/generate_content.py --tier easy --count 20 --apply

# Middle -- a new tech gate plus 2-4 child projects
python3 scripts/content/generate_content.py --tier middle --count 5 --apply
python3 scripts/content/generate_content.py --tier middle --count 3 \
    --themes "alien biology" "quantum drives" "social media" --apply

# Full -- new equipment plus the project that unlocks it
python3 scripts/content/generate_content.py --tier full --type drive --count 3 --apply
python3 scripts/content/generate_content.py --tier full --type laser --count 2 --apply
```

`--type` accepts: laser, gun, magnetic, drive, powerplant, missile,
particle, plasma, radiator, heatsink, armor, hab.

Resumability note: `scripts/content/.generate_cache.json` is what makes a
re-run continue instead of repeating hours of work. Same for
`.balance_cache.json`. Both are tracked on purpose.

### Regenerating `docs/Projects_Outline.md`

```bash
python3 scripts/tools/generate_outline.py
```

Reads `Mods/TIProjectTemplate.json`, scans `Mods/*.json` for
`requiredProjectName` references, and writes a mermaid `graph LR` plus a
per-project section. Nodes are coloured by `techCategory`. A
`requiredProjectName` pointing at a missing project becomes a placeholder
node rather than an error. The output is gitignored — regenerate it, do
not commit it. Run from anywhere; paths resolve from the script's own
location.

## Triage pending (backlog item #7)

`scripts/deprecated/` is described by its own README as "not intended for
regular use and may be broken at any time", yet `generate_content.py`
(1497 lines) and `balance_prereqs.py` (909 lines) are load-bearing. The
classification above is by observed behaviour only; it does not claim
any of these work. Do not delete anything here without checking git
history and asking.
