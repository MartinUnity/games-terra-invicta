# BACKLOG — task ledger + session handovers

This file is the project's working memory across sessions. Agents read
the top open item's handover to resume; humans reorder/prioritise freely.

## The plan (agreed 2026-07-24)

The tidy-up is staged so each phase leaves the repo working. Do not start
a phase before the previous one is verified.

| Phase | Scope | State |
|---|---|---|
| 0 | Adopt the `agents-template` workflow: constitution, backlog, evidence log, module docs, changelog, lockstep gate, test harness | **done** (v1.1.0, item #1) |
| 1 | Repo surface: declutter root, dead dirs, settle `one_off/`, merge `ai-worker/` into `scripts/ai/` | **done** (v1.1.1, items #8-10) |
| 2 | Docs merge: fold README/`MOD_SUMMARY`/`one_off_docs`/`adding_projects`/`ai_guidelines`/`log_errors` into the canonical five; delete the rest | **done** (v1.1.2, items #14, #18) |
| 3 | Scripts rationalization: one entry point, retire overlapping validators, drive lint debt down | **done** (v1.2.0, items #11, #15) |
| 4 | Deepen the harness: cover `scripts/` behaviour, not just data integrity | **done** (v1.4.0, items #2, #12, #23) |
| 5 | LLM layer: OpenAI-compatible client against the live endpoint, config reconciled | **done** (v1.5.0, items #5, #6) |
| 6 | Mod content work — see `docs/CONTENT_PLAN.md` | in progress |

Decisions taken when the plan was agreed: version baseline `v1.0.0` at old
`main` HEAD; local LLMs are re-aligned now rather than parked; `one_off/`
is **triaged, not deleted**.

**v2.0.0 is the structural-integrity gate, not a content release — and it is
cut (2026-11-28).** The repo layout, harness, docs and tooling are trustworthy
and every base-game override is partial; the six open items that defined the
gate are closed. Any change that alters how the mod plays for an existing
campaign — new tech trees, projects moved between trees, new equipment tiers —
waits for v2.1+. The reason is the one item #22 raised: a player mid-game sees
the research tree change under them, which is a different kind of release and
needs to be announced as one. #20 and #21 (the 12 missile variants and the ETC
gun MRK tiers) were pencilled in for v2.0.0 mid-session and moved to **v2.1**
when the user ruled that v2.0.0 stays content-free.

## v3 — open, and the working rules it inherits

v2 closed at **v2.63.0**. Nothing in v2 was ever published as a game release, so
no player holds a v2 save; the line exists as the repair of the mod's own data.
What v3 inherits from it:

- **`dataName`s are frozen** (v2.62.0, `AGENTS.md` golden rule 2). Values,
  prereqs, effects, text and display names are all free. Renaming a display name
  no longer renames the `dataName`, and the two are allowed to diverge.
- **A save only breaks on a changed or missing `dataName`** (notes row 101). Since
  v3 may still change those in principle and nobody is playing v2, the cost of
  being wrong is a new game rather than a broken download.
- **New content is additive**: a new entry takes a `dataName` derived from its
  display name and never reuses one that shipped.

The queue, in the order worth doing rather than the order they were filed:

| Order | Item | Why it is here |
|---|---|---|
| 1 | **#45** the 23 families whose rung numbers lie | display-names only, and `tiv rungs` already lists them; fixes `Aquatic Wealth Mk4` and the six truncated stems |
| 2 | **#43** D6–D8 and family-at-a-time drafting | the Jitter Stream problem: voice, name-as-subject, hardware vocabulary; needs the gate extended *and* the bundle to carry siblings |
| 3 | **#41** the 64 grants the effect audit flags | balance, concentrated in mining and control-point upkeep; the list moves with reach by design — 62 at v3.1.0, 64 after v3.2.0 (notes row 106) |
| 4 | **#42** decide what to do with `.generate_cache.json` | first time content generation runs again |
| 5 | **#39**, **#37**, **#20–22**, **#35(c)**, **#38** | new content: spec-driven families, T4/T5 stations, missile variants, the power ceiling, the quoted nickname |

## Open items

| # | Item | Status | Notes |
|---|---|---|---|
| 1 | Adopt the `agents-template` workflow: constitution, backlog, evidence log, module docs, changelog, lockstep version gate | done | v1.1.0 (Phase 0), baseline tagged `v1.0.0` at old `main` HEAD `b719afe`. Delivered: `AGENTS.md`, `BACKLOG.md`, `docs/notes.md`, `docs/MODULES.md`, `docs/history/CHANGELOG.md`, `tools/check_structure.sh` (version/changelog/tag lockstep), `tools/lint.sh` (ratchet), `tools/backup_data.sh`. Phases 1-5 then used it unchanged (v1.1.1 … v1.6.0). |
| 2 | Build a real test harness (`tests/`) with the mutation rule wired in | done | Phase 0 built the data half; **v1.4.0 built the behaviour half** in `tests/test_scripts.py`: every script in `scripts/` must parse; `tiv`'s usage listing must cover its own command table; every write command must refuse a bare run *and* leave `Mods/` byte-identical; `sync` must default to a dry run and must preserve the workshop metadata on a real apply (aimed at a temp destination via `SYNC_DEST`); `validate` must accept the partial overrides *and* still reject a mod-authored entry missing fields; `loc` must flag an orphan key; the release gate and the lint ratchet must pass. Every new assertion was mutation-tested (notes rows 28-29). |
| 3 | Verify the localization specifier semantics in-game | done | v1.9.1. Answered in game by the user from two tooltips of the mod's own MC-masking line, which carries `{18}`, `{3}` and `{8}` in one string: "Mission Control Usage Masked - Basic" (0.85) rendered **18% / +85% / -15%** and "- Intermediate" (0.77) rendered **30% / +77% / -23%**. `{18}` is therefore `(1/value − 1) × 100` — the inverse form, as row 5 said — not `value × 100`, which is what the vanilla `// 18: value as percentage increase` comment implies and would have printed 85% and 77%. `{3}` and `{8}` are confirmed by the same reads. Notes row 39 records the arithmetic; the 8 mod effects using `{18}` are correct as authored; `AGENTS.md` golden rule 3 states the formula so nobody "fixes" them back to `{3}`. |
| 4 | Complete or remove the 11 empty drive projects | done | v1.1.3, Option A. notes row 6: `Project_CavityDrive`, `Project_AdvancedCavityDrive`, `Project_PebbleDrive`, `Project_AntimatterSpiker`, `Project_AntimatterMicrofissionDrive`, `Project_AntimatterPlasmaCoreTorch`, `Project_SuperconductingMassDriver`, `Project_NeutronFluxTorch`, `Project_TritonPolywellDrive`, `Project_PegasusDrive`, `Project_FirestarFissionLantern`. All fields `null`, no localization. Needs a decision: author them, or delete them. Independently confirmed by `scripts/mods/validate.py` once its own path bug was fixed (notes row 15). **Root cause found, notes row 19**: they were broken partial overrides of real base-game projects, not new content — the mod kept only the three unlock-chance fields and dropped cost/category/prereqs/name. All 11 were rebuilt from their base definitions with only the chances forced to 100, preserving the original intent (a playthrough showed these drives were missable). 56 base-game templates unlock through these projects, so deleting them was never the right call. |
| 5 | Rewrite `scripts/ai/` against the OpenAI-compatible endpoint | done | v1.5.0. New `scripts/ai/client.py` is the only transport: OpenAI chat-completions, endpoint/model resolved as argument > `TI_AI_BASE_URL`/`TI_AI_MODEL` > `llm-config.yml` > default (`https://ai.skytech.dk`, `qwen3.8-flash-next-iq3_s`). Reads `content` and raises rather than falling back to `reasoning_content`. The Ollama-native paths (`/api/generate`, `ollama run`, `ollama list` probe) are gone; `--ollama-url` became `--base-url` in all three CLIs, `--probe-wait` died with the probe, and `swarm.py`'s two local model names became the one id the endpoint serves. Verified end to end: `tiv ai --dry-run --once` staged a real candidate (notes row 30). Also fixed the missing import bootstrap that made `tiv ai` die on line 29 before ever calling the model (notes row 31). |
| 6 | Reconcile mod docs with measured reality | done | v1.1.2. `MOD_SUMMARY.md`'s "1,128" is correct as *categorized* projects (notes row 12), so it was left alone as a player-facing figure; the 11 skeletons are dev detail tracked in #4. `README.md` rewritten around the real layout and now states plainly that the AI pipeline is broken rather than documenting a model name that cannot be reached. |
| 7 | Triage `scripts/one_off/` (~5k lines, self-described "may be broken at any time") | done | v1.6.0. Triaged, not deleted: 7 read-only reports -> `scripts/analysis/`, 3 live writers -> `scripts/content/`, 5 finished or unsafe scripts -> `scripts/deprecated/` (with a README explaining each). 12 of the 15 were still load-bearing or useful; only 5 were dead. Two bug classes fell out: a dead `~/Games/TerraInvicta/templates` path in 10 places (3 reports crashed on every run, 3 more silently ran without base-game data) and comparison reports that priced only mod projects so every base-game row read cost 0. `balance_effects.py` was repaired (it had no flags at all, only an `input()` prompt) and `tiv` retired its 3 commands for deprecated scripts while gaining `analyze-priority` for the orphaned one. Notes rows 32-33. |
| 8 | Merge `ai-worker/` into `scripts/ai/` | done | v1.1.1. `llm-config.yml`, `prompts.md`, `schema.json`, `effect_whitelist.txt` and `staging/` now sit beside the code; `ai-worker/` is gone. `README.md` (documented files that never existed) and `requirements.txt` (its 3 deps were already in the root one) were dropped. `AI_DIR` in `worker.py`/`runner.py` is now the module's own directory. |
| 9 | Remove the dead `scripts/utils/` directory | done | v1.1.1. Held only stale `.pyc` for `ai_prompts`/`ai_runner`/`ai_selection`/`ai_worker_helpers`/`mining_leveler` — modules that had already moved to `scripts/ai/`. No `.py` files, nothing imported it. |
| 10 | Declutter the repo root | done | v1.1.1. New layout: `scripts/data/` (`extraction.py`, `show-data.py`, `config.py`, `cleanup_saves.py`), `data/` (the two CSVs, `project_effects.txt`, `update_effects.txt`, `dashboard_state.json`), `assets/` (`longwar.png`). Root is now 11 files. Left in place deliberately: `config.yml` (your local nation list), `runme.sh`, `sync_mods.sh`, the workspace file, and the symlinks. |
| 11 | Consolidate the overlapping validators | done | v1.2.0. `scripts/mods/validate.py`, `loc_audit.py` and `check_localization.py` all inspect localization with different rules; `check_armor.py`/`check_drives.py`/`check_weapons.py` are 6-line shims into `balance_checker/`. Resolved: localization rules now live only in `loc_audit.py` (`validate.py` delegates to it and owns just the base-game cross-checks); `check_localization.py` was a strict subset, already wrong about base-derived projects, and is deleted; the three `check_*.py` shims are deleted because `tiv` dispatches `balance_checker/` as modules. |
| 12 | Add a prereq-namespace check to the harness | done | v1.1.3. `test_prereqs_resolve_against_four_part_namespace` resolves every prereq against projects + mod techs + base projects + base techs, and its sibling test pins the project-only view's false-alarm count (532 after the merged view landed in v1.3.0) so a narrowing cannot be mistaken for a fix. |
| 13 | Decide the fate of 33 stale branches | done | v1.8.0. User's call: "kill the stale branches; they'll be hopelessly outdated no matter what." All 34 stale local branches deleted; `main` and `refactor-repo-surface` remain. Before deleting, every ref was bundled and verified into the new gitignored `backup/` directory (`backup/refs-20261128.bundle`, 24 MB, "records a complete history"), which is where the user can actually find it. The remote half is item #27. |
| 14 | Migrate `Mods/ModInfo.json`'s TODO payload out of the mod file | done | v1.1.2. `ModInfo.json` is now Title/Description/Version/Author only. The payload was migrated rather than deleted, because verification contradicted "all added": the guns and the `DONE -` items check out, but **all 12 missile variants are absent** (notes row 16) — now items #20-21. Two `THINGS_TO_CHANGE` asks became #22. |
| 15 | Give the `scripts/` tree a single documented entry point | done | v1.2.0. `runme.sh` supervises three processes by name; the other ~30 scripts each have bespoke flags documented in `README.md`. `scripts/tiv.py` is now that entry point: one command table, grouped by whether the command reads or writes, dispatching by subprocess so no check is duplicated. `runme.sh` keeps the daemons. Two safety nets: `sync` is dry-run unless `--apply`, and any `Mods/`-writing command exits 2 unless given `--dry-run`/`--apply`. |
| 16 | 3 projects grant no effects | done | v1.1.3. `Project_MiniatureWaterHeatSink`, `Project_ScrappedAluminiumFoamPlating`, `Project_ScrappedAluminiumFinRadiator` have `effects: null` while being otherwise complete, so researching them does nothing. Found by the new harness on its first run. Not a content gap: all three unlock equipment via `requiredProjectName` on the heat-sink/armour/radiator template, which is how the other 117 unlock-by-reference projects work too. They were simply missing `"effects": []`. A test now asserts every project declares the key. |
| 17 | Duplicate localization key | done | v1.1.3. `TIProjectTemplate.description.Project_PointDefenseArray_T0` is defined twice in `Mods/Localization/en/TIProjectTemplate.en`; the second silently wins. No decision was needed after all: both occurrences held **identical text**, so the second was a pure copy-paste and was deleted. The file has no duplicate keys now. |
| 19 | Decide what `Mods/longwar.png` is for | done | v1.6.0. Same question as #26, now answered: it is the Steam-sized derivative of `assets/longwar.png` — 845x461 / 710 KB against the original's 2816x1536 / 8.7 MB, scaled down because the Workshop caps preview images near 1 MB (the bytes differ, the picture does not). The shipped copy is tracked in git since v1.5.0, and `LocalSaves/` (the AI worker's backup dir) is ignored. |
| 18 | Consolidate the docs into the canonical five | done | v1.1.2.  Phase 2. Sources to fold in: `README.md` (script table, superseded by `docs/SCRIPTS.md`), `MOD_SUMMARY.md` (player-facing intro — keep, but fix the 1128/1139 ambiguity per notes row 12), `docs/one_off_docs.md`, `docs/adding_projects.md` (already folded into `docs/MODULES.md` Part 4), `docs/ai_guidelines.md` (describes a `docs/generate_projects_outline.py` that lives at `scripts/tools/generate_outline.py`), `docs/log_errors.txt` (17KB of runtime errors), and `Mods/ModInfo.json`'s TODO payload (item #14). Folded: the field breakdown now sits in `docs/MODULES.md` as a project field reference, the `balance_prereqs`/`generate_content` recipes and the outline-generator description in `docs/SCRIPTS.md`. Deleted: `adding_projects.md`, `ai_guidelines.md`, `one_off_docs.md`, `log_errors.txt`. |
| 20 | Implement the 12 missile variants from the old ModInfo list | deferred to v3 (new content) | From the migrated payload (notes row 16). `MicroMissile_LightningMRK1..3`, `Swarmer_ThunderheadMRK1..3`, `Armored_BearMRK1..3`, `Hammerhead_ShadowMRK1..3` (the last three "pure kinetic"). The mod ships exactly one missile, `MicroMissileBayMRK1`, so this is unstarted work, not a checkbox. **Target: after the Phase A review** — new equipment is additive and does not change any existing project's availability. |
| 21 | Add MRK 1-3 variants for the three ETC guns | deferred to v3 (new content) | From the migrated payload. The base guns exist (`25mmAutocannon_LightRapid`, `155mmAutocannon_ETC`, `18mmMinigun_ETC`); the MRK tiers do not. **Target: after the Phase A review** — same reasoning as #20: additive equipment, no existing content moves. |
| 22 | Two open `THINGS_TO_CHANGE` asks from the old ModInfo payload | deferred to v3 (new content) | (a) "Migrate several projects into their own Tech Trees" — needs a decision on *which* projects, and it re-shuffles the tree that existing players are already researching, so the user has ruled it **v2+ (not v2.0.0)**. (b) "Check how -% time for investigate Mission Control works from tech Alien Computers (-25%)" — an in-game probe, exactly the kind of engine fact that belongs in `docs/notes.md` once measured; can be done whenever the game is open, independent of the release. |
| 23 | Add the DLC scenario namespaces to the harness | done | v1.4.0. Notes row 18: DarkSkies overlays 30+16 projects and 3+1 techs that exist nowhere in `StreamingAssets`, under `DLC_Content/<dlc>/<scenario>_Scenario/Templates`. The harness now discovers them (`dlc_template_dirs`, `dlc_names`) and asserts the mod's own prereqs never resolve *only* there — a DLC-only prereq is invisible to every player without the DLC, so the mod must stay vanilla-playable. Skips cleanly when no DLC is installed. Reaching the DLC at all needed `.resolve()` on the `Game-ModsDir` symlink (notes row 29). |
| 26 | Unexplained workshop files in the mod dir | done | v1.5.0. `WorkshopItemInfo.xml` and `ItemData.txt` exist only in the installed copy and are excluded from the sync, because they are Steam Workshop metadata that rsync `--delete` used to remove (notes row 22, executable as `test_sync_apply_preserves_workshop_metadata`). The second PNG is explained too: `assets/longwar.png` is the original at 2816x1536 / 8.7 MB, which exceeds what Steam accepts for a preview, so `Mods/longwar.png` is the same picture at 845x461 / 710 KB. The shipped copy is now tracked in git for the first time -- before this the mod synced an image that a fresh clone would not have had. |
| 25 | Stop overriding core content | done | **(a) the engine merges** (notes row 24), so partial overrides were always safe. **(b) DONE in v1.3.0:** all remaining overrides converted to partial form — 17 across four template files down to 14 across two (11 drive projects, 3 hab modules). The dead `Effect_ImprovedSpaceCombatDamageControl5` override and its localization line were removed, and `TIRegionTemplate.json` was deleted (two forgotten test overrides). The harness now validates the *merged* view (notes row 26), and the allowlist plus `PERMITTED_OVERRIDE_FIELDS` keep the inventory from growing or from carrying fields an override does not change. **Accepted as deliberate:** these 14 overrides still shadow base content, but each now states only the field it changes, so a base patch reaches every field we do not touch; no non-shadowing mechanism exists in the engine. |
| 24 | Replace pasted error logs with a live Player.log reader | done | v1.7.0. `scripts/analysis/game_log.py` reads the live log through the `GameLog.log` symlink (falling back to the Proton `Player.log` path, and `--path` for anything else) and never writes. It reports what the game actually loaded from the mod, which templates it merged, its error lines with context, and the engine's own `bad mod templates` verdict. Notes row 34 records what the log turned out to contain — including per-file confirmation of merge semantics and a stale-log warning when the log predates a change to `Mods/`. |
| 27 | Delete the 30 stale remote branches on `origin` | done | Done by the user on GitHub; verified from here with `git ls-remote --heads`: `origin` now carries exactly one branch, `main`. The blocker recorded on this row was environmental, not political — no ssh key or agent in the sandbox — and it is resolved by using HTTPS, which the repo remote now points at (`git remote set-url origin https://...`). `git push --dry-run` confirms authenticated write access. Notes row 36; rule in `AGENTS.md`. |

| 29 | **Build the graph layer** (merged mod+base, depth, unlocks incl. `requiredProjectName`, cost-to-reach, peers) | done | v2.1.0. `scripts/analysis/graph.py` (`tiv graph --stats|--node NAME [--peers] [--json]`), shared by Phase A and Phase B, with 8 tests. Also parses the six base-game templates that are not strict JSON (notes row 40). On the real data: 2052 merged nodes (888 base + 1164 mod), base max depth 14, mod spread 1-22, 0 unresolved prereqs, 1356 hardware links to 518 projects. | Phase A1 of `docs/CONTENT_PLAN.md`, and the prerequisite for everything else. Measured need: mod-only graph collapses 968 of 1164 nodes to depth 1, so "tier" is invisible without the base game merged in; and 192 unlock links live in 13 non-project templates behind `requiredProjectName`, not in `prereqs`. Guard: golden rule 1 (four-part namespace). |
| 30 | **Regenerate all display names, summaries and descriptions** for every player-visible entry (1,137 projects, 25 techs, 219 hardware; effects validated, not rewritten) | **done (v2.55.0)** | **Tooling complete through v2.24.0**: `describe` (+`--repair`, `--rename`, `--hardware`, `--exclude`), `apply` (chain merge, snapshot, .en **and** JSON `friendlyName`/`description`), `review --recheck`, `reference` (table + `--where`), rules `N7`-`N9` and the hardware gate shape. **Running: bulk run `20261128T170334Z` (1,044 entries, ~13 h, resumable; `describe --status`)**; then its repair pass, then `describe --hardware --all` (219), then that repair, then `tiv reference --out reviews/reference.tsv` for the final grep sweep, then one `apply` of the whole chain. Effects: 112 of 115 are `{N}` tooltip lines and stay as they are; 3 with stray prose get fixed by hand. Known residue to eyeball in the table: 3 `Tier`-named and 3 tech/project name pairs (legitimate), plus odd keeps. |
| 31 | **One-shot `dataName` migration** for the 1,162 mod entries (1,137 projects, 25 techs) | **done v2.60.0** — 1,042 moved, 109 already agreed, 11 overrides kept | `tiv rename-datanames --write`: 4,368 replacements over 13 files (1,126 project + 25 tech `dataName`s, 192 `prereqs`, 207 `requiredProjectName`, 3,478 `.en` keys), and it verifies itself by re-planning to zero moves. `tiv validate` 0 issues, `tiv loc` 0 orphans, `tiv audit` unchanged (34 families / 1,044 grants / 62 flags), 159 tests green. The three defect entries that blocked it were name collisions, all of them v2.50.0 decisions a bad apply had reverted — repaired in v2.58.0. **Saved games do not survive this.** | Phase A5, after the names are final. Renaming `prereqs`, `requiredProjectName` in 13 templates and every `.en` key; the 11 base overrides must either gain an explicit `displayName` or be recorded as inherited. **v2.49.0:** `tiv rename-datanames` builds the map (1,153 entries, 250 `prereqs`, 207 `requiredProjectName`, ~3,400 loc keys), skips the 11 overrides with a printed reason and **refuses rather than guesses** on collisions. Three are outstanding and are content defects, not tooling: (i) `Project_AquaGenesis`/`Project_Aqua_Genesis` and (ii) `Project_XenoCognition`/`Project_Xeno_Cognition` each fold to one display name — ladder pairs that never got marks, so the fix is a ladder naming pass; (iii) `Project_PointDefenseArray_T0` (`Point Defense Array`, 100 cost, **no effects**, and a name the base game owns) needs a decision: delete or rename. **Breaks every existing save** — user accepted this as a one-time v2 cost; it ships as its own version with release notes. Rename map committed as the audit trail. |
| 32 | **Peer-level balance audit** (`tiv audit`) | **effect half done (v2.57.0)**, hardware half still the four `analyze-*` reports | Phase B. Tier is emergent, so use merged-graph depth + cost-to-reach; compare only inside an effect's context family (24 exist), multiplicative as % delta, additive as points; flag `<p10`/`>p90` against peers at depth ±1 and cost band ±50%. **v2.57.0:** `tiv audit` judges every grant against the projects a player could pick instead (same effect context, `cost_to_reach` within ±50%), flagging below p10 or above p90; 34 families, 1,044 grants, 62 flagged, the four weapon families at 0 (which agrees with the v2.46.0 banding). Report only by the user's decision — nothing written, exit 0 — with `data/audit-baseline.json` marking new flags `NEW`, and `--json` for a script. **Still open:** the four hardware analysers (`analyze-weapon/powerplant/radiator/heatsink`) are separate reports over templates rather than effects; folding them in would mean one report over both vocabulary, which is worth doing when v3 content work starts (#39) and not before. |
| 33 | Decide whether the mod's own `.en` should carry explicit `displayName` for the 11 inherited overrides | **closed v2.49.0 — not needed** | Raised by #31: those 11 inherit their name from the base game, so a rename can silently desync them. **Answer:** an override's `dataName` *is* its override key, so the migration must skip it — and a skipped entry keeps inheriting the base display name, which is correct. `tiv rename-datanames` prints the 11 and the reason. |
| 28 | Reconcile `friendlyName` with the in-game `displayName` | closed (a), (b) open | 81 of 1139 mod projects name themselves differently in JSON and in game (notes row 38), which is why searching the research list for the name in the data fails. Nothing is broken for players — the game only shows `displayName` — so this is a maintainability and navigation problem, with two decisions: (a) whether `friendlyName` should mirror `displayName` and be generated from it, or be dropped; (b) whether the substantive mismatches (`Project_25mmAutocannon` says "Light Rapid Autocannon" in JSON and "Light Rapid ETC Autocannon" in game) are stale names or wrong display names. **Resolved (a) in v2.47.0, and the count was a symptom:** 217 entries did not merely disagree, they carried the *neighbouring* entry's name — `json_blocks` opened a block at its `dataName`, so an entry whose `friendlyName` sat above that line handed the field to the entry above. The span now opens at the brace, the 217 were re-applied (the `.en` files are byte-identical: no player-visible text moved), and `test_friendly_name_matches_the_shipped_display_name` holds all 1,369 entries to `friendlyName == displayName` (notes row 86). What remains is (b): the substantive mismatches of *intent*, e.g. `Project_25mmAutocannon` reading "Light Rapid Autocannon" against the game's "Light Rapid ETC Autocannon" — stale names or wrong display names, and a v2+ naming decision. |

| 36 | **45 display names read as a stat, not as a thing** | **narrow half RESOLVED v2.52.0** (`N12`); the rest is a written judgement, not a rule | Found while building the #31 map: a display name that is a phrase rather than an identity also makes a poor `dataName`. The clearest are names taken from the effect a project grants — `Project_Advanced_Armament_Technology` shows "Shipboard Magnetic Damage", `Project_Celestial_Forge` shows "Ship Laser Damage", `Project_Orbital_Drill_Array` shows "Particle Laser Damage" — which is the same defect the five mis-assigned projects had in v2.44.0, seen from the other side. Others are legitimate project-sounding phrases ("Asteroid Yield", "Administrative Efficiency"), so this needs a rule rather than a regex: what does a project *called* after its bonus look like? Also in the scan: a tech whose `dataName` and text disagree — `AdvancedBaseDefenseSystems` displays "Certified 'Gigantuan' Siege Optics" (a quoted nickname of exactly the kind `N11` retired). The migration would bake all of these into `dataName`s, so it should be settled before #31 runs, or accepted knowingly. **Resolution (v2.52.0):** the mechanical half is rule `N12` — a name may not be the label of an effect the entry grants — which flags exactly 7 entries (they are re-drafted, not renamed by hand). The other 38 are *not* defects: "Asteroid Yield", "Aristocratic Yield", "Administrative Efficiency" name a programme and read fine in a research list. `docs/STYLE.md` now states the line — a name may describe an outcome, it may not be the name of the number — so the judgement is written down instead of living in taste. The one text/identity mismatch (`AdvancedBaseDefenseSystems`) is backlog #38. |

| 37 | **T4/T5 defense stations and the laser only they can carry** | open — v3 (new content) | The intent from before v2: planetary defense stations strong enough to hold a system, with a laser too large for any ship. Two attempts were deleted in v2.51.0 after failing in game — `2048cmBaseVioletLaserCannon` (500 MJ, 9.5M tons, station mount `T3BaseDefense`) and `4096cmBaseVioletLaserCannon` (1,000 MJ, 14.5M tons, *ship* mount `FourHull`), each with an unlock-only project (9,000 and 32,000 research, no effects). **What failed:** mass at 9.5-14.5M tons did not stop the AI fitting them to hulls, and the larger one was fittable to a ship mount by declaration. **What the T0 array taught:** the mount field is the lever that works, verified in game with `T3BaseDefense`. **Needed in v3:** the T4/T5 station modules themselves (working names considered: Fortress, Citadel), a station-only mount path that has been checked in game for each station tier, and a rule for how the design AI treats a module it cannot use rather than relying on weight |
| 38 | **A quoted nickname in a name, and one tech whose text is not its `dataName`** | open — small, needs a naming decision | Found while measuring #36 and #31. `AdvancedBaseDefenseSystems` (tech, 15,000 research, no effects) displays "Certified 'Gigantuan' Siege Optics" with a summary about siege optics: the `dataName` says base defense systems, the text says a station's main gun. `N11` retired "Maelstrom" as a nickname but the rule is written as a word list, not as "a name may not carry a quoted nickname", which is why this one survived. Two options: extend `N11` to quoted nicknames generally and re-draft the entry, or treat it as a one-off rename. |

| 39 | **Generate a content *family* from a spec** (the v3 shape of "add 12 missiles across depths 3/5/8/10") | open — v3 | Today the pipeline drafts **one entry from its own facts**: `bundle` feeds it, the style gate judges it, `apply` writes it. What is missing for "add N variants across a spectrum" is not the model, it is the **spec** and a **budget**. Phasing, cheapest first: **(1) `tiv budget`** — turn #32's audit into a query: given an effect context, a depth and a reach band, return peer cost percentiles and the allowed effect deltas (the rung ladders already exist per family, v2.46.0). **(2) `tiv plan-family`** — build the spec for N entries (family, depths, cost per tier, effect rung per tier, parent tech, what each unlocks) and validate the *set* against peers before any text is written; output is a reviewable JSON, no LLM. **(3) `describe --spec`** — draft text from an accepted spec, one call per entry, with the set's names reserved up front (reuse `migrate_datanames.slug` and `--avoid`/`--taken-from`). **(4) `tiv scaffold`** — write the JSON entries (project, tech, hardware, loc) from the spec, then the normal validate/gate/apply path. Gates that must exist before (4) ships: a **set-level check** (the per-entry gate cannot see that four entries are a ladder whose costs must double each rung, and a weapon family's stack is multiplicative — v2.46.0 measured what happens when the rungs are assigned without a budget), and the hardware side must set **mounts**, not mass, or the 4096 cm cannon happens again (#37). Pilot: #20, the 12 missile variants. Risk to the existing system is low if this stays *additive* — spec in, drafts out, same gate, same apply — and high if it starts writing JSON before (2) is a hard gate. |

| 42 | **`.generate_cache.json` holds pre-v2 drafts and cannot be re-keyed** | open — decide when content generation resumes (v3) | `scripts/content/.generate_cache.json` (60 KB, tracked) caches whole content specs: project/tech dicts with `dataName` and `prereqs` inside, plus the `loc_project` strings they generated. Everything in it predates the v2 text pass, so its names are old *and* its prose was replaced wholesale — re-keying it would preserve drafts nobody wants. Two clean options when `generate_content.py` next runs: delete it and start the cache empty (the records are cheap to regenerate), or add a `_schema` version and have the script drop a cache from an older schema instead of trusting it. The second is the one that stops this recurring after every future rename. `.balance_cache.json` needed the same question and was re-keyed instead (v2.61.0, notes row 100) because its entries are scores, not drafts. |
| 43 | **A description cannot be checked for voice, and a family cannot be checked for cohesion** | open — v3 | From the author's playtest: the Jitter Stream family (Mk1/2/3) reads as three unrelated weapons. Three distinct defects, none of them gated — the D-rules are structural only (D1 presence, D2 length, D3 paragraphs, D4 empty, D5 markup): **(a)** a description opens by naming the entry — "The Jitter Stream Battery **II** is…"; **(b)** it defines the entry by its sibling — "an **upgraded version of the original**" — so its meaning depends on a neighbour; **(c)** voice and register drift — Mk3 switches to first person and sells ("unparalleled damage output", "must-have asset", "secure victory"). Plus hardware-sheet vocabulary in prose: 21 entries say `mount`/`hull`/`magazine`/`cm`/`MJ` ("suited to defensive and attack roles on four-hull mounts"). Plan, in order: measure each pattern against the base game before writing a rule (repo habit); add **D6** name-as-subject, **D7** hardware vocabulary, **D8** sales register; then draft a whole family in one call with every sibling's facts in the bundle, which is the actual cause of (b) and (c). `tiv style` already has the base-game bands to measure against. |
| 44 | **Some prereqs are picks by price, not by meaning** | **done: v3.1.0 measured it, v3.2.0 fixed 73, v3.3.0 built the table, v3.4.0 applied the 24 picks** | From the author's playtest: "Citizen's Ascent" (+10% welfare) hangs off a single prereq — `PebbleDrive`, a base-game drive tech — and a player reads that as nonsense: the old generator chose a neighbour by cost. `tiv prereq-fit` (v3.1.0) measures it instead: **419 of 1,007** mod programmes have a *part* as a prerequisite, 380 of them parts-only, 106 where the gate costs more than the programme, against **4 of 263 (2%)** in the base game. `tiv retarget-prereqs` (v3.2.0, **option A**) re-pointed the **73** a shared subject can choose (same-subject candidate, every substantive word of the grant, no foreign contrast word, one gate, no planned cycle): part-gated **419 -> 346**, parts-only **380 -> 321**, deep **106 -> 33**. **Left open:** 22 rows with no same-subject candidate (named in the v3.2.0 changelog; `Cascade Extraction: Volatiles Mk1` is skipped because its only match is a mutual one) and 11 weapon-damage rows that are *priced by their reach* — moving those re-tiers the v2.46.0 damage ladder, so they are a balance decision (notes row 105). **v3.3.0 changed the shape of the remaining work:** the 22 were never short of candidates, they were short of a rule that reads the *effect class* rather than the name — `tiv prereq-fit --deep --candidates` now prints, per row, the same-class programmes that are cheaper to reach (30 of 33 have one, 32 at coarse width, `Project_StarsBounty` has nothing). **User decision 2026-11-30: the table, and the user picks each parent** — no model in this loop; #43 stays where it belongs (voice and family drafting), not as a parent-finder. The 11 reach-priced rows go the same way, and the user accepted the consequence: re-point them, then re-run `analyze-weapon-depth --write` in the same release so the ladder re-bands to the new reach and each family's stack is held. Next release therefore needs a `--map` input on `retarget-prereqs` (apply a named parent per row through the existing single-gate and planned-cycle guards), and the write is one commit with the re-band and a re-recorded audit baseline. **Closed in v3.4.0:** `tiv retarget-prereqs --map FILE` applies a parent a
human chose — `data/prereq-parents.txt` holds the 24 picks from the table and
is the audit trail — through the same single-gate and planned-cycle guards,
and reports each row's walk before and after. 24 of the 33 were re-pointed;
9 keep the part gate they have (*Symbiotic Shielding*, *Cascade Extraction:
Volatiles Mk1*, *Bureaucratic Focus*, *Heuristic Metals/Noble Metals
Optimization Mk1*, *Regional Command Structure*, *Nexus Dividend*, *Civic
Enhancement*, *Star's Bounty*) — the table offered candidates for 8 of them
and none read as a better parent than the gate they have, which is a decision
rather than an omission. Part-gated **346 → 322**, parts-only **321 →
297**, deep **33 → 9** — against 4 of 263 (2%) in the base game. The 11
reach-priced rows went in and `analyze-weapon-depth --write` re-banded the
four damage families in the same release; the audit baseline came back
byte-identical (notes rows 109-110). What is left of #44 is content, not
topology: *Star's Bounty* needs a parent that does not exist yet, which is
#39's spec-driven family work. |
| 45 | **23 numbered families break the promise their rung number makes** | open — v3 (display names only, save-safe) | `tiv rungs` (v2.63.0) finds them; `data/rungs-baseline.json` ratchets the count. Three shapes to fix, in this order: **(1) the split families** — `Cascade Extraction Metals` vs `Cascade Extraction: Metals` and `noble metal(s) cascade extraction` (two word orders) are one ladder each under two spellings; pick one spelling per family and the holes close by themselves. **(2) the invented rungs** — seven entries numbered Mk9/Mk10 with no earlier rungs: drop the number (they are single projects, not ladders) or renumber to 1 and grow the family later. **(3) the truncated stems** — `Cohesion Matr`, `Subjugation Matr`, `Synergy Matr`, `Xenological Control Matr`, `Prosperity Inde`, `Metalflu`: six names cut mid-word by an old generator pass, all of them in (2), so the same edit fixes both. Only display names change, so `dataName`s stay as they are (frozen, v2.62.0) and the two diverge — accepted. |
| 46 | **The two script indexes each cover what the other does not** | open — housekeeping (the `MODULES.md` half is closed and gated, v3.2.2) | `AGENTS.md` points at `docs/MODULES.md` "before touching a script" and at `docs/SCRIPTS.md` for the writes classification, but neither is complete: 15 modules added since v2.x had no `MODULES.md` row (now fixed, and `test_every_script_is_named_in_the_module_doc` fails if one goes missing again), while `docs/SCRIPTS.md` still misses 27 tracked scripts — the newer analysis tools, `describe.py`, `job.py`, `apply_drafts.py`, `migrate_datanames.py` and the `balance_checker/` package. Finish it the same way: fill the rows, then extend the test to require both docs name every tracked script. |
| 41 | **Fix the 64 grants the peer-level audit flags** | open — v3 (balance, user 2026-11-29: "even though it really are bugs, they're small enough that we can put them under balancing") | `tiv audit` at v2.57.0/v2.60.0: 34 families, 1,044 grants, 62 outside their peers' p10..p90 band, and none of them a weapon. Where they sit: `ControlPointMaintenance` 11 of 122 (a −40 pt grant where peers pay −20, and a −10 where peers pay −40: same price, very different upkeep), `MiningVolatilesBonus` 10 of 36, `MiningWaterBonus` 9 of 38, `MiningMetalsBonus` 8 of 43, `MiningFissilesBonus` 6 of 31 — the additive, quantised families that never got the attention the weapon side did. Method: `tiv audit --json` for the list, fix a family at a time, then re-run and keep the count going down. `data/audit-baseline.json` marks anything that moves without a decision as `NEW`; it was re-recorded in v3.2.0 at **64** flags (62 at v3.1.0; the 73 re-pointed gates moved reach bands and churned the list — 13 in, 11 out, notes row 106), so 64 is today's number to bring down. Do this *after* the v3 content work, or the new families will add flags to the same report. |
| 40 | **The rename queue leaves three entries pending** | **RESOLVED v2.56.0** — `--only` shaped the queue but not the manifest | `reviews/20261129T192949Z` queued ten names and processed seven: `Project_280mmAutocannon_LIPC`, `Project_CP_Maintenance_Mastery` and `Project_Galactic_CP_Efficiency` are still `pending` although `--limit 12` covered them, and the run exited 0. Either the queue stops after the entries it was asked for (`--only` names outside `rename_candidates`?) or the loop has an off-by-one; the same shape as #34's "refused drafts are never retried". Resume with `--run reviews/20261129T192949Z` once the cause is known, and check whether `--only` is honoured at all on the rename path. **Cause:** `--rename` created the run from every candidate and filtered `--only` at run time, so the manifest listed ten and seven were processed; the filter now runs before `create_run`, with a test. The three names still fail `N5` (abbreviations the game does not use) and can be re-drafted whenever that naming decision is taken. The old run keeps them pending as a fossil of the bug, which is why the row is closed rather than the run repaired. |

Item lifecycle:
- A NEW task starts as the next numbered row, status `open`. The user can
  also file one mid-session ("add to backlog: ...").
- Working on it -> status `wip` in your first session on it.
- Done and verified -> status `done`, keep the row (the number is never
  reused; history lives in CHANGELOG.md, this file only tracks open and
  recent work).
- Abandoned or rejected -> status `dropped` + one line saying why —
  rejected ideas recorded here stop getting re-proposed every session.
| 34 | **RESOLVED v2.55.0 — 312 to 0.** Reword the 305 descriptions that open with a cliché ("We refine the …", "We have spent …", "The work is …", "We have tuned …", "We are not …", "The work builds …") | parked (user, 2026-11-29) | Measured after Phase A: 305 of 1,011 descriptions open with one of six phrases; the base game does this 0 times in 60. The fix already exists and is opt-in: `describe --repair --deslop` (threshold 20) re-drafts them, ~5-6h of endpoint time. Deliberately NOT a gate rule: as a rule it would refuse about a quarter of any batch and cost more than the problem. Parked by the user rather than dropped |
| 35 | **Magnetic-damage bonuses ignore research cost** | open — needs a banding decision | Measured with `scripts/analysis/analyze_all_effects.py` + a cost join over `Mods/TIProjectTemplate.json`: the `ShipMagDamage` context has **30 grants stacking to ×220.77** (missiles ×40.3, lasers ×40.1, particle ×39.3 for comparison). The mod already ships a deliberate ladder — `Effect_ShipMagDamage` 1.1, `…3` 1.03, `…5` 1.05, `…_lvl1` 1.125, `_lvl2` 1.2375, `_lvl3` 1.35, `_lvl4` 1.5, `_lvl5` 1.75, `_lvl6` 2.0 — and `Project_ShipMagDamage_lvl1..lvl5` walk it in cost order (5k, 10k, 20k, 30k, 45k). The defect is the other **18 projects granting the flat +10% regardless of cost**: `Project_Armored_Void` 660, `Project_Advanced_Armament_Technology` 11,199, `Project_Hull_Reinforcement` 19,866, up to `Project_Laser_Cutting_Cannons` 26,313. The user's rule: a lower research cost must grant less %. Proposed banding for the 22 non-ladder grants — <1,000 → 3% (`ShipMagDamage3`), <3,000 → 5% (`ShipMagDamage5`), ≥3,000 → 10% (`ShipMagDamage`) — but the ladder itself accounts for most of the stack (three ×1.35, two ×1.5, two ×1.75, one ×2), so an honest audit has to ask whether multiplicative stacking across 30 sources is the design at all. **Resolved for magnetic (v2.42.0, user decision):** the 30 grants are now cost-sorted — the 19 cheapest give +10% (`Effect_ShipMagDamage`), the 11 dearest +20% (new `Effect_ShipMagDamage20`, since the shipped ladder had no 1.2 step) — for a stack of **×45.44** against missiles ×40.28, particle ×39.29 and lasers ×40.08. The ladder was NOT flattened: it reached ×34.97 by itself, i.e. already at family level, so the 21 flat grants were the whole excess. **Left open:** (a) five grants are thematically wrong and still give magnetic damage (`Project_Laser_Cutting_Cannons` 26,313, `Project_Plasma_Pulse_Turrets` 647, `Project_Ion_Pulse_Weaponry` 2,696, `Project_Focused_Lance` 416, `Project_Galactic_Triage_Beacon` 2,761); (b) eight mod effects are now unused (`Effect_ShipMagDamage3`, `…5`, `_lvl1`…`_lvl6`) and can be retired; (c) **DEFERRED TO v3** (user decision 2026-11-29): every family now reaches +91% at the deep end against the base game's own +10% ceiling. The design intent, recorded so it is not re-litigated: this mod is a *research-triage* game — ~1,100 entries on top of the base game's ~750 means there is deliberately not time to research everything, the AI races the player for the same tree, and a player who wants extreme magnetic weapons pays for it by skipping drives, armour or economy. The user's verdict is that the *ceiling* is probably too high, so v3 lowers it with #32's peer comparison in hand; what v2 did was remove the wild power spike, which is a bug fix rather than a balance act. Megafauna (×646) is out of scope by statement (tanks vs aliens on Earth only); (d) **RESOLVED v2.45.0** `tiv analyze-weapon-depth` sorts every family's grants by `cost_to_reach` and hands out that family's own rungs in that order — total unchanged, 33 projects moved, magnetic a no-op (proof the rule reproduces the v2.43.0 hand banding). The inversion paragraph kept for the record: **the other three families still had the when-is-it-earned inversion** — banded on `cost_to_reach`, `Project_Advanced_Convoy_Missiles` grants +20% at 6,819 while `Project_Kinetic_Cascade` grants +10% at depth 11; magnetic was fixed first (v2.43.0) and their totals now sit at particle ×45.48, lasers ×44.08, missiles ×40.28 against magnetic ×47.77, so the same reach-banding pass is all that is left; (e) eight mod effects were already unused before v2.44.0 and were left alone deliberately — `Effect_ShipLaserDamage3/5/15`, `Effect_ParticleLaserDamage15`, `Effect_ShipConvMissileDamage15`, `Effect_ImprovedSpaceCombatDamageControl3`, `Effect_SpaceMineExtra10`, `Effect_WelfarePriorityBonus02` — the 3/5/15% variants are exactly the ingredients the banding pass for (d) will need. (f) **RESOLVED v2.46.0** **the ordering is fixed, the curve is flat** — a family's rung set is top-heavy (19 of 22 laser grants are +20%, 12 of 29 missile grants), so after (d) the top rung is reached early and held: lasers stop rising at 14.7k of reach and still give +20% at 408k. Measured options, all monotone, all changing totals: uniform absolute bands 25k/150k/350k on rungs 5/10/20/50 leave missiles ×15.30 (-62%), lasers ×7.26 (-84%), particle ×12.86 (-72%) and magnetic unchanged; percentile bands 40/70/90 on the same rungs give missiles ×38.79 (-4%), particle ×38.79 (-15%), lasers ×19.23 (-56%), magnetic ×26.66 (-44%); a shared ladder of 5/10/15/25/40 on cuts 25/50/75/90 gives missiles ×51.31 (+27%), particle ×51.31 (+13%), lasers ×23.26 (-47%), magnetic ×30.90 (-35%). Every steep curve costs the three shallow families 45-85% of their stack, because their rung sets carry power that only a high rung can replace — so this needs a decision on the mod's power level, not a fix. **The decision (user, v2.46.0): keep the totals, add endgame rungs.** `tiv analyze-weapon-depth` now cuts `cost_to_reach` at 10k/50k/150k/300k, doubles the bonus per band, and fits the multiplier per family to hold the stack: missiles ×40.79 (+1.3%), lasers ×44.05 (-0.1%), particle ×45.25 (-0.5%), magnetic ×48.25 (+1.0%), with 18 rungs created and 15 retired. (e) is closed by the same pass: the mod ships no unused weapon-damage rung, so the 3/5/15% ingredients that were being kept for this work are gone with their localization lines. (c) remains the one open question: every family now reaches +91% at the deep end against the base game's own +10% ceiling, which is a deliberate power level or not — the user has not decided |

## Completed experiment — merge-vs-replace (item #25a)

2026-07-24 — **answered: the engine MERGES.** Branch
`test-override-semantics` (obsolete; never merge it) replaced the full
`Project_CavityDrive` override with the original broken shape plus a
`researchCost: 4242` marker. In game the project showed **Cost 4242** with
the **base prereq and base category intact** — fields the probe never
supplied. Write-up in `docs/notes.md` rows 24-25.

What this settles, and what it does not:

- The 11 partial overrides were never harming the game; the "always
  reachable" intent genuinely worked.
- **Not settled:** full-object (v1.1.3) versus partial form for those 11.
  Evidence now favours partial — see item #25(b)(i).
- The probe is reverted and the game install re-synced and verified
  (Cost back to 750, 1139 entries, Workshop metadata intact).

## Handovers (append newest at the end of this section)

2026-07-24 — session on item #1 (Phase 0, template adoption):
- Baseline: annotated tag `v1.0.0` placed on old `main` HEAD `b719afe`.
  Work done on branch `chore-adopt-agents-template`.
- Copied the template in: `AGENTS.md` (rewritten for this project),
  `BACKLOG.md`, `personal/AGENTS.md`, `docs/notes.md`,
  `docs/MODULES.md`, `docs/history/CHANGELOG.md`, `tools/check_structure.sh`,
  `tools/backup_data.sh`, `tools/hooks/pre-commit`, `tests/AGENTS.md`.
  The template clone itself was moved out of the repo to
  `/home/martin/src/games/agents-template-reference/` (its git history is
  preserved there; origin is `MartinUnity/agents-template`).
- The old `AGENTS.md` was **not** trustworthy and has been replaced: it
  claimed `pip install -e .` when no packaging file exists, and listed
  `flake8`/`pytest` commands that were not installed.
- New files beyond the template: `VERSION`, `.flake8`,
  `requirements-dev.txt`, `pyproject.toml` (pytest/black/isort),
  `tools/lint.sh` + `tools/lint_baseline.txt`, `docs/SCRIPTS.md`,
  `tests/conftest.py`, `tests/test_mod_integrity.py`.
- Verified by probe, recorded as notes rows 1-12: project count, the
  four-part prereq namespace, that `{N}` placeholders live only in
  `TIEffectTemplate.en`, the 11 skeleton projects, the flat `.en` key
  format, `ModInfo.Version`, the live LLM endpoint's shape, and the
  row-by-row key frequencies behind the "1,128" ambiguity.
- Verified by execution, output read:
  - `tools/check_structure.sh` → `check_structure: ok`; `--tag` mode
    correctly FAILS while the newest tag is still `v1.0.0`.
  - The gate was mutation-tested: desyncing `ModInfo.json` and desyncing
    `VERSION` each produced the expected `FAIL` and exit 1.
  - `python3 -m pytest` → **11 passed, 2 xfailed**. Mutation-tested by
    injecting a bogus prereq and a null `techCategory`: **4 tests
    failed**, as intended; restored to green.
  - `tools/lint.sh` → `ok (1358 violations, at baseline)`; adding a
    deliberately bad file produced `FAIL ... (+2)`, and `--strict`
    caught 7 violations in the new `tests/` file. After fixing those and
    ignoring `E203` (black's slice style), the baseline was lowered to
    **1353** — most of it `E501` long lines in `extraction.py` and
    `show-data.py`.
- Findings that changed the plan: the harness found two genuine data
  bugs on its first run (items #16, #17). Neither was fixed, because
  both need content decisions — they are marked `xfail(strict=True)`.
- The local LLM endpoint was supplied mid-session and probed:
  `https://ai.skytech.dk`, OpenAI-compatible only, no key, model
  `qwen3.8-flash-next-iq3_s` (notes rows 9-11). `scripts/ai/` cannot
  talk to it at all — item #5.
- Next step: Phase 1, starting with item #9 (`scripts/utils/` is dead)
  and item #8 (`ai-worker/` → `scripts/ai/`), then item #10 (root
  declutter). Two decisions needed from the user first: item #4 (author
  or delete the 11 skeleton drives) and items #16/#17 (what the three
  effect-less projects should grant, and which duplicate description
  wins).

2026-07-24 — session on Phase 1 (items #8, #9, #10):
- Branch `refactor-repo-surface`, version `v1.1.1`. No mod content changed.
- `ai-worker/` merged into `scripts/ai/` and removed (item #8);
  `scripts/utils/` removed, it was stale bytecode only (item #9); root
  decluttered into `scripts/data/`, `data/`, `assets/` (item #10).
- Three path bugs found and fixed on the way, recorded as notes rows 13-14
  plus the dashboard-state one in the changelog. The `runner.py` one is
  the interesting one: three `..` instead of two meant the runner could
  never find its own config, and it stayed hidden because `worker.py` had
  the correct arithmetic and was the module actually used.
- Verified by execution, output read: `pytest` 11 passed / 2 xfailed;
  both AI modules imported and their resolved paths printed; every
  `config.py` constant checked against the filesystem; `cleanup_saves.py
  --help` clean; `extraction.py` imported (it has **no** argparse — running
  `--help` starts the watchdog and blocks, which is pre-existing
  behaviour, not a regression); streamlit served HTTP 200 from its new
  location on a scratch port, then stopped and the port confirmed free;
  `runme.sh status` clean; lint ratchet lowered 1353 -> 1349.
- Deliberately NOT done here: the full doc consolidation (Phase 2, item
  #18) — this session only corrected paths so no doc lies. `README.md`
  still carries the old hand-maintained script table that `docs/SCRIPTS.md`
  supersedes.
- Next step: Phase 2, item #18. Fold `docs/one_off_docs.md` and
  `docs/ai_guidelines.md` into `docs/SCRIPTS.md` / `docs/MODULES.md`,
  rewrite `README.md` around the new layout, decide what to do with the
  17KB `docs/log_errors.txt`, and move `Mods/ModInfo.json`'s TODO payload
  into this file (item #14). Still open for a decision from the user:
  items #4, #16 and #17.

2026-07-24 — session on Phase 2 (items #14, #18):
- Branch `refactor-repo-surface`, version `v1.1.2`. Four docs deleted,
  two rewritten, one stripped: `docs/{adding_projects,ai_guidelines,
  one_off_docs,log_errors}.md/txt` gone; their content folded into
  `docs/MODULES.md` (project field reference) and `docs/SCRIPTS.md`
  (recipes + outline generator). `README.md` rewritten as a developer
  front door. `Mods/ModInfo.json` reduced to Title/Description/Version/
  Author.
- **The user's `ModInfo` recollection was partly wrong and it mattered:**
  the guns and `DONE -` items check out, but all 12 `MISSILES_TO_ADD`
  variants are absent — the mod ships one missile. Migrated to items
  #20-21 instead of deleted (notes row 16).
- **`log_errors.txt` deletion was correct for a stronger reason than
  given:** the excerpt was from game v1.0.32; the live log is v1.0.65 with
  the DarkSkies DLC (notes row 17). `GameLog.log` symlinks to the live
  `Player.log`, so item #24 replaces it with a reader.
- Found and fixed two more `parents[1]` path bugs, including
  `scripts/mods/validate.py` — the validator `AGENTS.md` tells agents to
  run first, which was exiting 2 on a healthy repo. Audited every root
  arithmetic expression in the repo at once (notes row 15).
- Discovered the DLC ships per-scenario template overlays including
  projects and techs (notes row 18) — no current impact, item #23.
- Verified by execution, output read: `pytest` 11 passed / 2 xfailed;
  lint 1349 at baseline, `tests/` strict-clean; `validate.py` runs and
  reports only the known 11 skeletons; `generate_outline.py` writes
  604,793 bytes; `check_structure.sh --tag` passing.
- Next step: Phase 3 (items #11, #15) — retire the three overlapping
  localisation checkers, give `scripts/` one entry-point convention, and
  keep driving the 1349 lint violations down. Still open for your
  decisions: #4 (11 skeleton drives), #16 (3 effect-less projects),
  #17 (duplicate loc key), #19 (Mods/longwar.png, deferred by you).

2026-07-24 — session on items #4, #16, #17 (the three data questions):
- Version `v1.1.3`. All three closed, plus two validator fixes found on
  the way.
- **#4 was a real bug, not a design question.** The 11 were broken partial
  overrides of base-game projects (only the three unlock-chance fields
  kept, 100/100/100 vs base 0/10-100/20-100). Rebuilt from base
  definitions per the user's Option A, preserving the always-available
  intent. 56 base-game templates unlock through them (notes row 19).
  The user's read — "prereqs for much of the new content, added because
  they were missable in a playthrough" — is what the data shows.
- **#16 needed no decision**: the 3 projects unlock equipment by
  `requiredProjectName`, like 117 siblings; they were just missing
  `"effects": []`. **#17 was a no-op**: both copies of the duplicate key
  held identical text.
- **Found 17 overrides across four template files**, not just 11 projects
  (notes row 20). New item #25 covers both the unverified merge-vs-replace
  question and the user's request to stop overriding core content.
  A harness test now fails on any NEW override; the 17 are allowlisted.
- **`validate.py` was lying**: its default base-game path was
  `~/Games/TerraInvicta/templates`, which does not exist, so every
  game-aware check silently no-opped and it reported 1,777 false errors.
  Now `matched_game: 4`, 0 errors, exit 0 (notes row 21).
  `loc_audit.py` exempts base-derived dataNames from missing-localization.
- Correction: the v1.1.2 handover claimed every `validate.py` complaint
  traced to the 11 skeletons. That was wrong — I had filtered the output
  and the 1,777 deep errors were below the cut.
- Verified by execution, output read: `pytest` 17 passed (both `xfail`
  markers and both allowlists gone); the new guardrail mutation-tested by
  injecting a base effect as an override and confirming the failure names
  it; `validate.py` and `loc_audit.py` both exit 0; `check_structure.sh
  --tag` passing; lint 1349 with `tests/` strict-clean.
- Next step: Phase 3 (items #11, #15) — three overlapping localization
  checkers still exist (`validate.py`, `loc_audit.py`,
  `check_localization.py`), and `scripts/` still has no entry-point
  convention. Item #25 is the interesting design work when we get to it.

2026-07-24 — session on Phase 3 (items #11, #15):
- Version `v1.2.0`. `scripts/tiv.py` is the single entry point; four
  redundant entry-point files deleted; localization rules collapsed into
  `loc_audit.py`.
- **Design decision worth recording:** `tiv` dispatches by *subprocess*,
  not by import. That keeps each script the only source of truth for its
  own rules and avoids the import gymnastics that `balance_checker/`'s
  relative imports would otherwise force. Cost: one process per command,
  which is irrelevant at this scale.
- **A live hazard found by running the dry-run** (notes row 22):
  `sync_mods.sh` would have deleted `WorkshopItemInfo.xml` and
  `ItemData.txt` from the installed mod, taking the Workshop metadata with
  them. Both rsync calls had their own duplicated exclude list; now one
  shared `EXCLUDES` array. Deletions 2 -> 0. Provenance still unknown —
  item #26.
- **`balance_checker/` can only run as modules** (notes row 23): relative
  imports. That is why the three `check_*.py` shims existed at all, and
  why `tiv` uses `-m` + `syspath=` instead of file paths.
- Lint 1349 -> 1327 on zero-risk categories only. The 16 f-string fixes
  were `eval`-compared against the originals first, because one used
  escaped `{{braces}}` where dropping the `f` silently changes output.
  All 10 touched modules imported afterwards.
- **Deliberately not done:** the remaining ~1189 `E501` long lines. At 100
  columns 505 violations remain, so there is no cheap lever, and a `black`
  reformat is one unreviewable diff across nearly every file. If we want it
  gone, it needs its own version and a decision on the target width (the
  old AGENTS.md said 79; the code was written nearer 100).
- Verified by execution, output read: `pytest` 19 passed, including two new
  tests — a drift guard over the `tiv` command table (mutation-tested by
  pointing `validate` at a missing file) and a safety-net test asserting a
  bare `generate` exits 2 and leaves `TIProjectTemplate.json`
  byte-identical. `validate`, `loc`, `weapons` all exit 0 through `tiv`;
  `tiv sync` defaults to dry-run; `check_structure --tag` passing.
- Next step: Phase 4 (item #2) — deepen the harness beyond data integrity
  to cover `scripts/` behaviour, plus item #23 (DLC scenario namespaces).
  Item #25 (merge-vs-replace + retiring the 17 core overrides) is the
  biggest open design question and is worth its own session.

2026-07-24 — session on item #25(a), merge-vs-replace:
- Version `v1.2.1`. **Answered in game: the engine MERGES.** A partial
  override is filled in from the base entry, so the 11 drive overrides were
  working all along (notes rows 24-25).
- The probe was `Project_CavityDrive` reduced to the broken shape plus
  `researchCost: 4242`. In game it showed that cost *and* the base prereq
  and base category — fields the probe never supplied.
- Consequence worth flagging: because merging works, **partial is now the
  better form** for those 11. The v1.1.3 full objects pin base cost,
  prereqs and deltaUnlockChance, so a future game patch to those projects
  would be silently ignored. Reopened as item #25(b)(i) — not actioned,
  because it reverses a decision taken with less evidence.
- The playtest also confirmed the unlock chances fire: Advanced Cavity
  Drive displayed 100% where vanilla caps at 20%.
- Probe reverted and re-synced; installed Cost back to 750, 1139 entries,
  Workshop metadata intact. Branch `test-override-semantics` is obsolete
  and must never be merged.
- Verified: `pytest` 19 passed, lockstep green, installed copy inspected
  directly.
- Next: item #25(b) in full — (i) partial vs full for the 11, (ii) what to
  do about the hab/region/effect overrides. Then Phase 4 (harness depth +
  DLC namespaces).

2026-11-28 — session on item #25(b), partial overrides:
- Version `v1.3.0`. User's decision on the full-vs-partial question for the
  11 drive overrides: **all overrides partial**. Rationale in the changelog:
  a full override pins base `researchCost`/`prereqs`/`deltaUnlockChance`, so
  a future game patch to those projects would be silently ignored.
- Inventory 17 overrides / 4 files -> **14 overrides / 2 files**. Habs
  reduced to the fields they set; `Effect_ImprovedSpaceCombatDamageControl5`
  removed (byte-identical to base); `TIRegionTemplate.json` deleted after the
  user confirmed the Denmark/Greenland edits were forgotten tests.
- **Correction owed:** the v1.1.x report of "nulled" region aliases was
  wrong — the keys were *absent* and a `.get()` conflated missing with null.
  No alias bug ever existed.
- New finding (notes row 27): a localization key outlives its template
  entry. Removing the effect override left its `.en` line still overriding
  the base wording, with different text. Deleted; the loc file is 1:1 again.
- Harness: `merged_projects` fixture (base then mod `.update()`), completeness
  / category / prereq checks moved onto it, `effects` and `prereqs` checks
  base-exempt (480 base entries omit `effects`, 14 base roots have no
  `prereqs`). Merged-view project-only prereq false-alarm constant: 532.
- `scripts/mods/validate.py` also had to learn the rule: it demanded
  `friendlyName`/`AI_*` on every entry and so exited 1 once overrides went
  partial. Base-derived dataNames are now exempt; mod-authored entries are
  not (mutation-tested by appending a bare `{"dataName": ...}` — the errors
  came back, exit 1).
- Verified by execution, output read: `pytest` 20 passed, `lint --strict`
  clean on `tests/` with the ratchet lowered 1323 -> 1319, `tiv validate` and
  `tiv loc` exit 0 ("All templates match localization. Clean."), `tiv sync`
  dry run announced exactly one deletion before `--apply`, and the installed
  copy was inspected directly (partial `Project_CavityDrive`, workshop
  metadata intact).
- Next: Phase 4 — item #2 (harness depth beyond data integrity) and item #23
  (DLC scenario namespaces). Item #5 still blocks any use of the local model:
  `scripts/ai/` is Ollama-native and the endpoint is OpenAI-compatible only.

2026-11-28 — session on phase 4 (harness depth):
- Version `v1.4.0`. The harness now covers the tooling, not just the data:
  new `tests/test_scripts.py` (12 checks) plus item #23 (DLC namespaces) and
  item #12 marked done. 33 tests, 0 skipped, on this machine.
- **Found a live hazard on the way.** The first behavioural test ran every
  write command bare to prove it refuses; `cleanup-saves` writes the SAVE
  directory, was not covered by the old `Mods/`-only guard, and its
  no-argument mode is an infinite 5-minute archiver pointed at the real
  Proton save dir. It ran and hung the suite. No saves moved (0-byte logs;
  a later `--dry-run --once` reports 0 files). Fixed: the guard covers every
  write target, and `run_tiv` has a short timeout so a hang fails the suite.
- `sync_mods.sh` no longer hardcodes `$HOME/src/games/terra-invicta` -- it
  derives from its own location (the notes-row-13 bug class) and accepts
  `SYNC_SRC`/`SYNC_DEST`, which is how the sync tests exercise a real
  `rsync --delete` apply without touching the install.
- DLC fixture needed `.resolve()`: `Path.parents` on the `Game-ModsDir`
  symlink path walks the repo, so `DLC_Content` looked absent and the new
  test skipped on a machine that has DarkSkies (notes row 29).
- Every new assertion was mutation-tested: injecting a DarkSkies-only prereq,
  removing `validate.py`'s override exemption, and emptying `EXCLUDES` each
  turned exactly the intended test red.
- Verified by execution, output read: `pytest` 33 passed 0 skipped,
  `lint --strict` clean on `tests/` with the ratchet at 1319,
  `check_structure` green, `tiv validate`/`loc` exit 0.
- Next: phase 5 (item #5) — replace the Ollama-native client in `scripts/ai/`
  with an OpenAI-compatible one for `qwen3.8-flash-next-iq3_s`, parsing
  `content` and ignoring `reasoning_content` (notes rows 9-11).

2026-11-28 — session on phase 5 (LLM layer):
- Version `v1.5.0`. `scripts/ai/client.py` is now the one transport for model
  calls: OpenAI-compatible, `/v1/chat/completions`, endpoint and model
  resolved as argument > `TI_AI_BASE_URL`/`TI_AI_MODEL` > `llm-config.yml` >
  default. `llm-config.yml` had never been read by any code and named
  `gemma2:2b`; it is live config now and names the real model.
- The response rule is enforced and tested: `content` is the answer,
  `reasoning_content` is chain of thought, and an empty `content` raises
  instead of falling back (notes row 10).
- **The pipeline was never only transport-broken.** `python
  scripts/ai/worker.py` — exactly how `tiv ai` runs it — put `scripts/ai` on
  sys.path, so `import scripts.ai.helpers` failed and the relative-import
  fallback failed too. The script died on line 29 and never reached a model.
  Fixed with a repo-root bootstrap in all three entry points; the new
  `test_ai_entry_points_start` runs `--help` on each (notes row 31).
- Removed with the Ollama layer: `/api/generate`, `ollama run`, the
  `ollama list` probe, `--probe-wait`, `call_model_via_cli`,
  `call_model_via_http`, the unused `DEFAULT_CONFIG`/`PROMPTS_MD` constants,
  and `swarm.py`'s `qwen2.5-coder` model names (the endpoint serves one
  usable model). `--ollama-url`/`--brain-ollama-url`/`--worker-ollama-url`
  are now `--base-url`/`--brain-base-url`/`--worker-base-url`.
- Verified against the real server, not a mock: `/v1/models` still lists
  `qwen3.8-flash-next-iq3_s`; `tiv ai --dry-run --once` staged a
  schema-shaped candidate; the live smoke test passes under `TI_AI_LIVE=1`.
  `pytest` 47 passed 1 skipped (the live one, opt-in); `lint --strict` clean
  on `tests/`; `tiv validate`/`loc` exit 0.
- Also: `Mods/longwar.png` (the Steam-sized derivative, 845x461) is tracked
  now; `assets/longwar.png` is the 8.7 MB original it was scaled from.
- Next: mod content work, or item #7 (triage `scripts/one_off/`, ~5k lines)
  which is the last blocker before mutating scripts can be tested at all.

2026-11-28 — session on item #7 (triage `scripts/one_off/`):
- Version `v1.6.0`. `scripts/one_off/` is gone, replaced by three directories
  that say what they are: `scripts/analysis/` (read-only reports),
  `scripts/content/` (writes Mods/), `scripts/deprecated/` (finished, kept).
  Both hidden caches moved with their scripts and still resolve.
- Triage was by evidence, not by reputation: two read-only agents audited the
  7 reports and the 8 writers file by file (flags, paths, idempotency, what
  they write, what they would do to today's data). Result: 12 of 15 still
  useful, 5 dead for measured reasons (already applied, blind-append,
  destructive-on-rerun, zero remaining targets).
- **The real bug was paths, not logic.** Ten code sites used
  `/home/martin/Games/TerraInvicta/templates`, which does not exist. Three
  reports crashed every run; `ai/runner.py`, `content/generate_content.py` and
  `mods/scan_effects.py` degraded silently because their loaders return [] for
  a missing file -- the AI pipeline had been generating against an empty
  base-game name set. All repointed at `Game-ModsDir` (notes row 32).
- Follow-on bug: the three comparison reports priced only `Mods/` projects, so
  every base-game row showed cost 0. New `scripts/analysis/common.py` builds
  the merged base+mod cost table, and `researchCost: -1` (the game's "not
  researchable" sentinel) is no longer divided by.
- `balance_effects.py` repaired: `--dry-run`/`--apply` (bare run exits 2),
  timestamped backup, and a zero-change plan no longer rewrites 670 KB.
- `tiv` changes: 10 commands re-pointed, 3 retired
  (`research-costs`, `consolidate-mc-hl`, `consolidate-military`),
  `analyze-priority` added. New harness guards: no script may reference a dead
  home path; `scripts/deprecated/` must be referenced by nothing (mutation-
  tested both); every analysis command must exit 0.
- Verified: `pytest` 57 passed 1 skipped, `lint --strict` clean on `tests/`
  with the ratchet lowered 1306 -> 1298, `tiv validate`/`loc` exit 0,
  `check_structure` green.
- Next: mod content work, or item #13 (the 33 stale branches) / item #20-21
  (the 12 missile variants and gun MRK tiers that were never implemented).

2026-11-28 — session on the remaining open items (#3, #13, #24) and v2.0.0 scope:
- Version `v1.7.0`. Item #13 done: 34 stale local branches deleted, `main` and
  `refactor-repo-surface` kept. A full `git bundle` of every ref was written
  first -- `/home/martin/src/games/terra-invicta-refs-20261128.bundle` (24 MB,
  verified complete) -- so nothing is lost, only moved out of the way.
  **Remote branches were left alone**: deleting those means pushing deletions
  to GitHub, which needs its own decision.
- Item #24 done: `tiv game-log` reads the live `Player.log` through the
  existing `GameLog.log` symlink and reports what the game loaded from the mod,
  which templates it merged, errors with context, and its own verdict on the
  previous launch (notes row 34).
- Scope set with the user: **v2.0.0 = structural integrity only.** #20 and #21
  (missiles, gun MRK tiers) are additive and go to v2.0.0; #22's tech-tree
  migration is v2+ because it moves content existing players are researching.
  #3 stays open until the user reports what the game actually renders.
- Next: v2.0.0 once #3 is confirmed in game. Then content work (#20/#21 first).

2026-11-28 — session on item #13(b), #27, #24, #28 and the #3 probe recipe:
- Version `v1.9.0`. #13(b)/#27 done: refs bundled into the repo's own
  `backup/refs-20261128.bundle` (v1.8.0), remote branches pruned by the user on
  GitHub, verified with `git ls-remote --heads` -> only `main` remains.
- #24 done: `tiv game-log` (v1.7.0). #28 filed and tooled: `tiv find` searches
  dataName + friendlyName + in-game `displayName`, because the game never shows
  `friendlyName` (81/1139 mismatch, notes row 38). Golden rule 2 promoted;
  the remaining golden rules renumbered 3 and 4.
- #3 narrowed but still open: the vanilla `.en` files annotate their own
  specifiers and agree with our table for everything except `{18}` (notes row
  37). Cheapest probes are vanilla (nothing to unlock): "Space Tugs" (0.9),
  "High Thrust Probes" (0.5), "Rapid Shipbuilding" (0.8); the mod line is
  `Effect_MCUsageMasking_Beginner` ("Mission Control Usage Masked - Basic").
  Predictions written down in the notes row so the reading is a yes/no.
- Verified: `pytest` 64 passed 1 skipped, `lint --strict` clean, `tiv
  validate`/`loc` exit 0, `check_structure --tag` green at v1.9.0.
- Next: the user's in-game #3 reading, then the v2.0.0 gate. Nothing has been
  pushed; `refactor-repo-surface` still awaits explicit approval.

2026-11-28 — session on item #3 (the last verification before the v2.0.0 gate):
- Version `v1.9.1`. #3 done, answered in game rather than by another document:
  the MC-masking tooltips rendered 18%/+85%/-15% (value 0.85) and
  30%/+77%/-23% (value 0.77), which is the inverse form `(1/value - 1) x 100`
  for `{18}` — our table was right, the vanilla `// 18:` comment is wrong
  (notes row 39). The 8 mod effects using `{18}` need no change; golden rule 3
  now states the formula so nobody "fixes" them.
- **The v2.0.0 gate is now clear of verification items.** Only #28 (friendlyName
  vs displayName, a maintainability decision about data) is open, and #20/#21/
  #22 are deferred to post-gate content work.
- Verified: gates to be run at the v2.0.0 cut itself; `check_structure` green at
  v1.9.1. Nothing pushed; `refactor-repo-surface` awaits approval.
- Next: decide whether v2.0.0 is cut now as the structural gate, or after the
  additive content (#20 missiles, #21 gun MRK tiers) that was pencilled in for
  v2.0.0 earlier in the session.

2026-11-28 — v2.0.0 cut (the structural-integrity gate):
- Version `v2.0.0`, tagged. The gate was defined by a rule, not a date, and the
  six open items it named are closed: layout, harness, docs, tooling, partial
  overrides, verified specifier semantics. #28 stays open as the only remaining
  item (a data/maintainability decision, not a gate).
- #20 and #21 retargeted **v2.1** at the user's ruling that v2.0.0 ships
  content-free; #22 remains v2+. The "Target: v2.0.0" note written earlier in
  the session is superseded.
- Verified: `pytest` 64 passed 1 skipped, `lint --strict` clean, `lint` at
  baseline 1298, `tiv validate`/`loc` exit 0, `check_structure --tag` green,
  `tiv sync --apply` done.
- Pushed `refactor-repo-surface` to `origin` (branch only, **no tags**), by
  explicit approval. `main` remains untouched at `b719afe`.
- Next: content work on a fresh branch (#20/#21 first), or #28 if the naming
  reconciliation should land before new content.

2026-11-28 — v2.0.0 merged to `main`: the fresh start.
- `refactor-repo-surface` (v1.1.0 -> v2.0.0, 15 point releases, 15 annotated
  tags) merged into `main` through a pull request, by explicit user approval.
  Everything before it stays on `main` at `b719afe`, untouched.
- The GitHub workflow learned from `agents-template/` is now written down in
  `AGENTS.md` -> "Git workflow (from v2.0.0 onward)": branch per task,
  PR per purpose, **merge commit, never squash** (squashing would orphan the
  annotated tags), tags cut at release time and pushed with the merge, and each
  remote-side action authorized per target rather than once per session. The
  template folder itself was folded away during the phase-1 declutter, so the
  rules had to stop living in a git clone and start living in the constitution.
- From here: `main` is release-only, every change arrives by PR.

2026-11-28 — content programme planned (Phase A naming, Phase B balance):
- `docs/CONTENT_PLAN.md` written and agreed: decisions taken were **regenerate
  all 1128 display names**, **rename all dataNames in one migration** (saves
  break once, knowingly) and **descriptions at vanilla depth**.
- Measured before planning, not after: 1484 mod-added entries across 16
  templates; 1122 of 1139 projects have `summary` identical to `description`;
  mean description 108 chars; 129 JSON-vs-in-game name mismatches; 132 projects
  with zero effects; "tier" is not a field, and the merged graph (2052 nodes,
  base depth 14, mod spread 0-16) is the only place it is visible; 192 unlocks
  hide behind `requiredProjectName` in 13 other templates.
- Model rated on the real job, not on vibes: 5 live calls produced valid JSON
  and factually correct numbers, but leaked percentages/internal vocabulary.
  Verdict: drafts with gates, never unsupervised. ~90 s per project.
- New backlog items #29-#33 (graph layer, regeneration, migration, balance
  audit, inherited-override names). Next: A1, the graph layer.

2026-11-28 — graph layer landed (Phase A1):
- `scripts/analysis/graph.py` / `tiv graph`: merged (base + mod) depth, unlocks
  (prereqs **and** `requiredProjectName`), cost-to-reach, peers. 8 tests.
- Two findings recorded as notes row 40: six base-game templates are not strict
  JSON (parsed leniently, filenames reported), and tier/depth only exists in the
  merged graph (base 14, mod 1-22, 1356 hardware links to 518 projects).
- Version `v2.1.0`; #29 closed. #20/#21 retargeted v2.2 because a feature
  release took v2.1 first.
- Next: A2 (context bundle) and A3 (house-style spec), then A4 (`tiv describe`
  + review store). Phase B can start in parallel from `Graph.peers`.

2026-11-28 — naming machinery landed (Phase A2-A4): bundle, style, resumable runs.
- `tiv bundle` (context package: prereqs + unlocks resolved, effects rendered,
  family, current text), `tiv style` (house-style gate; `--measure` prints the
  base-vs-mod distributions), `tiv describe` (resumable drafting into
  `reviews/<run>/`, which is gitignored), and `scripts/ai/job.py` (run state).
- Resumability is the filesystem: one atomic file per finished entry, no
  persisted "running" state, a pid lock so two runs cannot share the
  one-caller endpoint, `--limit`/`--interval` for chunks, and a SIGINT handler
  that finishes the entry in flight before saving.
- Measured: base game gives 59 of 754 projects a description (median 533 chars,
  1-3 paragraphs), the mod gives all 1128 one (median 106, always 1 paragraph).
  Hence the D0 rule: descriptions only where the entry unlocks hardware or has
  effects. Notes row 41.
- A live 1-entry run passed (`reviews/20261128T094202Z`, 180.5 s, 902 chars, no
  digits). Version `v2.2.0`.
- Next: run the batches in chunks and review them; `--apply` plus the rename
  migration (#31) after that.

2026-11-28 — bundle expanded after the first review sample (v2.3.0):
- The user's read on the 16-entry sample: mostly re-wording, context often
  wrong. Diagnosis confirmed on `Project_AutomatedRefinery` — the bundle said
  only which template it unlocked, never what that hardware does, even though
  `TIHabModuleTemplate.description.AutomatedRefinery` spells it out (efficiency
  +30%, no crew, 5 power). Notes row 42.
- Bundle now loads every `.en`, attaches each unlocked hardware item's name,
  description and a curated per-template `stats` set, adds one-line summaries
  for prereqs and short unlock lists, moves effect contexts into a humanised
  `affects` field, and quotes two base-game entries as few-shot exemplars.
- Closed two new failure modes seen with the richer context: reciting long
  unlock lists as prose, and an unmapped `{13}` specifier leaking verbatim.
- Cost: ~1,240 prompt tokens/entry (was 762), 165-291 s/entry. Acceptable per
  the user's "rather it takes longer and we do it properly".
- Next: re-sample ~16 entries with the new bundle for a fresh verdict, then
  decide who writes what (see the discussion: local model for the bulk, agent
  for the ~150 hardware/mechanic entries, gates + sampling for the rest).

2026-11-28 — names derived from data, task verbs gated, batch reviewer (v2.5.0):
- The 16-entry sample showed the real problem was not prose quality but that
  names never changed (13/16) — including the 25mm project whose name
  contradicts the gun it unlocks. Measured the base game: 214 of 246
  single-hardware projects use the item's own name verbatim, the mod 50 of 99.
  So `name_rule` now decides the name when a project unlocks exactly one item
  (collision-guarded), and the prompt says it is decided. Verified live: 25mm ->
  "25mm Light Rapid Autocannon", AutomatedRefinery -> "Small Automated Mining &
  Refining Module".
- `S5` gate rejects task-verb summary openings (19% of the batch); a later run
  returned 5/5 noun phrases. `tiv review` renders a batch with drift stats
  (names changed, opening mix, description lengths) for the periodic reviews.
- Prompt-only and NOT yet re-tested: "current text is what we are replacing"
  (the no-longer-correct "ETC" leaked from the old summary into the new prose).
  The next batch tests it.
- Next: a fresh 16 with v2.5.0; if it holds, bulk-run the 1,040 non-1:1 entries
  in chunks, then build `--apply` and the dataName migration (#31).
