# `scripts/deprecated/` — kept for reference, referenced by nothing

Five scripts that were live during the mod's construction and are now
finished, superseded, or unsafe to rerun. They are **not** wired into
`scripts/tiv.py`, `runme.sh`, or any test. Read them to understand how a
piece of the current data was produced; do not run them against `Mods/`
without reading the reason below first.

| Script | Why it is here |
|---|---|
| `consolidate_mc_hl.py` | Applied. The MC-mining consolidation is at its end state (24 projects, 18 kept + 6 multi-effect) and the HumanLifespan ladder at 7, with all 7 new effect tiers already defined. A rerun would append those 7 `TIEffectTemplate` entries a second time — duplicate `dataName`s — while changing no project. |
| `consolidate_military.py` | Applied, and destructive on rerun. Current data is exactly the intended state (15×5% + 10×10% + 15×15% = 400% across 40 projects); its keep-selection (`range(15)` plus `range(15, n, 2)`) shrinks on every run, so a second pass would delete 12 of those 40 projects and re-append its two effect definitions. |
| `generate_funding_effects.py` | Never applied. It blind-appends 5 `Effect_SpaceDevPriorityBonus*` definitions, 40 projects and two localization blocks with no existence check, so a second run duplicates all 45 entries. Kept as a template for the SpaceDev funding ladder, not as a tool. |
| `reduce_effects.py` | Applied. PherocyteResistance, HabResearchProduction and ResourceMarketSales are already trimmed to their whitelists (0 deletions remain); rerunning only rewrites ~1.1 MB for no change. Its whitelists are frozen, so it cannot express a new decision. |
| `update_research_costs.py` | Retired. Nothing meets its thresholds any more (0 effect-matched projects ≥ 5000, 0 projects ≥ 500 000), and its replacement value is an unrelated `random.randint` — it would rewrite the whole template for zero edits, and cannot be undone from the file. |

What replaced the live ones: `scripts/content/balance_effects.py` and
`scripts/content/balance_prereqs.py` (both `--dry-run`/`--apply`) for
progression work, and `scripts/content/generate_content.py` for new content.
`update_research_costs.py`'s clamping, if it is ever needed again, belongs in
`balance_effects.py` where cost and effects are already read together.
