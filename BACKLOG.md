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
| 2 | Docs merge: fold README/`MOD_SUMMARY`/`one_off_docs`/`adding_projects`/`ai_guidelines`/`log_errors` into the canonical five; delete the rest | **next** — item #18 |
| 3 | Scripts rationalization: one entry point, retire overlapping validators, drive lint debt down | open — items #11, #15 |
| 4 | Deepen the harness: cover `scripts/` behaviour, not just data integrity | open — item #2 |
| 5 | LLM layer: OpenAI-compatible client against the live endpoint, config reconciled | open — items #5, #6 |
| 6 | Mod content work | not started |

Decisions taken when the plan was agreed: version baseline `v1.0.0` at old
`main` HEAD; local LLMs are re-aligned now rather than parked; `one_off/`
is **triaged, not deleted**.

## Open items

| # | Item | Status | Notes |
|---|---|---|---|
| 1 | Adopt the `agents-template` workflow: constitution, backlog, evidence log, module docs, changelog, lockstep version gate | wip | Phase 0. Baseline tagged `v1.0.0` at old `main` HEAD `b719afe`. This commit is `v1.1.0`. |
| 2 | Build a real test harness (`tests/`) with the mutation rule wired in | open | No tests existed before this session; no pytest or flake8 in `.venv`. First checks should cover prerereq namespace (notes 2-3), the 11 skeleton projects (notes 6) and loc key/JSON consistency. |
| 3 | Verify the localization specifier semantics in-game | open | notes row 5 is inherited and unverified. Load a project whose effect uses `value: 1.12` and read the tooltip: `{8}` must render `+12%`, `{3}` would render `112%`. Blocks nothing, but two docs rest on it. |
| 4 | Complete or remove the 11 empty drive projects | open | notes row 6: `Project_CavityDrive`, `Project_AdvancedCavityDrive`, `Project_PebbleDrive`, `Project_AntimatterSpiker`, `Project_AntimatterMicrofissionDrive`, `Project_AntimatterPlasmaCoreTorch`, `Project_SuperconductingMassDriver`, `Project_NeutronFluxTorch`, `Project_TritonPolywellDrive`, `Project_PegasusDrive`, `Project_FirestarFissionLantern`. All fields `null`, no localization. Needs a decision: author them, or delete them. |
| 5 | Rewrite `scripts/ai/` against the OpenAI-compatible endpoint | open | notes rows 9-11. Target `https://ai.skytech.dk/v1/chat/completions`, model `qwen3.8-flash-next-iq3_s`, no key. Replace the `/api/generate` client in `helpers.py` and the hardcoded URL in `swarm.py`; parse `content` and ignore `reasoning_content`; drop the dead `ollama run`/`ollama list` CLI paths. |
| 6 | Reconcile mod docs with measured reality | open | `MOD_SUMMARY.md` says 1,128 projects (actual 1139, notes 1) and does not mention the 11 skeletons. `README.md` documents `gemma3:12b` while `scripts/ai/llm-config.yml` says `gemma2:2b` and the real endpoint serves `qwen3.8-flash-next-iq3_s`. |
| 7 | Triage `scripts/one_off/` (~5k lines, self-described "may be broken at any time") | open | Decision: triage, **do not delete**. Split read-only analysis from mutating scripts, document each in `docs/MODULES.md`, flag unreferenced ones as deprecated. Note `generate_content.py` (1497 lines) and `balance_prereqs.py` (909) are load-bearing despite living here. |
| 8 | Merge `ai-worker/` into `scripts/ai/` | done | v1.1.1. `llm-config.yml`, `prompts.md`, `schema.json`, `effect_whitelist.txt` and `staging/` now sit beside the code; `ai-worker/` is gone. `README.md` (documented files that never existed) and `requirements.txt` (its 3 deps were already in the root one) were dropped. `AI_DIR` in `worker.py`/`runner.py` is now the module's own directory. |
| 9 | Remove the dead `scripts/utils/` directory | done | v1.1.1. Held only stale `.pyc` for `ai_prompts`/`ai_runner`/`ai_selection`/`ai_worker_helpers`/`mining_leveler` — modules that had already moved to `scripts/ai/`. No `.py` files, nothing imported it. |
| 10 | Declutter the repo root | done | v1.1.1. New layout: `scripts/data/` (`extraction.py`, `show-data.py`, `config.py`, `cleanup_saves.py`), `data/` (the two CSVs, `project_effects.txt`, `update_effects.txt`, `dashboard_state.json`), `assets/` (`longwar.png`). Root is now 11 files. Left in place deliberately: `config.yml` (your local nation list), `runme.sh`, `sync_mods.sh`, the workspace file, and the symlinks. |
| 11 | Consolidate the overlapping validators | open | `scripts/mods/validate.py`, `loc_audit.py` and `check_localization.py` all inspect localization with different rules; `check_armor.py`/`check_drives.py`/`check_weapons.py` are 6-line shims into `balance_checker/`. One entry point, one rule set. |
| 12 | Add a prereq-namespace check to the harness | open | The four-part namespace (notes row 3) is the contract most likely to be broken by a bulk edit, and a project-only check misreports it 225 times. |
| 13 | Decide the fate of 33 stale branches | open | Local and remote branches date back a long way; none are merged or tagged. Prune after `v1.0.0` makes `main` a trustworthy baseline. |
| 14 | Migrate `Mods/ModInfo.json`'s TODO payload out of the mod file | open | `TODO`, `GUNS_TO_ADD`, `MISSILES_TO_ADD`, `THINGS_TO_ADD_TO_MOD`, `THINGS_TO_CHANGE` are a backlog living in a player-visible metadata file. Belongs here as numbered items. |
| 15 | Give the `scripts/` tree a single documented entry point | open | `runme.sh` supervises three processes by name; the other ~30 scripts each have bespoke flags documented in `README.md`. Needs one convention. `docs/SCRIPTS.md` is the interim index. |
| 16 | 3 projects grant no effects | open | `Project_MiniatureWaterHeatSink`, `Project_ScrappedAluminiumFoamPlating`, `Project_ScrappedAluminiumFinRadiator` have `effects: null` while being otherwise complete, so researching them does nothing. Found by the new harness on its first run. Marked `xfail(strict=True)` — fixing it fails the suite until the marker is removed. |
| 17 | Duplicate localization key | open | `TIProjectTemplate.description.Project_PointDefenseArray_T0` is defined twice in `Mods/Localization/en/TIProjectTemplate.en`; the second silently wins. Needs a content decision on which text to keep. Marked `xfail(strict=True)`. |
| 19 | Decide what `Mods/longwar.png` is for | open | Untracked, 710KB, and **not** a copy of `assets/longwar.png` (8.7MB) — `cmp` says they differ. `Mods/ModInfo.json` has no image key, so nothing in the repo references it, yet `sync_mods.sh` ships it into the game's mod directory. Either it is the mod manager's preview image (then track it and say so) or it is debris (then remove it). Needs a decision, not a guess. |
| 18 | Consolidate the docs into the canonical five | open | Phase 2. Sources to fold in: `README.md` (script table, superseded by `docs/SCRIPTS.md`), `MOD_SUMMARY.md` (player-facing intro — keep, but fix the 1128/1139 ambiguity per notes row 12), `docs/one_off_docs.md`, `docs/adding_projects.md` (already folded into `docs/MODULES.md` Part 4), `docs/ai_guidelines.md` (describes a `docs/generate_projects_outline.py` that lives at `scripts/tools/generate_outline.py`), `docs/log_errors.txt` (17KB of runtime errors), and `Mods/ModInfo.json`'s TODO payload (item #14). |

Item lifecycle:
- A NEW task starts as the next numbered row, status `open`. The user can
  also file one mid-session ("add to backlog: ...").
- Working on it -> status `wip` in your first session on it.
- Done and verified -> status `done`, keep the row (the number is never
  reused; history lives in CHANGELOG.md, this file only tracks open and
  recent work).
- Abandoned or rejected -> status `dropped` + one line saying why —
  rejected ideas recorded here stop getting re-proposed every session.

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
