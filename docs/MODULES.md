# MODULES — design docs

Working contracts for the parts of the project, so a change in one place
can be checked against what other parts depend on. A module's contract
lives HERE, not in its source file; source comments explain non-obvious
decisions inline, never the whole contract.

Status: **partially filled.** Facts marked ✓ are probe-verified and cite
a `docs/notes.md` row. Items marked *unverified* came from reading code
once, not from running it — treat them as hypotheses. Filling the gaps is
part of backlog items #7 and #11.

## Part 1 — Global conventions

- **Writable data is `Mods/` and only `Mods/`.** `Game-ModsDir` and
  `Game-ModsDir-Localization` are symlinks into the game's
  `StreamingAssets`, i.e. the installation. ✓ (Golden Rule 3)
- **Encoding:** everything is UTF-8, currently with no BOM. Read with
  `utf-8-sig` anyway so a future BOM from an editor does not break
  parsing. ✓ (row 7)
- **An override is MERGED, not replaced.** If a mod entry reuses a
  base-game `dataName`, the engine takes the mod's fields and fills every
  missing field from the base entry. Proven in game, not assumed (notes
  row 24): a probe supplying only `dataName` + unlock chances + a marker
  cost displayed the marker cost *and* the base category and base prereq.
  Consequence: an override should carry **only the fields it intends to
  change**; restating inherited fields pins them, and the pin goes stale
  when the game patches that project. Since v1.3.0 that is the shipped
  form: 14 partial overrides across `TIProjectTemplate.json` and
  `TIHabModuleTemplate.json`, nothing else in `Mods/` shadows base content.
- **Anything that inspects an override must inspect the merged view.**
  A partial override has no `friendlyName`, `techCategory`, `prereqs` or
  cost of its own, so a check written against raw mod entries reports
  correct data as broken (notes row 26). `tests/conftest.py` merges base
  then mod for exactly this reason, and `scripts/mods/validate.py` exempts
  a `dataName` that exists in the base game from the fields it inherits —
  while still demanding them from mod-authored entries.
- **A localization key outlives its template entry.** Removing an override
  from a `TI*.json` file does not remove the mod's claim on that
  `dataName`'s strings: `Mods/Localization/en/{Template}.en` keeps
  overriding the base text (notes row 27). When retiring an override, grep
  the loc tree for the `dataName` too.
- **Data + localization are a pair.** A project is not finished until
  both `Mods/TIProjectTemplate.json` and the matching `.en` keys exist;
  the game renders a blank name otherwise.
- **Style:** 4 spaces, 79 columns, enforced by `tools/lint.sh`, which
  ratchets rather than blocks (1319 pre-existing violations at v1.3.0).
- **Naming:** `snake_case` functions, `PascalCase` classes, `UPPER_CASE`
  constants. Data names use `Project_<PascalCase>` for projects,
  `Effect_<name>` for effects, `Effect_X_lvlN` for levelled effects.

## Part 2 — Per-module contracts

### `Mods/TIProjectTemplate.json`

| Role | The research tree: 1137 entries. ✓ (row 1) |
|---|---|
| Loads | All of it at once; nothing partial. |
| Owns | Project identity (`dataName`), cost, prereq graph, effects granted. |
| Calls | Nothing. Pure data. |
| Data | Array of objects. Universal keys: `dataName`, `factionAvailableChance`, `initialUnlockChance`, `maxUnlockChance`. Near-universal (1128): `friendlyName`, `techCategory`, `AI_techRole`, `AI_criticalTech`, `AI_projectRole`, `researchCost`, `prereqs`, `oneTimeGlobally`, `repeatable`, `deltaUnlockChance`, `resourcesGranted`. Optional: `description` (23 entries), `altPrereq0` (3). ✓ (row 12) |
| Notes | `effects` is an array of **plain strings**, not objects. ✓ (row 12) `prereqs` resolves against a four-part namespace — see below. |

#### Project field reference

Folded in from the deleted `docs/adding_projects.md`. Required = present
on all 1137 entries; *near-universal* = 1126 (see row 12); *optional* =
proven in use but not everywhere.

| Field | Req | Meaning |
|---|---|---|
| `dataName` | required | Unique identifier. Also the key suffix for every localization entry. |
| `friendlyName` | near-univ | Player-visible name. Duplicated by the loc `displayName`; keep both in step. |
| `techCategory` | near-univ | One of the eight: MilitaryScience, SocialScience, Materials, SpaceScience, Energy, Xenology, InformationScience, LifeScience. Drives which tree branch it lands in. |
| `researchCost` | near-univ | Research points required. |
| `prereqs` | near-univ | Array of dataNames. Resolves against the **four-part namespace** below, not projects alone. |
| `effects` | near-univ | Array of **plain effect-name strings** (row 12), each of which must exist in `TIEffectTemplate.json`. 3 projects are missing this — backlog #16. |
| `AI_techRole` | near-univ | AI tech-selection role (e.g. `None`, `Core`, `Support`). |
| `AI_criticalTech` | near-univ | Boolean; whether the AI treats it as critical. |
| `AI_projectRole` | near-univ | AI project-selection role. |
| `oneTimeGlobally` | near-univ | Boolean; only completable once per game. |
| `repeatable` | near-univ | Boolean; researchable repeatedly. |
| `factionAvailableChance` | required | % chance the project is offered to a faction. |
| `initialUnlockChance` | required | % chance available at game start. |
| `deltaUnlockChance` | near-univ | % added to unlock chance per completed project. |
| `maxUnlockChance` | required | Ceiling for the unlock chance (see `scripts/mods/fix_unlock_chance.py`). |
| `resourcesGranted` | near-univ | Array of resources granted on completion (often empty). |
| `description` | optional | Inline description; only 23 entries use it, the rest rely on localization. |
| `altPrereq0` | optional | Alternative prerequisite slot; 3 entries use it. |

### `Mods/TITechTemplate.json`

| Role | The 25 mod tech gates that branch the research tree. ✓ (row 3) |
|---|---|
| Owns | Tech gate identity, referenced by project `prereqs`. |
| Data | Same family of shapes as projects; 25 entries in the mod, 149 in the base game. ✓ (row 3) |
| Notes | **A prereq may name a tech gate here, not just a project.** This is the single most common source of false "dangling prereq" reports. ✓ (row 2-3) |

### The prereq namespace (cross-cutting)

Resolve every `prereqs` entry against the union of:

1. mod projects — `Mods/TIProjectTemplate.json` (1137)
2. mod tech gates — `Mods/TITechTemplate.json` (25)
3. base-game projects — `Game-ModsDir/TIProjectTemplate.json` (750)
4. base-game techs — `Game-ModsDir/TITechTemplate.json` (149)

Against that union the unresolved set is **0**. Against namespace 1 alone
it is **225** — all false positives. ✓ (rows 2-3) Guarded by
`tests/test_mod_integrity.py`.

### `Mods/Localization/en/*.en`

| Role | Display text for every template field. |
|---|---|
| Loads | Flat text, one `key=value` per line. |
| Owns | `displayName`, `summary`, `description` per dataName. |
| Data | Keys shaped `<Template>.<field>.<dataName>`, e.g. `TIPowerPlantTemplate.displayName.<name>`. `TIProjectTemplate.en` holds 3384 keys. ✓ (row 7) |
| Notes | `{N}` placeholders appear **only** in `TIEffectTemplate.en` — 73×`{3}`, 28×`{8}`, 8×`{18}`, 14×`{0}`. ✓ (row 4) Semantics of those specifiers: verified in game where it matters — `{18}` is the inverse form (0.85 renders `18%`, 0.77 renders `30%`; row 39), the rest per rows 5 and 37. `sync_mods.sh` excludes `*.bak*`; the three stray backups that had accumulated were deleted in v2.61.0. |

### `scripts/ai/` (code and config together)

| Role | Generate candidate mod content with an LLM, stage it for review. |
|---|---|
| Loads | Prompt templates, schema and config from its own directory. |
| Owns | `scripts/ai/staging/` (gitignored). Nothing writes to `Mods/` without `--auto-apply`. |
| Calls | The endpoint through `scripts/ai/client.py` — the one transport. Nothing else in the tree speaks HTTP to a model. |
| Data | Candidate JSON validated against `scripts/ai/schema.json`, effect names restricted by `scripts/ai/effect_whitelist.txt`. Verified end to end since v1.5.0: one `tiv ai --dry-run --once` cycle produced a staged candidate from the real endpoint. |
| Config | `client.py` resolves endpoint and model in this order: argument, then `TI_AI_BASE_URL`/`TI_AI_MODEL`, then `scripts/ai/llm-config.yml`, then the built-in default (`https://ai.skytech.dk`, `qwen3.8-flash-next-iq3_s`). |
| Notes | **The response rule is the fragile part.** `choices[0].message.content` is the answer; `choices[0].message.reasoning_content` is the model's chain of thought. The client reads only `content` and raises rather than falling back — concatenating them feeds the JSON extractor the answer twice, once inside its own working-out (notes row 10). |

Entry points: `describe.py` (**the naming pipeline**, the `tiv describe`
target: drafts display names, summaries and descriptions from `bundle.py`
through the `style.py` gate into `reviews/<run>/items/`, never into `Mods/`),
`job.py` (**resumable batch state** — progress is the filesystem, so a run can
be stopped between entries and resumed exactly there, which matters because the
endpoint serves one caller at a time), `worker.py` (one cycle, the `tiv ai`
target), `swarm.py` (multi-model), `runner.py` (`run_cycle` core),
`client.py` (**transport**), `helpers.py` (extraction, validation, staging),
`prompts.py`, `selection.py`, `mining_leveler.py`.

Each of the three runnable entry points boots the repo root onto `sys.path`
before importing `scripts.ai.*`, because `python scripts/ai/worker.py` puts
its own directory on the path instead. Without that bootstrap the import
failed with `No module named 'scripts'`, the relative fallback failed too,
and `tiv ai` died on line 29 (notes row 31).

### `scripts/analysis/` — read-only reports

Safe to run any time: nothing here imports a writer, and every script exits
0 or prints a diagnostic. All of them are reachable as `tiv` commands
(`exotic`, `analyze-*`), and `tests/test_scripts.py` runs each one.

| Script | `tiv` command | Answers |
|---|---|---|
| `validate_exotic_prereqs.py` | `exotic` | Do all 17 exotic-material items have `Project_Exotics` in their transitive prereq chain? |
| `analyze_all_effects.py` | `analyze-effects` | Every effect across every project, with per-context value conversion (`--raw`, `--ctx`). |
| `prereq_fit.py` | `prereq-fit` | Programmes gated by a **part** instead of by a programme — the author's "Citizen's Ascent needs *Pebble Drive*" finding. Measured at v3.1.0: 419 of 1,007 mod programmes had a part as a prerequisite and 380 were gated by parts only, against **4 of 263 (2%)** in the base game. `tiv retarget-prereqs` (v3.2.0) took the 73 a shared subject can choose, so a bare run reported 346 part-gated, 321 parts-only and `--deep` 33; after v3.4.0 applied the table's 24 picks it reports **322 / 297 / 9**. It names the wrong gates, not the right parent: two cost-based selectors were measured and dropped (notes row 103). Its fixer is `retarget_prereqs.py` (`retarget-prereqs`), which replaces only the rows that share a subject and refuses the rest. `--candidates [--top N]` is the decision table for what is left: per open row, the programmes that grant the same effect **class** and are cheaper to reach, ranked same-line first, falling back to the coarse family (measured on the 33 open rows: 30 have a same-class candidate, 32 at coarse width, 1 has nothing). It proposes; it does not choose. `cost_to_reach` sums the whole ancestor set, so that price filter is also the cycle guard -- a descendant is always dearer than the row. |
| `ladder_gaps.py` | `rungs` | Numbered families whose rungs do not start at one: a lone "Mk4", a hole in the middle, or one rung claimed twice in a template. Reads display names from **mod and base game**, because the player sees the merged tree, and folds punctuation so `Cascade Extraction Metals` and `Cascade Extraction: Metals` are recognised as one family. `data/rungs-baseline.json` is a ratchet (raised only by `--record`), the same shape as the lint baseline and the effect audit (notes row 102). |
| `analyze_effects.py` | `analyze-priority` | The curated `data/project_effects.txt` list, with a category roll-up. |
| `analyze_weapon_balance.py` | `analyze-weapons` | DPS, DPS/slot, DPS per research cost, PD-vulnerability penalty, shared projects. |
| `analyze_powerplant_balance.py` | `analyze-powerplants` | Mod vs base output, efficiency, crew, output/cost per class. |
| `analyze_radiator_balance.py` | `analyze-radiators` | Specific power, temperature, vulnerability, power/cost. |
| `analyze_heatsink_balance.py` | `analyze-heatsinks` | Capacity, mass, capacity/cost per sink. |
| `find_project.py` | `find` | Search projects by dataName, `friendlyName` or **in-game display name**, flagging where the last two disagree — the trap that existed before dataNames were derived from display names in v2.60.0 (notes rows 38, 99). |
| `game_log.py` | `game-log` | The live `Player.log`: mod files loaded, per-template merge confirmations, error lines with context, and the engine's own `bad mod templates` verdict. Read-only; warns when the log predates a change to `Mods/` (notes row 34). |
| `graph.py` | `graph` | The merged (base + mod) tech/project graph, and the only place "tier" exists: `depth`, `unlocks` (prereq successors **plus** `requiredProjectName` hardware links), `cost_to_reach`, `peers`. Phase A1/B1 of `docs/CONTENT_PLAN.md`; also parses the six base-game templates that are not strict JSON (notes row 40). |
| `audit.py` | `audit` | **Is a grant worth what its peers charge?** A grant is judged only inside its own effect family (context + operation) and only against the grants whose `cost_to_reach` is within ±50% — the projects a player can actually choose between. Reports 34 families / 1,044 grants / 64 flagged; `data/audit-baseline.json` is the ratchet, so a flag that moves without a re-record shows as `NEW` (notes rows 96, 104, 106). Read-only: the exit code never judges. |
| `weapon_depth.py` | `analyze-weapon-depth` | **When does a weapon-damage bonus land?** One rule for all four damage families: cut `cost_to_reach` into bands (10k/50k/150k/300k), double the rung per band, then fit the rung set per family so the family's total stack is held. `--write` reassigns which project carries which rung; the suite `tests/test_weapon_depth.py` pins the fixed point. Reach-priced families are the reason #44's subject-rule retargeter refuses 11 rows (notes row 105) while its `--map` mode takes them. Moving a gate moves a grant's reach, so the band counts change and the fit drifts: v3.4.0 measured -3.7% / +1.4% / +3.5% / 0.0% on the four stacks against +/-1.3% for the first pass, and `TOTALS` in `tests/test_weapon_depth.py` is the ratchet that records it (notes row 109). |
| `bundle.py` | `bundle` | The context package a naming model needs for **one** entry, and nothing else: resolved prereqs and unlocks (through `graph.py`, so hardware links count), effects rendered into sentences, the entry's family, its depth and `cost_to_reach`, and the stats of the hardware it unlocks. Without it the model invents mechanics (notes row 41); it is the input half of `describe`. |
| `style.py` | `style` | The house style as executable rules, with the base-game measurements behind them (`--measure`): `N` for display names, `S` for summaries, `D` for descriptions, `T` for text that uses internal vocabulary. `docs/STYLE.md` is the human half. This is the gate `describe` runs every draft through, and the place #43's D6–D8 would go. |
| `review.py` | `review` | Render a finished `describe` batch as one table a human can review in a sitting: current text against the candidate, gate failures, and the drift flags that matter more than any single line (`--flagged`, `--failed`, `--md`). |
| `compare.py` | `compare` | Two `describe` runs side by side: which names moved, which text grew, which verdicts flipped — plus the batch-level measures (opening mix, name-change rate, length) that catch a run homogenising while every line passes. |
| `reference.py` | `reference` | Every display name, summary and description in one table (`--tsv`, `--md`), so problems only visible *across* entries show up; `--where <string>` answers "where does this string still live" across data, localization and drafts. |
| `common.py` | — | Shared loading: the merged base⊕mod project-cost table these comparisons price against. **`MODS_DIR` is derived here, from the repo root** — a tool cannot be pointed at another `Mods/` by rebinding a module attribute elsewhere, which is what made the v3.2.0 comparison measure nothing (notes row 106). |

Two rules learned the hard way (notes row 32): base-game data lives behind
`Game-ModsDir`, never a `~/Games/...` path; and a report that silently
compares against nothing is worse than one that crashes, so `common.py`
reads both directories and the cost columns are no longer all zero.

### `scripts/content/` — writes `Mods/`

Content generation and progression balancing. Every script here takes
`--dry-run`/`--apply` (a bare run exits 2), and `--apply` takes a
timestamped backup first.

| Script | `tiv` command | Writes | Notes |
|---|---|---|---|
| `balance_prereqs.py` | `balance-prereqs` | `TIProjectTemplate.json` `prereqs` | `--analyze` / `--dry-run` / `--apply` (required, mutually exclusive). Hours-long and resumable via `.balance_cache.json`, which it also writes under `--dry-run`. Seeded (`--seed 42`). |
| `balance_effects.py` | `balance-effects` | `TIProjectTemplate.json` costs + effect swaps | Deterministic (`seed 77`) but **not** idempotent: cost rises 5-15% per point while a category stays below 400%. No-op plans no longer rewrite the file. |
| `generate_content.py` | `generate` | `TIProjectTemplate.json`, `TITechTemplate.json` and the chosen equipment template, plus their `.en` | `--tier easy\|middle\|full`. Skips duplicate `dataName`s and existing loc keys, and caches every generated result in `.generate_cache.json` so nothing is regenerated. |

### `scripts/deprecated/` — kept, referenced by nothing

Five scripts that built the current data and are now finished, superseded,
or unsafe to rerun (each rerun would either duplicate effect definitions or
delete projects): `consolidate_mc_hl.py`, `consolidate_military.py`,
`generate_funding_effects.py`, `reduce_effects.py` and
`update_research_costs.py`. They are not reachable from `tiv`, and
`tests/test_scripts.py::test_deprecated_scripts_are_referenced_by_nothing`
keeps it that way. `scripts/deprecated/README.md` explains, one by one, why
each is there and what replaced it.

### `scripts/mods/`

Validation, reporting and a few mutating fixers. Full index with
writes/no-writes classification: `docs/SCRIPTS.md`.

| Script | `tiv` command | Writes | Notes |
|---|---|---|---|
| `validate.py` | `validate` | — | The cross-checks against the base game: duplicates, prereqs that resolve nowhere, effects with no template, partial localization. |
| `loc_audit.py` | `loc`, `loc-prune` | `.en` with `--delete` | **The one place localization rules live**: orphans, missing, partial, bad placeholders. `validate.py` delegates to it. `loc-prune` deletes orphan keys and nothing else, and only with `--delete`. |
| `prereq_cost.py` | `cost` | — | Total prerequisite cost per project/tech, and candidate chains to hang an entry on. |
| `scan_effects.py` | `effects` | — | Effect occurrence counts from a marker in `TIProjectTemplate.json` onward. Predates `analyze-effects`, kept because the marker view is still the quickest way to read one stretch of the file. |
| `retarget_prereqs.py` | `retarget-prereqs` | `TIProjectTemplate.json` `prereqs` with `--write` | #44: replace a programme's *part* gate with a programme of the same subject. Two modes. Without `--map` the parent is proposed by the subject rule, and it refuses single-gate violations, planned cycles, and any row whose grant is priced by reach. With `--map FILE` the parent is *decided* — `data/prereq-parents.txt`, one `<programme> <parent>` pair per line, `#` comments, a malformed line being a hard stop — and the subject rule is bypassed while every graph guard stays: parent must be a programme or tech, exactly one gate per row, not already a prereq, no cycle through the edges the map itself creates. Both modes print the walk to each row before and after (asked of the planned graph, since a map can re-parent another row's parent). A map re-run after the write reports `no part gate to replace` per row, so the record can be re-read without looking broken. v3.4.0 applied the 24 picks: 346/321/33 -> 322/297/9. |
| `migrate_datanames.py` | `rename-datanames` | everything, one-shot | The v2.60.0 dataName migration: derive names from display names and rewrite every reference. Frozen since — do not run it again. |
| `apply_drafts.py` | `apply` | `Mods/Localization/en/*.en` and JSON `friendlyName`/`description`, with `--write` | Lands a `describe` run's accepted drafts. Dry run by default, snapshot before writing, chain-merge so a partial acceptance cannot break a family. |
| `update_descriptions.py` | `descriptions` | `TIProjectTemplate.en` | The **2023 Ollama-era** summary rewriter, kept for reference. `describe` + `apply` replaced it: this one has no bundle, no gate and no review step. |
| `fix_unlock_chance.py` | `fix-unlocks` | `TIProjectTemplate.json` with `--write` | Clamp `maxUnlockChance` values. |
| `generate_weapon.py` | — | prints a snippet | Weapon template fragments from damage/DPS parameters. Not reachable from `tiv`; `tiv weapons` scores what exists instead. |
| `balance_checker/` | `weapons`, `armor`, `drives` | — | `weapons.py`, `armor.py` and `drives.py`: the three scored capability comparisons, invoked as `-m balance_checker.<name>`. |

### Root entry points

| Module | Role | Notes |
|---|---|---|
| `scripts/data/config.py` | Central paths | `BASE_DIR` derived from the file's own location, so the checkout is relocatable. |
| `scripts/data/extraction.py` | Savegame → CSV | Writes `campaign_history.csv`, `space_infrastructure.csv`. Generated files: never hand-edit. |
| `scripts/data/show-data.py` | Streamlit dashboard | Reads those CSVs. |
| `scripts/data/cleanup_saves.py` | Save archiver (`tiv cleanup-saves`) | Keeps the newest N saves per type in `terra-invicta-save/Saves/`, moves older ones to `archive/savegames/<type>/`. `--dry-run --once` for a single pass; bare runs loop, which is what `runme.sh` supervises. Logs to `scripts/logs/` (gitignored). |
| `scripts/tools/generate_outline.py` | Outline generator (`tiv outline`) | Regenerates `docs/Projects_Outline.md` with a mermaid dependency map from `TIProjectTemplate.json` and the `requiredProjectName` references. The output is generated and gitignored — never hand-edit it. |
| `scripts/tools/backup_audit.py` | Backup gate (`tiv backup`) | Checks `backup/` against its approved snapshot names; `--strict` fails on strays, a bare run only warns, and `tiv sync` calls it so an unapproved artefact is visible at the moment someone would otherwise commit it. |
| `scripts/tools/mining_bonus.sh`, `scripts/tools/project_list.sh` | Ad-hoc reporting | Shell one-offs over the mod JSON. Kept because they are still the fastest way to answer those two questions. |
| `tools/` | The repo's own gates | `check_structure.sh` (version lockstep: `VERSION` ↔ `ModInfo.json` ↔ changelog head ↔ newest tag with `--tag`), `lint.sh` (flake8 against `lint_baseline.txt`, `--strict` for `tests/`), `backup_data.sh`, and `hooks/` (the pre-commit hook that runs the default mode). |
| `runme.sh` | Process supervisor | Manages exactly three names: `extraction`, `cleanup`, `streamlit`. `BASE_DIR` is its own directory; env `TERRA_INV_DIR` overrides it. |
| `sync_mods.sh` | Push to game install | `rsync -a --delete` into `Mods/Enabled/LongWar`, excluding `*.bak*`. |

### `scripts/tiv.py`

| Role | The single entry point: one command table for the whole repo. |
|---|---|
| Owns | The command list, each with a `writes` classification (`reads`, `Mods/`, `save directory`, `game install`). |
| Calls | Nothing directly — it dispatches by **subprocess** to the script that owns each rule, so no check is duplicated here and each script stays the source of truth. |
| Data | `syspath=` adds a directory to `PYTHONPATH` for scripts that import a sibling package by bare name (`balance_checker`), which is why `weapons`/`armor`/`drives` are invoked as `-m balance_checker.x` rather than by path. |
| Notes | Two safety behaviours: `sync` force-adds `--dry-run` unless `--apply` is given, and every command whose `writes` is not `reads` **exits 2** unless the caller passed `--dry-run`/`--apply`/`--auto-apply` (v1.4.0: the guard used to cover `Mods/` only, and a bare `tiv cleanup-saves` started the save archiver's endless loop -- notes row 28). `tests/test_mod_integrity.py` asserts every command still points at a real file, so the table cannot rot. |

### `tests/`

| Role | Executable specification — the real spec, not the prose docs. Run after any change to `Mods/` or `scripts/`. |
|---|---|
| Data | `conftest.py` loads the REAL `Mods/` files. Base-game- and DLC-dependent fixtures skip cleanly when the install is absent (`DLC_ROOT` needs `.resolve()`: `Game-ModsDir` is a symlink, notes row 29). |
| Split | `test_mod_integrity.py` asserts **data** contracts (21 checks); `test_scripts.py` asserts **tooling** behaviour (12 checks, 33 in total). |
| Notes | Two checks are `xfail(strict=True)` known debt (backlog #16, #17): fixing the bug fails the suite until the marker is removed. The `SKELETON_DRIVES` allowlist is a ratchet that may shrink, never grow. |

What the behaviour module protects, one contract per check:

| Check | Contract |
|---|---|
| `test_every_script_parses` | no syntax error in `scripts/` survives a bulk rewrite |
| `test_usage_lists_every_command` | `tiv` documents its whole command table |
| `test_every_writing_command_refuses_a_bare_run` | every write target refuses without a flag **and** `Mods/` is byte-identical afterwards |
| `test_sync_dry_run_is_the_default` | `tiv sync` previews; it never writes the install unasked |
| `test_sync_apply_preserves_workshop_metadata` | notes row 22: `--delete` never removes `WorkshopItemInfo.xml`/`ItemData.txt` |
| `test_validate_accepts_the_partial_overrides` | the merged-view exemption (v1.3.0) still holds |
| `test_validate_rejects_a_new_entry_missing_required_fields` | …and is scoped to base-derived entries only |
| `test_loc_audit_flags_an_orphan_key` | notes row 27: an orphaned `.en` key is an active override |
| `test_read_only_commands_are_clean_on_the_real_data` | `validate`/`loc` exit 0 on the shipped data |
| `test_release_lockstep_gate_passes` | `VERSION` = `ModInfo.json` = changelog head |
| `test_lint_ratchet_holds` | the flake8 baseline only ever falls |

Behaviour checks never touch the game install or rewrite `Mods/`: the sync
checks aim `sync_mods.sh` at a temporary destination through `SYNC_DEST`, and
data mutations run against a throwaway copy (`mods_copy`).

## Part 3 — Data shapes (persisted state)

Three kinds of persisted state, with different rules:

1. **Authored** — `Mods/*.json`, `Mods/Localization/en/*.en`. Source of
   truth. Edited by hand or by scripts; always validated afterwards.
2. **Generated** — `campaign_history.csv`, `space_infrastructure.csv`,
   `docs/Projects_Outline.md`, `scripts/content/.generate_cache.json`,
   `scripts/content/.balance_cache.json`. Never hand-edit; rerun the
   generator.
   The caches are what make the long generator runs resumable, so
   deleting them is not free.
3. **Runtime scratch** — `scripts/storage/` (~4300 raw LLM dumps),
   `scripts/logs/`, `runme.logs/`, `runme.pids/`, `scripts/ai/staging/`.
   All gitignored. Safe to clear, useful for debugging.
4. **Recovery artefacts** — `backup/`, gitignored except its own README.
   Date-stamped `git bundle`s of every ref, and `Mods/` snapshots taken
   before a bulk rewrite. Not part of the project and not needed to rebuild
   it: the source of truth is `Mods/` plus `scripts/`, and the tooling can
   regenerate everything else. The directory is the one place nothing else
   reviews, so its rules are executable —
   `scripts/tools/backup_audit.py` (`tiv backup`) enforces the name patterns,
   `tiv sync` prints warnings for strays, and
   `test_backup_dir_holds_only_approved_artefacts` fails on one.

There is no schema version or migration system. The version stamp is
`VERSION` + `Mods/ModInfo.json`, kept in lockstep by
`tools/check_structure.sh`.

## Part 4 — Recipe: adding a new project

1. Add the entry to `Mods/TIProjectTemplate.json` with the full field set
   (row 12 lists it). Every prereq must resolve in the four-part
   namespace.
2. Add `TIProjectTemplate.displayName.<dataName>` and
   `TIProjectTemplate.summary.<dataName>` to
   `Mods/Localization/en/TIProjectTemplate.en`. No `{N}` placeholders —
   those are effect-only (row 4).
3. If it grants an effect, the effect name must already exist in
   `Mods/TIEffectTemplate.json`, and its description lives in
   `TIEffectTemplate.en` with the correct specifier.
4. Run `python3 -m pytest` — the harness asserts namespace resolution,
   localization coverage, orphan keys and duplicate keys.
5. `./sync_mods.sh --dry-run`, then `./sync_mods.sh`.
