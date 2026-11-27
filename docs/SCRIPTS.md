# SCRIPTS — which script for which job

The `scripts/` tree grew organically: ~30 entry points, no naming
convention, and the folder names do not tell you whether a script will
**read** your mod or **rewrite** it. This file is the index. Fixing the
underlying layout is backlog item #15; until then, read this first.

Classified by measured behaviour (grep for write calls), not by folder
name. **"Writes" means it edits `Mods/`** — those need a dry-run and an
archive first (`tools/backup_data.sh --archive <label>`).

## The rule that matters

Before running anything in the **writes** column:

```bash
tools/backup_data.sh --archive before-<script-name>
./sync_mods.sh --dry-run      # only if the script touched Mods/
```

Most destructive scripts take `--dry-run` / `--apply`. Use it. A
`--dry-run` that prints nothing is a bug in the script, not a no-op.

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
| `scripts/mods/prereq_cost.py` | no | Total prereq cost per project; suggests chains. |
| `scripts/mods/check_localization.py` | no | Check mod entries against the `.en` files. |
| `scripts/mods/check_weapons.py` | no | 6-line shim → `balance_checker/weapons.py`. |
| `scripts/mods/check_armor.py` | no | 6-line shim → `balance_checker/armor.py`. |
| `scripts/mods/check_drives.py` | no | 6-line shim → `balance_checker/drives.py`. |
| `scripts/mods/generate_weapon.py` | no | Computes weapon templates and **prints** them; you paste or pipe. |
| `scripts/one_off/analyze_*.py` (7 files) | no | Balance analysis: all effects, priority effects, weapons, heatsinks, radiators, power plants. |
| `scripts/one_off/validate_exotic_prereqs.py` | no | Verifies exotic-material items have Exotics in the prereq chain. |
| `scripts/tools/generate_outline.py` | no (writes `docs/Projects_Outline.md`) | Regenerate the mermaid dependency map of the research tree. Output is gitignored: it is generated, never hand-edited. |
| `scripts/tools/mining_bonus.sh` | no | Dump mining bonus data. |
| `scripts/tools/project_list.sh` | no | Project list for the AI worker. |

## Writes `Mods/` — dry-run, then archive, then apply

| Script | Writes | Purpose |
|---|---|---|
| `scripts/data/cleanup_saves.py` | save dir | Archive/tidy savegames, keeps newest N per type. |
| `scripts/mods/update_descriptions.py` | **yes**, 18 call sites | Rewrite project summaries via the LLM. Highest-blast-radius script here. |
| `scripts/mods/fix_unlock_chance.py` | **yes** | Clamp `maxUnlockChance` values. |
| `scripts/mods/loc_audit.py` | **yes, with `--delete`** | Find orphan/missing/partial localization. Read-only without `--delete`. |
| `scripts/one_off/balance_prereqs.py` | **yes**, with `--apply` | Redistribute prerequisites for progression spread. `--analyze` is safe. Hours long, resumable. |
| `scripts/one_off/balance_effects.py` | **yes** | Lift effect tiers below 400% into range, adjust cost. |
| `scripts/one_off/update_research_costs.py` | **yes** | Reduce cost for effect-matched projects, clamp outliers. |
| `scripts/one_off/reduce_effects.py` | **yes** | Trim over-abundant effects (Pherocyte, HabResearch, MarketSales). |
| `scripts/one_off/generate_content.py` | **yes**, with `--apply` | The main content generator: `easy`/`middle`/`full` tiers. `--dry-run` first, always. |
| `scripts/one_off/generate_funding_effects.py` | **yes** | SpaceDevPriority effects + ~40 projects. |
| `scripts/one_off/consolidate_mc_hl.py` | **yes** | Merge MC mining and human-lifespan projects. |
| `scripts/one_off/consolidate_military.py` | **yes** | Merge MilitaryPriority projects. |

## AI pipeline — `scripts/ai/` (code and config together)

Generates staged candidate projects for review. **Currently broken
against the live endpoint**: the HTTP client speaks Ollama-native
`/api/generate` and hardcodes `localhost:11434`, while the project's
endpoint is OpenAI-compatible only (notes rows 9-11, backlog item #5).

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
python3 scripts/one_off/balance_prereqs.py --analyze

# 2. Full dry-run with AI scoring. Hours long, resumable via
#    scripts/one_off/.balance_cache.json -- do not delete that cache.
python3 scripts/one_off/balance_prereqs.py --dry-run

# 3. Only once the preview reads correctly.
python3 scripts/one_off/balance_prereqs.py --apply
```

### Generating new content

```bash
# Easy -- new projects reusing existing effects
python3 scripts/one_off/generate_content.py --tier easy --count 20 --dry-run
python3 scripts/one_off/generate_content.py --tier easy --count 20 --apply

# Middle -- a new tech gate plus 2-4 child projects
python3 scripts/one_off/generate_content.py --tier middle --count 5 --apply
python3 scripts/one_off/generate_content.py --tier middle --count 3 \
    --themes "alien biology" "quantum drives" "social media" --apply

# Full -- new equipment plus the project that unlocks it
python3 scripts/one_off/generate_content.py --tier full --type drive --count 3 --apply
python3 scripts/one_off/generate_content.py --tier full --type laser --count 2 --apply
```

`--type` accepts: laser, gun, magnetic, drive, powerplant, missile,
particle, plasma, radiator, heatsink, armor, hab.

Resumability note: `scripts/one_off/.generate_cache.json` is what makes a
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

`scripts/one_off/` is described by its own docs as "not intended for
regular use and may be broken at any time", yet `generate_content.py`
(1497 lines) and `balance_prereqs.py` (909 lines) are load-bearing. The
classification above is by observed behaviour only; it does not claim
any of these work. Do not delete anything here without checking git
history and asking.
