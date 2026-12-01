## v3.4.0 — 2026-11-30

Backlog #44 closed: **`tiv retarget-prereqs --map FILE`** applies parents a
person chose, and the 24 picks from v3.3.0's decision table are in. The map is
`data/prereq-parents.txt`, one `<programme> <parent>` pair per line with the
display names as a trailing comment — the audit trail for a decision, not a
generator's output. The 9 rows left without a pick are named in a comment at
the end of that file, so what was *not* changed is recorded too.

| part-gated programmes | before | after |
|---|---|---|
| with a part as a prerequisite | 346 | **322** |
| gated by parts only | 321 | **297** |
| dearer gate than programme (`--deep`) | 33 | **9** |

The base game's band is 4 of 263 (2%).

`--map` bypasses the subject rule — making the choice is the point of the map —
and keeps every guard that would corrupt the graph: a parent that is not a
programme, a row with more than one gate (one edge per row), a parent that is
already a prerequisite, a malformed map line (half a decision applied is worse
than none), and a cycle *including the edges the map itself creates*. The
11 reach-priced damage rows that the subject rule refuses are let through,
because re-tiering them was the decision that was made, and the report says
which they are.

Each row also prints what the walk to it costs before and after, measured
against the planned graph rather than the shipped one, since a map can
re-parent a programme that is another row's new parent:
`Kinetic Amplifier` 48,101 → 12,653, `Focused Pulse Emitters` 52,303 → 16,571,
`Planetary Monetary Governance Mk1` 133,350 → 110,084.

Then the consequence, in the same release: `tiv analyze-weapon-depth --write`
re-banded the four damage families for the new reach — **7 rungs created, 7
retired, 36 grants moved**, and a second pass finds nothing to do. Each
family's stack moved with it: missiles ×40.79 → ×39.28 (−3.7%), lasers
×44.05 → ×44.66 (+1.4%), particle ×45.25 → ×46.83 (+3.5%), magnetic ×48.25 →
×48.25 (0.0%). `tests/test_weapon_depth.py`'s `TOTALS` was re-recorded to
those numbers; the `<5%` drift bound against the pre-v2.46.0 stacks still
holds, and it is the assertion that makes a re-fit visible rather than
quiet (notes row 109).

What did **not** move is the effect audit: `data/audit-baseline.json`
re-recorded byte-identical — 34 families, 1,044 grants, the same 64 flags
under the same project names. `tiv audit` judges a grant against peers within
±50% of its own reach, so which project carries which rung inside a family is
invisible to it; that is the point of the tool, and the reason a baseline is
never evidence about a family's total.

No project or tech `dataName` moves, so the v2.62.0 freeze holds and existing
saves are unaffected. The 7 retired and 7 created rungs are *effect*
`dataName`s (`Effect_ShipLaserDamage11` → `…12`, `…91` → `…99`), which live
only in `TIEffectTemplate.json` and their localization lines.

Re-running the applied map is a no-op that says so — 24 lines of
`no part gate to replace`, not a wall of unknown names — so the file stays
readable as the record of what was decided.

Suite: **196 passed, 1 skipped** (+12). Every new assertion was
mutation-checked against the guard it protects — 12 cases, all red — and
notes row 110 records the two ways that exercise lies: a restore that reads
from Git, and a patch anchor that matches the wrong function. Lint at
baseline (1298), `tests/` strict-clean, `tiv validate`, `tiv loc` and
`tiv rungs` unchanged.

## v3.3.0 — 2026-11-30

Backlog #44, part two: **`tiv prereq-fit --candidates`** — the decision table
for the 33 rows v3.2.0 could not choose a parent for. Read-only; nothing in
`Mods/` moves in this release.

v3.2.0 left 22 of them logged as "no same-subject candidate". That was a
verdict on the rule, not on the data: the rule matched **words in the display
name**, and the rows whose names are thematic (*Star's Bounty*,
*Claimstrands*, *Public Mandate*) share no word with their own subject. Keyed
on the **effect class** instead (`EnvironmentPriority`, `GovernmentPriority`),
the same search finds a cheaper, loop-safe candidate for far more of them:

| width | rows with a candidate |
|---|---|
| subject word in the name (v3.2.0) | 0 of 33 — by construction, these are the rejects |
| same effect class | **30 of 33** |
| coarse class family (`priority`, `mining`, …) | **32 of 33** |

One row — `Project_StarsBounty` — has nothing at either width, and is the only
one that genuinely needs new content or a decision to leave it gated by a part.

The table prints, per row: what it grants, its own reach, the part gating it
now, and up to `--top` candidates with why they are candidates
(`shares laser,ship`, `~coarse class`, `foreign mining`). Ranking is
deliberate and does no choosing: same class before coarse family, a candidate
on the same programme line before one that is merely adjacent, then the dearest
affordable one — price decides affordability only, which is the mistake that
built these rows in the first place (notes row 103).

Two facts fell out of building it, both in notes row 108:

- **reach is monotone along a chain** (`cost_to_reach` sums the whole ancestor
  set), so the affordability filter *is* the cycle guard — the class rule needs
  no separate descendant check, unlike the subject rule, which has no price
  filter. Pinned by a test rather than assumed.
- **candidates can be mutual**: `Laser Focus` lists `Kinetic Amplifier` and
  back, so two individually sensible picks can form a cycle. The write step's
  planned-cycle check in `retarget-prereqs` stays load-bearing for exactly this
  reason.

Example of what it produces:

```
Economic Momentum
    grants EconomyPriorityBonus  own reach 15093  current gate: Cobalt Dust Radiator
    Economic Stardust            reach 14744
    Economic Growth Priority     reach 14062
    Prosperity Initiative        reach 11712
```

**Tests:** 4 new in `tests/test_prereq_fit.py` (10 there, 184 in the suite).
Mutation-checked: dropping the affordability filter, dropping the ancestor
guard, widening the class filter to coarse unconditionally, ranking by price
alone, and dropping the display-name requirement each fail a test.

## v3.2.2 — 2026-11-30

Housekeeping: the plan's numbers now match the tools, and the module index is
complete and gated. No mod content changes; `ModInfo.json` moves only because
lockstep requires it.

**Stale counts refreshed.** The backlog queue still described #44 as it was at
v3.1.0 (419 / 380 / 106) and #41 as 62 flags. Both now carry the v3.2.0 state:
346 part-gated, 321 parts-only, 33 deep; 64 flags, with a note that the flag
list moves with reach by design. `docs/MODULES.md`'s `prereq_fit.py` row and
`docs/CONTENT_PLAN.md`'s "(v2.x)" title were still framed the same way.

**`docs/MODULES.md` was missing 15 modules** added since v2.x: `audit.py`,
`weapon_depth.py`, `bundle.py`, `style.py`, `review.py`, `compare.py`,
`reference.py`, `describe.py`, `job.py`, the whole `scripts/mods/` table (it was
one prose row), `cleanup_saves.py`, the three `scripts/tools/` entries and the
five named `scripts/deprecated/` scripts. `AGENTS.md` tells anyone touching a
script to read that file first, so a missing row is a contract nobody can read
-- which is how "what goes where" becomes unanswerable again. New test
`test_every_script_is_named_in_the_module_doc` fails if a tracked script under
`scripts/` has no row; mutation-checked by deleting the `weapon_depth.py` row.

**The effect audit's baseline disagreed with the audit.** It recorded 35
families while the report prints 34: `baseline_of` walked every family `build()`
created, including `GenericTransferEV_kps|IncreaseToValue`, whose grants have no
delta and are therefore skipped by `report()` and can never be printed. A
baseline entry no later run can reproduce cannot be checked against anything, so
`baseline_of` now records only what `judge()` returns, and the baseline is
re-recorded at **34 families / 64 flags** -- the flags themselves unchanged.
Test: `test_the_baseline_records_only_what_the_report_judges`; mutation-checked
by removing the skip.

Backlog **#46** records the other half: `docs/SCRIPTS.md` still misses 27
tracked scripts. Same fix, then extend the test to require both indexes.

## v3.2.1 — 2026-11-30

Correction to the v3.2.0 audit claims; no mod data moves.

The v3.2.0 entry claimed the effect audit's flags were identical before and
after the 73 re-pointed gates, "measured, not inferred". The measurement was
taken with a throwaway script that pointed the audit at a different `Mods/`
directory — but `scripts/analysis/common.py` derives its own `MODS_DIR` from the
repo root, so both sides of the comparison read the live `Mods/` anyway. An
instrument whose two sides cannot disagree will always report "no change".

Re-measured properly, in git worktrees at the tags so no path is rebound:

| state | flags |
|---|---|
| v3.1.0 | 62 |
| v3.2.0 (73 gates) | **64** (13 in, 11 out) |
| the abandoned 84-gate write | 68 |

Two claims were corrected, both in the v3.2.0 section above and in notes rows
104-105: the flag count is 64, not 68, and `tiv audit` *does* distinguish the
weapon-gate case (64 vs 68) — the weapon-depth suite simply caught it first.
The shipped data was never wrong; the prose about it was. Notes row 106
records the instrument lesson.

## v3.2.0 — 2026-11-30

Backlog #44, option A: **73 gates re-pointed**, and the 33 that were left are the
finding.

v3.1.0 named the programmes whose prerequisite is a *part* and dearer than the
programme itself (106 of them). This is the fix for the ones a subject can
choose: `tiv retarget-prereqs` replaces the gate with the programme that shares
the entry's subject, and refuses the rest by name.

| | before | after |
|---|---|---|
| programmes with a part as a prerequisite | 419 of 1,007 | **346** |
| gated by parts *only* | 380 | **321** |
| gate costs more than the programme | 106 | **33** |

The picker is the rule v3.1.0 measured its way to: the candidate's display name
has to carry **every** substantive subject word of the programme's effect class,
and none of the contrast words the programme does not have — so a noble-metal
programme cannot inherit a plain-metal parent even though "metal" matches. Of
the 106, 73 found a parent and **33 did not**, and those 33 are printed as
decisions rather than guesses:

- **22 with no same-subject candidate** — `Symbiotic Shielding`, `Nebula
  Knowledge Mining`, `Cosmic Market Navigator`, `Mission Control-Free Mining`,
  `Economic Momentum`, `Claimstrands`, `Market Navigator`, `Planetary Monetary
  Governance Mk1`, `Bureaucratic Focus`, `Heuristic Metals Optimization Mk1`,
  `Heuristic Noble Metals Optimization Mk1`, `Regional Command Structure`,
  `Scatterseed Protocol`, `Nexus Dividend`, `Public Mandate`, `Precious Yield`,
  `Strategic Priority Expansion`, `Civic Enhancement`, `Habitability Focus`,
  `Biosphere Genesis`, `Star's Bounty`, and `Cascade Extraction: Volatiles Mk1`
  (its only subject match is `Heuristic Volatile Optimization Mk1`, whose only
  subject match is *it*: writing both would deadlock the graph).
- **11 that are priced by their own reach** — the four weapon-damage families
  derive the rung a programme grants from its `cost_to_reach`
  (`weapon_depth.py`, v2.46.0), so moving one of those gates re-tiers the
  ladder. That is not a suspicion: the first full pass moved all 11 and the
  weapon ladders immediately wanted to create 9 effects and retire 9, with the
  family stacks drifting up to 4%. A grant priced by its price is a balance
  decision, so the tool now skips those rows and the ladder is untouched.

Two guards are worth naming because both protect the graph rather than the text:
a row with **several** part gates is not touched at all, and the deadlock check
sees the edges the plan itself created, so a cycle between two rows is caught
before either line is written. A bare run writes nothing and prints the whole
plan, which is also how the 106 above were reviewed before writing.

**What this did to the audit.** No granted value moved, but the audit prices a
grant against peers in the same *reach* band, and reach is what changed: 62
flags at v3.1.0, **64** here — 13 arrived and 11 left, all in the additive
mining and control-point families, because a re-priced programme drags its
peers' percentiles with it. The 84-row write this entry first described would
have read 68. The original claim that the flags were identical was measured by
a comparison script that patched one path binding while `common.py` keeps its
own — both sides read the live `Mods/`, so the instrument could not disagree
with itself (notes row 106). Re-measured in worktrees at the tags: v3.1.0 → 62,
this → 64. What that first comparison *did* surface still holds:
`data/audit-baseline.json` had gone stale through the v2.60.0 rename migration —
it still held 62 pre-migration `dataName`s, so `--baseline` marked nearly
everything `NEW` and could not be trusted as a ratchet. It is re-recorded here
at 64 flags, and notes row 104 records why a baseline keyed on names has to
move with the names.

Seven tests in `tests/test_retarget_prereqs.py`, driving `plan` and `choose` with
literals instead of the mod; the deadlock guard, the contrast rule and the
reach-priced skip are each mutation-tested. `tests/test_mod_integrity.py`'s
project-only false-positive count moved 532 → 530 because four part projects
lost their last referrer and two of them were counted there — recorded rather
than silenced, since the assertion that matters (`truly_unresolved == set()`) is
unchanged.

## v3.1.0 — 2026-11-29

`tiv prereq-fit`: a programme should be gated by a programme, not by a part.

The author's playtest finding — "Citizen's Ascent" gives +10% welfare and its
only prerequisite is *Pebble Drive* — is not one entry. The rule that catches it
asks **"is the gate a part?"**, because category is no help: Pebble Drive is
SpaceScience and so is Citizen's Ascent. A project whose job is to unlock
hardware is a strange parent for a programme that unlocks nothing.

| | mod | base game |
|---|---|---|
| programmes with a part as a prerequisite | **419 of 1,007 (42%)** | 22 of 263 (8%) |
| gated by parts *only* | **380** | 4 (2%) |
| gate costs more than the programme | **106** | — |

The base-game rate is what turns 42% from a style into a defect, and it is the
same discipline as everywhere else here: measure the band before calling
anything wrong.

**The tool names the wrong gates, not the right parent**, and that was a finding
in itself. Three cost-based selectors were built, measured and thrown away: the
dearer same-category tech offered *Titanic Spacecraft* as the parent of a
metals-extraction programme, the cheapest offered *Twinspire Hulls* to every
materials programme, and cost proximity offered *Neural Resilience* to a
shielding programme. Category and cost cannot see the subject, so the report
carries the effect class of each programme and stops there. A test asserts the
proposal engine stays deleted.

`--deep` narrows to the 106 that are indefensible on price alone, which is the
natural first batch when the fix is decided: replacing a gate changes what a
player must research, so it is a decision, not a sweep. Notes row 103.

Six tests; the `deep_gate` rule is mutation-tested (reverting it to a comparison
that can never fire fails the suite).

## v3.0.0 — 2026-11-29

v3 opens, and nothing in the game changes.

This is a boundary, not a release: no entry, cost, effect or line of text is
different from v2.63.0. What changed is what we are allowed to do next, so it is
written down where the next session will look.

**v2 closed at v2.63.0** after 63 versions of repair: every name derived from
what the player reads, the last two renames mirrored into their `dataName`s, the
balance banded by cost-to-reach, 312 filler openings rewritten, and two audits
(`tiv audit`, `tiv rungs`) that turn "this feels wrong" into a list. None of it
was ever published as a game release, so no save depends on it.

**The rules v3 inherits**

- `dataName`s are **frozen** (`AGENTS.md` golden rule 2). A display name may
  still be renamed; the `dataName` will not follow, and that is accepted.
- A save breaks only on a changed or missing `dataName` (notes row 101).
  Everything else — prereqs, costs, effects, text — is a normal change, which is
  what makes the queue below cheap.
- New content is additive: a new entry derives its `dataName` from its display
  name and never reuses one that shipped.

**The queue**, ordered by what pays first rather than by when it was filed:
prereq fit (#44) → the 23 families whose rung numbers lie (#45) → description
voice and family drafting (#43) → the 62 flagged grants (#41) → the generation
cache (#42) → new content (#39, #37, #20–22, #35c, #38). `BACKLOG.md` carries the
reasoning for each and the order is a recommendation, not a commitment.

## v2.63.0 — 2026-11-29

A rung number is a promise: `tiv rungs` asks whether the tree keeps it.

The author found a lone "Aquatic Wealth Mk4" in the research list and asked for
a probe. There are **23 families** whose rungs start above one, skip one, or
claim one twice — 21 of them ours alone, and three distinct shapes of the same
mistake:

- **invented rungs.** `Subjugation Matr Mk9`, `Synergy Matr Mk9`,
  `Cohesion Matr Mk9`, `Xenological Control Matr Mk9`, `Welfare Investment
  Surge Mk10`, `Prosperity Inde Mk10`, `Metalflu Mk10` — a number promising
  eight or nine earlier rungs that were never written. Six of those also carry a
  *truncated* stem ("Matr", "Inde", "Metalflu"), which is a second defect in the
  same name and comes from the same old generator pass.
- **holes.** `Cascade Extraction Metals Mk1` and `Mk4` with nothing between.
- **one family written twice.** `Cascade Extraction Metals` beside
  `Cascade Extraction: Metals`, and `noble metal cascade extraction` beside
  `noble metals cascade extraction` — the same ladder under two spellings and two
  word orders, which is what produced the holes in the first place.

Two design decisions came out of building it. The probe reads **display names
from the mod and the base game together**, because the player sees the merged
tree and an `Mk3` of ours beside a base-game `Mk1`/`Mk2` is a real family.
And it folds punctuation in the stem, without which case (c) reports as two
healthy ladders instead of one broken one. A rung claimed twice is only a defect
*inside one template*: three Quantum Cascade Drive pairs ship a tech and the
project that unlocks it under one name, on purpose.

`data/rungs-baseline.json` records today's 23 as a ratchet — the count may fall,
never rise, and raising it takes a deliberate `--record`. Six tests, including
the ratchet, mutation-tested by deleting a recorded stem.

Nothing is renumbered: every fix here is a display-name decision, so it is
save-safe and belongs with the v3 naming work (backlog #45).

Notes row 102.

## v2.62.0 — 2026-11-29

The last two names that needed a `dataName`, and the freeze that follows them.

Playtesting settled the rule this release is built around: a changed or missing
`dataName` is the **only** thing that breaks a save. Prereqs, costs, effects,
text and display names all move freely. So anything that renames an entry had to
happen now, and this is the last version that can.

- **The point-defense stopgap is "Improvised Point Defense"**, project and
  habitat module alike. It read "Early Point Defense Array" while the module read
  "Point Defense Array Mk1", which put a scavenged stopgap *above* the real array
  that is developed from it. `Project_PointDefenseArray_T0` →
  `Project_ImprovisedPointDefense`, which is the name its prose already
  described: light guns taken off mining hardware, wired to fire without a crew,
  meant to be replaced.
- **The MC-masking ladder uses one convention.** Five rungs mixed `Mk2`/`Mk3`
  with `- Basic`, `- Expert`, `- Master`; it is the only family in the mod that
  did (measured across all 1,137 names). Now Basic / Intermediate / Advanced /
  Expert / Master, and the `dataName`s follow: `_Mk2` → `_Intermediate`,
  `_Mk3` → `_Advanced`.

Three names moved, 15 replacements over three files, and the migration tool then
re-plans to **zero** moves — which is the evidence that the tree sits exactly on
its own derivation, i.e. that this is a clean freeze point rather than a pause.

**`dataName`s are frozen from here.** `AGENTS.md` golden rule 2 now says so: a
new entry must still derive its `dataName`, and `tiv rename-datanames` reporting
a move means somebody added one by hand. A display-name change after the freeze
is allowed and simply leaves the two out of step — the alternative was a save
break in a minor release, and there will not be one.

Notes row 101. The description and prereq findings from the same playtest are
backlog #43 and #44 (both v3, neither touches a `dataName`).

## v2.61.0 — 2026-11-29

Three dead backups gone, and the one cache that still mattered carried across
the rename.

`Mods/Localization/en/` held `TIEffectTemplate.en.bak`, `TIProjectTemplate.en.bak`
and `TIProjectTemplate.en.bak2` — 1 MB of July snapshots that predate the whole
v2 text pass, in the folder the game reads. Nothing referenced them, `git`
holds every version anyway, and `sync_mods.sh` already excluded them so they
never shipped. Deleted; the exclusion stays, so a stray backup still cannot
become a mod file.

`scripts/content/.balance_cache.json` needed the opposite treatment. It is the
resumable half of `balance_prereqs.py` — hours of AI scoring, keyed by project
name — and the v2.60.0 rename left every key pointing at a name that no longer
exists, which is a cache that only looks warm. Deleting it would have been
cheap and wrong (it is tracked on purpose, `docs/SCRIPTS.md`), so its keys were
carried across instead:

- **1,032 of 1,395** value scores and **404 of 552** prereq choices renamed;
- **269 and 103** keys dropped because their entry no longer exists at all
  (the two violet lasers deleted in v2.51.0 among them);
- every surviving key now resolves against the mod or the base game, and every
  value is bit-identical to what it was.

`_algo_version: 2` is untouched, so a future run resumes rather than re-scores.
`scripts/content/.generate_cache.json` was left alone: its cached *drafts* carry
old names inside nested content and their text was superseded by the v2 pass,
so re-keying it would preserve nothing worth preserving (backlog #42).

Notes row 100.

## v2.60.0 — 2026-11-29

Every project and tech now carries the name the player reads.

`Project_HidingInPlainSight_Beginner` was "Mission Control Usage Masked - Basic"
in the research list, so a maintainer holding a name from the screen could not
find the file, the bug report and the row were different objects, and the mod's
own tooling had to guess. This is the one-shot migration of Phase A5, and the
last step of the v2 line.

What moved, measured rather than estimated:

- **1,042 of 1,151** derived names: 1,126 project `dataName`s and 25 tech
  `dataName`s (109 already agreed with their display name and are untouched);
- **192 `prereqs`** entries and **207 `requiredProjectName`** fields across 13
  templates, including the 102 drive references — hardware points at projects by
  name, so a half-done migration would have left drives unbuildable;
- **3,478 `.en` keys**, whose third dot-segment *is* the `dataName`;
- 4,368 replacements over 13 files in total.

The 11 base-game overrides keep their names deliberately: the `dataName` is how
the mod replaces a core entry, so renaming one would turn a deliberate override
into a new entry and drop the override. They therefore inherit the base display
name, which is what #33 already concluded.

The writer replaces a decoded JSON string only when the **whole value** is one
of the old names, and rewrites a localization key only in its name segment — no
substring matching, so a description that mentions a project is out of reach by
construction. Two of the renames trade places (`Project_AquaGenesis` becomes
"Genesis Waterworks" while `Project_Aqua_Genesis` becomes
`Project_AquaGenesis`), which is why the tool verifies itself the only way that
survives that: it re-plans afterwards and refuses to claim success unless
**zero** names would still move.

Checks, all run: `tiv validate` 0 issues, all prereqs and effects valid;
`tiv loc` 0 orphans, 0 missing; `pytest` 159 green; `tiv audit` **identical**
at 34 families / 1,044 grants / 62 flags, which is the evidence that a rename
moves no balance; `docs/Projects_Outline.md` regenerated.

**Saved games do not survive this.** Every save references the old names. That
is the accepted one-time cost of the close-out, and the reason this ships as the
last version of the line rather than mid-stream — `docs/PLAYTEST.md` now says to
pass this build on a new game.

Notes row 99. Backlog #31 closed; the 62 audit flags become #41 (v3).

## v2.59.0 — 2026-11-29

A draft only lands on the text it was written against.

Every describe item already records `current`: the text the model was shown.
`apply` compared a draft to the file only to decide *whether it is a change*,
never whether its premise still holds, so an old run silently overwrote newer
hand work — which is exactly how v2.58.0's five lines disappeared. Now each
field is checked against the text its draft saw, and a field that has moved is
reported as `stale` with both texts and left alone:

```
stale Project_AquaGenesis displayName: the line is not the one the draft
  was written against
    draft saw: AquaGenesis
    file says: Genesis Waterworks
```

The decision is made once, in the `.en` writer, and the template-JSON writer
follows that answer rather than deciding again — including for `friendlyName`,
whose baseline is the localization `displayName`. Stale reports print even
under `--quiet`, for the same reason refusals are named: a skip nobody sees is
how the queue problems of v2.54.0 and v2.56.0 went unnoticed.

The guard is per field, so a run whose summary still matches writes the summary
and leaves a renamed title alone. A run recorded before this version has no
`current` and keeps the old behaviour, so nothing is blocked retroactively:
2,194 of the 2,274 recorded items carry the baseline (96%).

Replayed against the v2.55.0 deslop run that caused the damage, the guard names
19 stale titles and 489 stale lines — most of them because that run was already
applied — and the three names it refuses are exactly the ones v2.58.0 restored.
Two tests hold it: one draft with a moved title and a matching summary, and one
fresh draft that must still land.

Notes row 98.

## v2.58.0 — 2026-11-29

The three names and two descriptions chosen in v2.50.0 are back.

They had been quietly reverted. `tiv rename-datanames` refused to run because
three names would collide, and every one of the three was a v2.50.0 decision
that no longer existed in the files: `Project_PointDefenseArray_T0` was back to
the base project's name, `Project_XenoCognition` to "XenoCognition", and
`Project_AquaGenesis` to "AquaGenesis".

With them came the prose. The stopgap's description was back to a generic
"basic battery", and the archive's first sentence was back to its own
compressed `dataName` (`XenoCognition is not a weapon …`), which is the exact
defect `N12` was written to catch.

The cause is ordering, not the model. The v2.55.0 deslop run's drafts were
written **before** v2.50.0 changed those five lines, and `apply` compares a
draft to the file only to decide whether it is a change — never whether the
text it drafted against is still there. Its manifest entry records the text it
saw (`current`), so the information was there to check.

Nothing else moved: every other non-text field in the two templates is
identical to v2.50.0, and the 30-odd other names that differ between the two
revisions are deliberate pipeline renames, not reversions.

Notes row 97. The guard that would have refused the write is next.

## v2.57.0 — 2026-11-29

`tiv audit`: is a bonus worth what its neighbours cost?

The author's question, in their words: *"a tier 3 project should not give
bonuses like either a tier 1 or a tier 7"*. Tier is emergent, not a field, so
the report judges on what the game charges:

- **peer family** — an effect's context and operation (`ShipLaserDamage`,
  `Multiplicative`). +20% ship laser damage and +20% mining water are different
  purchases and are never compared.
- **peer set** — the grants whose `cost_to_reach` is within ±50%, i.e. projects
  a player can actually choose between. Comparing across the whole family would
  flag every deep grant for being deep.
- **delta** — multiplicative as a percentage, additive as points.
  `SetToFixedValue` and the `Increase/DecreaseToValue` operations are counted
  but not judged: nothing is comparable to them.

On the shipped data: **34 families, 1,044 grants judged, 62 flagged.** The four
weapon families come out with zero flags, which is the check that the report
agrees with the work of v2.45.0/v2.46.0. Families under four peers are reported
as thin rather than judged.

**Report only**, as you asked: nothing is written, and the exit code does not
judge — a steep grant is a question, because the mod deliberately lets a player
skip a family. `--baseline data/audit-baseline.json` marks flags that were not
there last time as `NEW`, which is the signal that something moved without
anyone deciding it.

Six tests hold the arithmetic: a high flag, a low flag, cost bands that do not
judge each other (depth is not a defect), thin families, operations with no
delta, and that the report writes nothing.

Notes row 96; backlog #32 closed for the effect half.

## v2.56.0 — 2026-11-29

`--only` now shapes a rename run's manifest, not just its queue.

The v2.55.0 rename pass queued ten names and processed seven, exiting 0 with
three `pending`. That was not a crash: `prepare` built the run from every
candidate and the queue filtering happened at run time, so `--only` decided
which entries were *worked on* while the manifest already claimed all ten.
`--status` then reports work that can never happen, which is the same shape as
the deslop gap in v2.55.0 — a queue that is wrong about itself is a queue you
stop trusting.

The rename branch now filters before `create_run`, so the record matches the
work. A test holds it: a rename run created with `--only` on one of the
candidates must contain exactly that one.

The three names — `Project_280mmAutocannon_LIPC`,
`Project_CP_Maintenance_Mastery`, `Project_Galactic_CP_Efficiency` — are still
re-draftable at any time; they fail `N5` on abbreviations the game's vocabulary
does not contain, which is a naming decision rather than a defect of the queue.

Notes row 95; backlog #40 closed.

## v2.55.0 — 2026-11-29

The cliché openings are gone: 312 descriptions down to 0.

A 300-entry `describe --repair --deslop` pass ran for one hour and cleared 284
of them; the rest needed three follow-ups, because a refused draft is a
description that never moves:

| group | count | why the first pass missed it |
|---|---|---|
| its own refused drafts | 16 | the gate refused the *name* (9 `T1` internal vocabulary, 8 `N9` duplicate), so the description was never written |
| the three techs | 3 | the queue was built from `TIProjectTemplate` only |
| the stragglers | 7 | `S6` counted its group inside one run, so a 16-entry run could never fire it (v2.48.0) |

Two more things were fixed along the way. `Project_Infrastructure_Optimization`
kept a cliché because its family is crowded with control-point names and the
model proposed a colliding one twice; its description was taken from the draft
and its name left alone. And the seven `N12` names — a project named after the
bonus it grants — were re-drafted: `Project_Celestial_Forge` is no longer "Ship
Laser Damage".

Two invariants now hold the result, so this pass cannot silently come back:
no description in `Mods/` opens with any of the eight measured phrases, and no
shipped name is the label of an effect its entry grants.

Also refreshed `docs/CONTENT_PLAN.md`, whose status still described the 305
outstanding openings at v2.39.0.

Notes row 94.

## v2.54.0 — 2026-11-29

`docs/PLAYTEST.md`: what to look for when you start the game.

The checks that matter after a build are the ones a test cannot make — a name
that reads as a number, a rung without its mark, an entry nobody can be offered
— and they were being re-derived from memory every time. The page orders them
the way the game exposes them: before launching (sync, validate, log), whether
it loads at all (`tiv game-log`, with the note that a log predating the sync
means you have not relaunched), the research list (a table of symptoms mapped
to the rule that owns each), the tooltips (weapon rungs should grow with depth;
`+0%` means a specifier mismatch), and what the AI does with the tree.

It ends with a "what changed in this build" table, because that is the part that
goes stale and stops being read.

Backlog #39 records the design for spec-driven content families (the v3
answer): a budget query over peers, a spec, a set-level gate, and only then the
existing `describe`/`apply` path.

Notes row 93.

## v2.53.0 — 2026-11-29

The rename queue can see `N12`.

`describe --rename` asks which shipped names break a rule, and it asked only
`style.check_name` — which takes the name and the facts, not the entry's
effects, so a name that is its own bonus's label was invisible to it. The queue
now asks `style.effect_label_clash`, which is where the comparison moved —
`Context.grade` calls it too, so the rule is decided once and a caller
without a `Context` (the queue is one) can still ask it.

That puts seven entries in the queue, and finds three more that fail `N5`
(`280mm Flux Powered LIPC Autocannons`, `CP Maintenance Mastery`, `Galactic CP
Capacity` — acronyms the game's own vocabulary is where `N5` looks for them).

## v2.52.0 — 2026-11-29

`N12`: a name may describe an outcome, it may not be the bonus's own label.

Seven entries are named after the effect underneath them — `Project_Celestial_
Forge` is "Ship Laser Damage", `Project_Orbital_Drill_Array` is "Particle Laser
Damage", `Project_Advanced_Armament_Technology` is "Shipboard Magnetic Damage",
plus `Project_Laser_Cutting_Cannons`, `Project_Galactic_Ore_Harvest`,
`Project_Planetary_Prospector` and `Project_Spoils_Priority`.

The cost of that is not dull prose, it is drift: a name taken from an effect
follows the effect when the effect moves. That is exactly how five projects came
to be called "Magnetic Weapons Damage" while granting laser damage, which took
the whole v2.44.0 pass to untangle.

`N12` reads the entry's own `affects`, folds both sides, and spells out the
shorthand the effect contexts abbreviate (`shipboard` → `ship`, `mag` →
`magnetic`, `conv` → `conventional`) — without that last part "Shipboard
Magnetic Damage" misses "Ship Mag Damage". The rule is deliberately narrow: it
is the *label of the bonus*, not statistics in general, so "Asteroid Yield",
"Aristocratic Yield" and "Administrative Efficiency" stay unflagged.

The seven themselves are re-drafted separately; the rule is what stops the next
drafting pass producing more of them.

Notes row 91.

## v2.51.0 — 2026-11-29

The two oversized station lasers are gone, and the reason they failed is
written down.

`2048cmBaseVioletLaserCannon` and `4096cmBaseVioletLaserCannon` were an attempt
at a weapon only a large planetary defense station could carry: 500 and 1,000
MJ, and a mass pushed to 9.5 and 14.5 million tons to keep the AI from fitting
them to hulls. It did not work in game. The 4096 cm one still declared the ship
mount `FourHull`, so it was fittable to a hull at all, and mass alone does not
dissuade the design AI. Both are deleted with their localization, and with the
two projects whose only job was to unlock them (9,000 and 32,000 research, no
effects): 10 entries of dead weight.

What they were for is still wanted — a laser too large for a ship, mounted on
the T4/T5 defense stations the mod never got to build — so that is backlog #37,
with the two failed mechanisms recorded so v3 does not repeat them.

The mod now ships 1,137 projects (1,126 of its own plus the 11 base overrides);
`docs/MODULES.md` and the queue test carry the new count.

Notes row 90.

## v2.50.0 — 2026-11-29

The early point-defense stopgap is a real entry now, and two name collisions
are gone.

`Project_PointDefenseArray_T0` exists because a 10%-speed game hands the
factions warships long before the first real Point Defense Array can be
researched, which left every early base and mine to be picked off by a single
raider. The project was already cheap, already had one prerequisite
(`OrbitalShipbuilding`) and the module it unlocks already sits at a quarter of
the base array's strength — but it displayed the *base project's* name ("Point
Defense Array"), it only rolled for availability (`initialUnlockChance: 0`,
`deltaUnlockChance: 50`, so it could simply never appear), and its description
promised an automatic upgrade the module does not have.

It now reads **"Early Point Defense Array"**, is offered outright at 100%, and
its prose says what it is: a stopgap that makes an undefended hab a bad trade
for a lone raider, and the draft the full array is developed from.

The rename map was refusing on three entries. One was that name; the other two
were pairs whose names fold together — `AquaGenesis`/`Aqua Genesis` and
`XenoCognition`/`Xeno-Cognition`. Neither pair is a ladder: they are two of
thirty-one water-mining projects and two of twenty research-boost projects. The
compressed spelling lost in both cases, to "Genesis Waterworks" and "Xeno
Cognition Archive", because every neighbour in both families is written as
words.

`tiv rename-datanames` also learnt that an apostrophe is part of a word, not a
separator, so "Citizen's Accord" becomes `Project_CitizensAccord` rather than
`CitizenSAccord` — 19 entries carry one.

Notes row 89.

## v2.49.0 — 2026-11-29

The rename tool, and the three entries it refuses to rename.

`tiv rename-datanames` builds the #31 migration map: every mod project and tech
renamed from its display name — the name the player, the wiki and the bug
report use — plus every `prereqs` and `requiredProjectName` that points at one.
It writes nothing yet, on purpose.

Measured on the real data: **1,153 entries** (1,128 projects, 25 techs), 250
`prereqs` sites, 207 `requiredProjectName` sites, 3,400-odd `.en` keys. The 11
base-game overrides are left alone with a printed reason: their `dataName` *is*
the override key, so renaming one would stop overriding and silently add a
duplicate entry. That also settles #33 — an override keeps its base name and
therefore inherits the base display name, which is correct, so no explicit
`displayName` is needed.

It refuses to rename three entries, and they are not migration problems but
pre-existing defects the map surfaced:

| entry | display name | what it is |
|---|---|---|
| `Project_AquaGenesis` / `Project_Aqua_Genesis` | "AquaGenesis" / "Aqua Genesis" | one name after folding case and spacing: a duplicate row in the research list, and a water-mining ladder pair (`_lvl4` vs `_lvl1`) |
| `Project_XenoCognition` / `Project_Xeno_Cognition` | "XenoCognition" / "Xeno-Cognition" | the same duplicate, a research-boost pair |
| `Project_PointDefenseArray_T0` | "Point Defense Array" | 100 research cost, **zero effects**, and a display name the base game uses for a hab module |

`backup/reviews-20261129.tar.gz` (2.6 MB, 2,287 entries) is the draft chain
snapshot, taken before any rename can invalidate the names it refers to;
`backup/README.md` and `tiv backup` now know the `reviews-<date>.tar.gz`
pattern.

Notes row 88.

## v2.48.0 — 2026-11-29

Deslop can see a cliché that stands alone.

`cliche_problems` grouped drafts by opening and flagged a group only when it
held twenty entries, counted **within one run**. A run holds sixteen, so a
small repair pass could never fire: two runs reported "nothing to repair" while
seven of their descriptions opened "We have spent …", "The work is …" or "We
refine …".

The phrase list is the measurement — the eight phrases account for 312 of the
1,139 shipped descriptions and 0 of the base game's 60 — so the entry no longer
needs company to be a defect. The 300-entry pass already in flight is
unaffected; these seven are queued behind it.

Notes row 87.

### v2 close-out scope (decided this session)

The 2.x series closes with the save-breaking work, so that v3 starts clean:
#31 (`dataName` migration), #33 (`displayName` for the 11 inherited overrides)
and #32 (peer-level balance audit) are in, plus the finishing text work (#34,
#28(b)). Deferred to v3: #20-#22 (missile variants, MRK 1-3 ETC guns,
tech-tree moves) and #35(c), the overall weapon-damage power level — the mod is
deliberately a research-triage game, so the ceiling is a v3 balance subject
with #32's tooling behind it.

## v2.47.0 — 2026-11-29

`friendlyName` and the display name were one entry apart for 217 entries.

`apply` edits template JSON by line: it finds an entry's block and rewrites the
field inside it. A block was defined as starting at its `dataName` line, and
some blocks put `friendlyName` *above* `dataName` — so that entry's name fell
outside its own span and inside the span of the entry above it. Every write for
those entries landed one entry up. `Project_JitterStreamBattery_I` shipped with
`"friendlyName": "Light Ion Battery - Rapid Fire"`, its neighbour's name.

Nothing was broken for players — the game shows `displayName`, which was always
correct — but the field is what a maintainer greps, so searching the data for a
name the game displays found nothing (backlog #28).

The span now opens at the entry's brace, and an inserted property goes after
`dataName` with the comma rule applied in both directions (a property that ends
a block takes no comma and gives one to the line above). 217 entries were
re-applied through the fixed path; the `.en` files are byte-identical, so no
player-visible text moved.

Two tests hold it: a two-block fixture whose first block opens with
`friendlyName` (the shape that was broken), and an integrity check that every
`friendlyName` in `Mods/` equals its `TI<Template>.displayName.<dataName>` key —
1,369 entries, 0 mismatches. `tiv find` no longer reports the mismatch for the
`HidingInPlainSight` family, which is why its test now asserts the flag's
absence there.

Notes row 86; backlog #28(a) is closed.

## v2.46.0 — 2026-11-29

The weapon-damage curve has a slope now.

v2.45.0 put each family's rungs in reach order but could not change the shape:
the rung sets were top-heavy (19 of 22 laser grants were +20%), so lasers hit
their ceiling at 14.7k of reach and still gave +20% at 408k.

`cost_to_reach` is now cut into bands at **10k / 50k / 150k / 300k**, and a
band's bonus is **twice** the band below it. The multiplier is fitted per
family so the family's stack is what it was — banding alone, without the fit,
cost the three shallow families 60-85% of their power (backlog #35(f)). Every
family lands within 1.3% of its shipped total:

| family | ladder (band 1 → 5) | was | now |
|---|---|---|---|
| Conv Missiles | +4/+8/+15/+30 | ×40.28 | ×40.79 |
| Ship Lasers | +6/+11/+23/+46/+91 | ×44.08 | ×44.05 |
| Particle Lasers | +4/+8/+16/+33/+66 | ×45.48 | ×45.25 |
| Magnetic Weapons | +3/+6/+12/+23/+46 | ×47.77 | ×48.25 |

A shallow grant now pays less than it did and the endgame pays far more:
`Project_Quantum_Forge` (3,829 of reach) drops to +3%, while
`Project_Focused_Beams` (408,861) and the four deepest magnetic projects carry
+91% and +46%.

18 rungs were created (`Effect_ShipLaserDamage91`, `Effect_ShipMagDamage46`, …)
with localization lines, and the 15 that nothing uses were retired with theirs
— including magnetic's hand-made `Effect_ShipMagDamage_lvl4` (+50%), which the
fitted ladder replaces with +46%. The mod now ships no unused weapon-damage
rung at all, which closes backlog #35(e).

The command is a fixed point: a second `--write` finds nothing to do and does
not rewrite a file. Tests hold the band→rung rule, the doubling ratio, the four
totals, and the bare-run write guard.

Notes row 85.

## v2.45.0 — 2026-11-29

The rung a weapon-damage bonus sits on is now decided by when it is earned.

`Project_Advanced_Convoy_Missiles` granted +20% at 6,819 of prerequisite cost
while `Project_Kinetic_Cascade` granted +10% at depth 11: a player who had
spent 300k on a chain and one who had spent 7k got the same weapon bonus, and
sometimes the deeper one got less. That was true of missiles, particle and
laser damage alike — magnetic was the only family that had been banded
(v2.43.0, by hand).

`tiv analyze-weapon-depth` states the rule and enforces it: a family's grants
are ordered by `cost_to_reach`, and the family's own rungs are handed out in
that order. The *set* of rungs is unchanged, so every family total is
unchanged (missiles ×40.28, lasers ×44.08, particle ×45.48, magnetic ×47.77)
and no project gains power it did not already have — only which project
carries which rung moves. 33 projects were reassigned.

Magnetic comes out of the pass untouched, which is the test that the rule
reproduces the assignment it was written from: the hand banding of v2.43.0/
v2.44.0 and this rule agree exactly.

`tests/test_weapon_depth.py` holds the invariant (no grant may pay less than a
shallower one), holds the bare run to writing nothing, holds `--write` to
being idempotent on the shipped data, and pins the four family totals.

What this does *not* do is make the curve steep: the families' rung sets are
top-heavy (nineteen of the twenty-two laser grants are +20%, so lasers reach
their ceiling at 14.7k of reach and stay there to 408k). Turning that plateau
into a slope means changing a family total, which is a balance decision and is
recorded in backlog #35(f) with the measured options.

Notes row 84.

## v2.44.0 — 2026-11-29

Five projects stop pretending to be magnetic weapons.

**`Project_Laser_Cutting_Cannons` was called "Magnetic Weapons Damage"** — the
drafting pass had named it after its effect, and the effect was wrong. Four more
were the same: `Plasma_Pulse_Turrets`, `Ion_Pulse_Weaponry`, `Focused_Lance` and
`Galactic_Triage_Beacon` all granted `ShipMagDamage`, which is why a laser
project read as a magnetic one.

Three of those are literally weapon types, so they moved to the family that
matches their name and their position (`cost_to_reach`), using the ladders the
mod already ships: the three particle weapons to `ParticleLaserDamage5` (+5%),
the laser one to `ShipLaserDamage` (+10%). The beacon is not a weapon at all, so
it now grants `Effect_SurvivabilityUpgrades` (ships take 5% less damage).

Magnetic re-bands over its remaining 25 grants — under 25k +5%, under 150k +10%,
under 350k +20%, beyond +50% — and the four deepest projects in the mod
(361k–736k of reach) carry that +50%. All four families now sit in one band:
**magnetic ×47.77, particle ×45.48, lasers ×44.08, missiles ×40.28.**

Six magnetic effects were orphaned by the change and removed with their
localization lines (`ShipMagDamage3`, `_lvl1`, `_lvl2`, `_lvl3`, `_lvl5`,
`_lvl6`). The 3%/5%/15% variants of the other families were left in place: they
are what the same banding pass will need. The five projects were re-drafted so
their names and prose match what they actually do.

Notes row 83.

## v2.43.0 — 2026-11-29

A bonus should arrive when the player has earned it, not just cost a lot.

**The v2.42.0 split sorted grants by their own `researchCost`, which is not when
they arrive.** Measured by `cost_to_reach` — the cumulative cost of the
prerequisites, i.e. what the player must actually spend before the project is
offered — the result was inverted: `Project_Voidstrike_Protocol` handed out
+20% after 34,563 of reach while `Project_Orbital_Annihilator` gave +10% after
207,196, and the deepest project in the mod (+735,775) gave the same +20% as one
at 34,563.

Magnetic is now banded on reach, so the percentage climbs with the tree:

| cost-to-reach | bonus | grants |
|---|---|---|
| under 25,000 | +5% | 10 |
| 25,000-150,000 | +10% | 10 |
| 150,000-350,000 | +20% | 6 |
| 350,000 and beyond | +35% | 4 (the four PhasedCoilshell endgame projects) |

**×41.90** against missiles ×40.28, particle ×39.29, lasers ×40.08 — the same
family band as before, but now every step up is earned rather than assigned.

The same inversion exists in the other three families (`Advanced_Convoy_Missiles`
gives +20% at 6,819 of reach; `Kinetic_Cascade` gives +10% at depth 11) and is
recorded in #35 rather than changed, since the user asked for magnetic first.

Notes row 82.

## v2.42.0 — 2026-11-29

Magnetic damage now pays for itself, and lands on its family's band.

**Magnetic damage stacked to ×220.77 across 30 projects while missiles, particle
and lasers sat at ×40** — and the excess was not the damage ladder. Splitting the
context: the nine ladder grants (the five `Project_ShipMagDamage_lvl` steps and
four PhasedCoilshell projects) reach **×34.97 by themselves**, i.e. already at
the sibling families' level; the 21 flat grants were **×6.31 of pure excess**,
each project handing out the same +10% whether it cost 416 or 26,313.

The user's decision: fit magnetic to the band the other space weapons already
occupy rather than keep a ladder nobody else has. The 30 grants are now
cost-sorted — **19 cheapest at +10%, 11 dearest at +20%**, with
`Effect_ShipMagDamage20` added because the shipped ladder had no 1.2 step.
Result: **×45.44** against missiles ×40.28, particle ×39.29, lasers ×40.08, and
no project added or removed.

Left open in #35: five grants are thematically wrong (`Laser Cutting Cannons`
and `Plasma Pulse Turrets` among them), eight mod effects are now unused, and no
family has been pulled toward the base game's own single +10% ceiling.

Notes row 81.

## v2.41.0 — 2026-11-29

Two ledger items, one measured with the mod's own effect tool.

**#34 parks the 305 cliché description openings.** The fix exists
(`describe --repair --deslop`, ~5-6 h of endpoint); the user parked it rather
than dropping it, so the measurement and the reason it is deliberately not a
gate rule are recorded where the next session will find them.

**#35 is the magnetic-damage finding, measured with
`scripts/analysis/analyze_all_effects.py` plus a cost join.** The three
identical projects that prompted it are three of **30 grants stacking to
×220.77** in one context (missiles ×40, lasers ×40, particle ×39 for scale), and
the mod already ships a nine-step effect ladder that five dedicated projects
walk in cost order. The defect is the 18 projects granting a flat +10% whether
they cost 660 or 26,313. Banding proposed, not applied: it changes how the mod
plays and the ladder itself dominates the stack.

Notes row 80.

## v2.40.0 — 2026-11-29

Nine rungs the rule could not see, and four it could.

**The rung rule only recognised a separator, so `QuantumCoreFissionReactorI` —
roman numeral closed up against the name — was not a rung at all**, and nine
shipped entries kept `I`/`II`/`III` styling. `VII`/`VIII`/`IX`/`X` were
missing from the numeral table for the same reason. Both are in `LADDER` now:
154 rungs, every one carrying its Arabic `Mk` mark, and the four hardware
entries that the wider rule then flagged were re-drafted.

Verified on the written data: **0 'Maelstrom', 0 'Tier', 0 quoted nicknames,
0 roman suffixes, 0 duplicate names within a project or tech**, 1,383 entries
applied, all 17 templates parse, `tiv validate` and `tiv loc` clean.

Notes row 79.

## v2.39.0 — 2026-11-29

Phase A lands: 1,383 entries rewritten from their own facts.

Every player-visible name, summary and description the mod authors is now
written from the entry's own graph position, hardware stats and effect lines
rather than by the 2B-parameter model that produced the originals in 2023.
`apply` wrote **39 new localization lines, replaced 2,934 and left 957 alone**,
plus 1,346 inline template descriptions and 1,365 `friendlyName`s.

Three things had to be right first, and each was found by the door refusing to
write: a project may carry its own hardware item's name, a rung's mark comes
from its dataName, and `apply` parses every template before it writes (v2.37.0,
v2.38.0). The first attempt wrote 30 unloadable files and reported success; the
snapshot and git both held the originals.

**Not in this release, deliberately:** the 305 descriptions that open with a
cliché ("We refine the …") — that is an opt-in repair pass, ~5-6h of endpoint
time, and the user has not called it. The `dataName` migration (#31) and the
balance audit (#32) are Phase B.

Numbers, and what was refused, in notes rows 77-78.

## v2.38.0 — 2026-11-29

The apply wrote thirty templates the game could not load.

**The first real write produced invalid JSON in 30 of 30 template files and
reported success.** Every edited field got a trailing comma, so an entry's last
property ended `...,` before `}` — and nothing checked the output. `tiv
validate` found it immediately afterwards; the snapshot and git both held the
originals, so nothing was lost.

Three cases were wrong, all about commas:

* **replacing** the last property appended a comma the line did not have;
* **adding** an absent `description` inserted it *before* the block's opening
  brace instead of after `dataName`;
* **removing** a property left its predecessor's comma dangling before `}`.

`set_json_field` keeps whatever separator the line already carried, inserts a
new field after `dataName`, and heals the dangling comma on removal. `apply
--write` now parses every template it is about to write and refuses to write
anything if one does not load — the failure of this release was not the bug, it
was reporting success.

Notes row 76.

## v2.37.0 — 2026-11-29

Three false refusals at the door, each one our own rule.

**A project was refused for carrying its own gun's name.** `Hypervelocity Kinetic
Cannon Mk2` collided with the *hardware item* of the same name — the pairing the
base game uses in 214 of 246 single-hardware projects. The runner's taken-name
registry is now per kind, like `name_collision` and the reviewer.

**22 rungs were refused for what the mod already shipped**: `Twinspire Mk I`,
`Cascade Extraction Metals IV`, `Proto Plasma Array Mk5 - Advanced Targeting`.
The mark is data, so `apply --derive-rungs` strips a trailing clause or ordinal
and appends the `Mk<N>` the dataName asks for, printing every change. Hardware
is excluded: it puts its type after the mark (`Twinspire Mk1 Hull`), so where
the mark goes is not derivable from a suffix.

**Five drafts kept "Maelstrom" because the prompt told them to keep a name that
matched the mechanics.** `style-v20` states that the nickname is retired and
that this is the one case where the shipped name must change.

Notes row 75.

## v2.36.0 — 2026-11-29

A retired nickname, and a repair that hits only what it was aimed at.

**"Maelstrom" is retired.** It was the one nickname the author could not place,
and it had spread to 18 places — a name (`Resonant Maelstrom Turret`), a quoted
marketing nickname (`Hypervelocity Kinetic Cannon "Maelstrom"`) and prose. `N11`
now refuses it in any field, so a later run cannot quietly reintroduce it.

**`--only` did nothing useful until it filtered before `--limit`.** Repairing 52
stranded rungs reported "nothing pending" for most of them: the limit sliced the
alphabetical rejected list first, and the wanted names fell outside it. The
filter now runs first, which is what makes a rule change affordable — a stranded
entry is one call, not a re-draft of the run it sits in.

Notes row 72, row 73.

## v2.35.0 — 2026-11-29

A rung's number lives in the data, so the writer does not choose it.

**161 ladder steps had drafted themselves into four marker styles at once**:
98 Arabic (`Cascade Extraction: Metals Mk3`), 32 roman (`… Metals IV`), 29
with no mark at all (`Cascade Metal Processing`), and two
`Resonant Maelstrom Turret. Version Three`. That mixture is the inconsistency
players report about this mod, and it is not a writing problem — the rung
number is recorded in the dataName (`_T3`, `_lvl2`, `_Mk_II`, `_Three`).

The rung is therefore a data rule, like the hardware name: `name_rule` now
returns `{"kind": "ladder", "mark": "Mk3"}` for project, tech and hardware
rungs (rung 0 stays unmarked — the base game's first tier carries no
designation), the prompts state the required mark, and `N10` refuses a name
that does not end with it. 80 entries draft against that rule today.

Notes row 71.

## v2.34.0 — 2026-11-29

The repair pass and the drafting pass must refuse the same names.

**Seeding the chain (`v2.33.0`) fixed drafting but not repair: five collisions
were refused, and the repair run announced "1 of 1 rejected".** `plan_repair`
re-graded with `Context.recheck`, which compares a draft against *shipped*
text — the seeded registry was checked only by the live gate. So the four
entries whose names another run already owned looked clean to the selector and
were left stranded between "refused at the door" and "nothing to repair".

This is the v2.29.0 defect in a second place: two code paths deciding the same
question. `rejected_with_reasons` now takes the same `taken` registry the
drafting gate uses, so a name owned outside the run is an `N9` rejection to the
repair selector too — and the message names the owner, which is what the model
needs in order to move.

Notes row 70.

## v2.33.0 — 2026-11-29

The door can see one entry's name; only the chain can see two.

**Eleven drafts were refused at the door for names that collide with another
draft, not with shipped text** — `Project_Resource_Focus` and
`Project_Material_Focus` both came back "Economy Investment Focus" from
separate runs, `Project_Hull_Reinforcement` (effect: shipboard magnetic weapons
+10% damage) came back "Shipboard Magnetic Damage" which
`Project_Advanced_Armament_Technology` already owns, and two rungs of the
Cascade ladder answered with the same name.

A run can only see the names *it* drafted, so nothing in the drafting path knew
these were taken — the refusal appeared much later, at `apply`. `describe
--taken-from RUN` seeds that registry from other runs (repeatable, so a chain
can be passed whole) and `--avoid NAME` forces a single name out of bounds. A
collision is then an `N9` failure at drafting time, with the entry that owns
the name in the message, which is what `--repair` needs to fix it.

Notes row 69.

## v2.32.0 — 2026-11-29

A stale verdict must not cost a re-draft.

**Fixing `T2` cleared 163 of the 164 hardware failures at once, and the resume
command had no way to know.** It would have paid the model to rewrite 163
entries the fixed gate already accepts — and a second draft is not the first,
so the batch would have drifted away from names that were correct.

`describe --regrade` re-grades every recorded failure with today's rules
before a resume decides what is pending, and accepts the ones that now pass.
The failure is kept as evidence: the item records `regrade.cleared` (the rules
that were failing) and the timestamp, so "the gate moved" never looks like
"the batch always passed".

Measured on `reviews/20261129T070911Z`: 163 recovered, 1 genuine `T4` and 55
never attempted.

Notes row 68.

## v2.31.0 — 2026-11-29

A hardpoint count is a name, not an invented figure.

**67 of the first 164 hardware drafts failed `T2` — "displayName states
number(s) absent from the facts" — and every one of them for keeping the count
its shipped name already carries.** `PebbleBedTorchx1` … `x6`,
`QuantumFluxAccelerator_Mk5x1` … `Mk6x6`: the `xN` is a hardpoint count, and it
scales the machine it counts (450 kN, 900 kN, 2.7 MN; 88,128 N against 528,768 N
for six). `T2` was reading a truthfully-named drive as a spec sheet.

`DESIGNATION` already exempts `Mk1`/`Mk2` for exactly this reason, so `x1`..`x6`
joins it, including the closed-up `Mk4x5` spelling that survived `Mk`-stripping
as a bare `x5`. The allowance is narrow: a figure that is not a label
("Pebble Bed Torch 4000") still fails, and a test pins both sides.

Notes row 67.

## v2.30.0 — 2026-11-28

A dead proxy must not eat the batch.

**The backend moved from nginx to envoy mid-run, and every call came back
`HTTP 504: upstream request timeout` at exactly 15.0 s** — envoy's default HTTP
route timeout is 15 s, and these generations take 40-60 s. A trivial probe
answered normally, which is what made it look like a model problem for a few
minutes. 186 hardware entries were burned before the pattern was obvious.

The waste was not only time. Each failed call counts toward `MAX_ATTEMPTS=3`, so
the outage left one entry retired and nineteen one failure away from it — work
that would have succeeded an hour later was being permanently disqualified.

Two defences, both learned from that:

* `--max-errors N` (default 5) stops the run after N consecutive transport
  errors, prints the last error, and exits non-zero. A healthy run never sees
  three in a row.
* `--retry-exhausted` resets the attempt counter for entries an outage retired,
  because an entry killed by a 504 did not fail the gate. Without it, the
  correct response to an outage ("try again later") is impossible.

Notes row 66.

## v2.29.0 — 2026-11-28

One gate, one place, before the hardware batch could waste the afternoon.

**Five correct hardware entries failed the moment the batch started.** `S1`
("summary is empty") and `D2` ("description 118 characters outside 250-1200")
on "140mm Tungsten Autocannon — Hull-mounted autocannon firing tungsten rounds
at high velocity", which is almost exactly the base game's own shape for a gun.
The cause was two copies of the shape decision: the hardware rules had been
added to `recheck` but not to the live gate, so the run judged hardware as a
project while the reviewer judged it as hardware.

`Context.grade()` is now the only place those flags are decided — summary
required or not, one line or 2-3 paragraphs — and the runner, `recheck` and
`apply` all call it. A test grades one draft both ways and asserts they agree,
because a divergence between what a run records and what the reviewer computes
is invisible until it costs a batch.

Notes row 65.

## v2.28.0 — 2026-11-28

The batch finished, and it reads like one author.

**305 of 1,011 descriptions open with one of six phrases**: "We refine the …"
(99), "We have spent …" (75), "The work is …" (56), "We have tuned …" (30),
"We are not …" (24), "The work builds …" (21). The base game opens **0 of 60**
descriptions with any of them, so this is not house style, it is a habit of one
model over one night — exactly the "one author on one afternoon" complaint this
phase exists to answer, and invisible to a gate that judges one entry at a time.

Three pieces, deliberately separated by cost:

* `review --openings N` measures it — which phrases, how many, and with `--md`
  the entries themselves.
* `describe --repair --deslop` fixes it through the machinery that already
  exists: the cliché becomes a synthesised `S6` reason naming the phrase and how
  many peers share it. It fires only at 20+ entries, because one sentence
  opening "We refine the …" is a sentence.
* The prompt now carries the measured list with its counts, so a new run starts
  varied instead of inheriting the habit.

It is *not* a gate rule: that would refuse a quarter of the batch at the door
over a judgement call, and re-drafting 305 entries costs 5-6 hours of the
endpoint. That decision belongs to the reviewer, with the number in hand.

Notes row 64.

## v2.27.0 — 2026-11-28

The ladders needed a number, and the tier rule had taken it away.

**Twelve of twenty-two failures in the first 424 entries were `N9`, and they
were one shape**: `Project_FissilesHarvesterOptimization_L2` through `L6` all
came back as "Heuristic Fissile Optimization". The bundle lists those siblings,
so the model could see the conflict — but the only thing telling the six steps
apart was the `L` number, which an earlier rule forbids translating into a name
("a T3 suffix is a tier marker: never put it in the display name"). The rule was
right about `Tier 3` and wrong about the need to distinguish steps at all.

**Measured**: 106 projects sit in 21 ladders of six steps. The base game's own
way of numbering successive models is `Mk1`/`Mk2` (48 of 70 magnetic gun names),
which the gate already treats as a designation rather than a statistic. So the
prompt now says: keep the core name and add `Mk2`, `Mk3`, …; never "Tier 3",
never a bare "L3"; and if the family block shows a sibling already carrying the
name you were about to write, that difference is the one to show. Re-running the
failures: **4 of 4 pass**, as "Heuristic Fissile Optimization Mk3" and "Mk4".

Notes row 63.

## v2.26.0 — 2026-11-28

One word boundary, and the gate stops failing correct prose.

**`T1` banned the substring "the model", so it failed "the heuristic models
weigh the character of a vein".** The rule exists to stop a model talking about
itself, not to police the English plural; it now matches whole words. That was
one of four `T1` failures in the first 209 bulk entries, alongside three
genuine "this project" slips — a 2% residual, and the opposite of the failure
mode that made the first twelve entries all fail.

**The run state is worth recording**: 204 of 209 passing, 0 transport errors,
descriptions at median 603 characters (373-962), openings 141 noun-phrase / 68
first-person against the base game's 77/23, and names 164 kept / 5 decided by
the data / 40 changed. The prose half of this phase is behaving; the naming
half is conservative, which is the argument for the targeted `--rename` pass
rather than a stronger standing instruction.

Notes row 62.

## v2.25.0 — 2026-11-28

Item #30 says where the work actually stands.

The phase now has a shape that survives a session boundary: what is in scope
(1,139 projects, 25 techs, 219 hardware; effects validated rather than
rewritten), which run is moving (`20261128T170334Z`, resumable with
`--status`), what comes after it (repair, hardware batch, its repair, the
reference table, one `apply` of the whole chain), and which residue a reviewer
should look at in that table. Nothing here is new tooling — it is the handover
the next session needs to resume without re-deriving the plan.

## v2.24.0 — 2026-11-28

Hardware joins the pass, and a contradiction in the prompt is what was failing
the run.

**Eleven of twelve entries in the first bulk minutes failed `T4`, and the
prompt was the cause.** One line said "its stats are the only numbers you may
repeat, and only exactly as given"; another said never write a number. The model
resolved it the wrong way and copied stat lines — "The salvo is 16 shots, with a
magazine of 12000 rounds, ammo mass 2.6 kg". Removing the permission and saying
what the stats are *for* turned the same three entries from 3 failures into 3
passes. The batch was stopped, fixed and resumed rather than allowed to spend
three hours producing the same defect.

**Hardware is now in scope**, and it is not shaped like a project: 219 entries
(guns, drives, hab modules, lasers, plasma, power plants, hulls, armour,
radiators, heat sinks, missiles) get their own prompt, their own bundle — the
item's stats, the project that unlocks it, its sibling models — and their own
gate shape. Measured from the base game: a hardware description is **one
sentence, median 81 characters**, 0 of 233 gun descriptions use paragraph
breaks, and successive models are `Mk1`/`Mk2`, never "Version Two". So `D2`/`D3`
switch to a 40-240 character single-line shape, `S1` is skipped (hardware shows
no summary), and `Mk`+digit counts as a designation, not a statistic — which
also stops `Heavy Railgun Battery Mk2` failing `T2`.

Effects are deliberately **not** rewritten: 112 of 115 mod effect lines are
tooltip text built from `{N}` specifiers and sprite markup ("-Mines use
heuristic processes and will mine {3} more <sprite name=\"water\">"), where an
LLM can only break the numbers the game fills in. Three lines carry stray prose
and will be fixed by hand.

Notes row 61.

## v2.23.0 — 2026-11-28

A table to grep, and the text the drafts were missing.

**`tiv reference` is the reference point.** One row per entry the mod defines —
1,139 projects, 25 techs, 115 effects, 219 pieces of hardware — with kind,
dataName, display name, summary, description, what the name *was*, its length
and its flags: `--out reviews/reference.tsv` to keep, `--grep` to search it,
`--md` for a name-only view. Reading 1,498 rows is how a phase ends: the
problems worth fixing are the ones visible across entries, and prose that reads
fine one draft at a time can repeat itself across a family.

**`--where TEXT` answers "did we catch all of it".** A rename is not done when
the display name changes; it is done when nothing still says the old one.
`tiv reference --where Maelstrom` finds 73 places, and that immediately found a
hole: every template JSON carries its own `friendlyName` (1,139 project
entries) and 23 carry an inline `description`, so a `.en`-only write would have
left "an ancient weapon of unbridled rage" in the file a reader opens first.
`apply` now edits both, by line, deleting a key rather than writing an empty
string.

**Uniqueness is within a kind.** The mod gives a technology and the project
that unlocks it the same name on purpose — three `Quantum Cascade Drive
Mk I/II/III` pairs ship that way — so a cross-kind rule refused renames the mod
has always done. Within a kind it has no duplicates at all. `N9`,
`Context.name_collision`, `style.duplicate_names` and the door check now all
compare inside one kind.

Notes rows 59 and 60.

## v2.22.0 — 2026-11-28

`apply` learns to read a chain, and to check the set it is about to write.

**A finished batch is not one run.** The sample, its repair, the rename pass and
its two repairs are five runs, and the final text for one entry can live in any
of them. `apply --run A --run B` now merges them: the newest accepted draft
wins, and a newer *failure* never erases an older pass (the model's second
attempt is not always its better one).

**Grading by the recorded verdict was wrong in both directions.** The first dry
run refused `ProtoPlasmaCannon_Model01` for a `T4` that today's gate no longer
raises, and refused four `QuantumCascadeDrive` renames for "colliding" with
siblings that are being renamed in the same write. `apply` now grades with
today's rules, ignores `N9` — which it replaces — and checks uniqueness over the
whole write with `duplicate_drafts`: exactly one row may take a name, the later
collision is refused by name, and the rest still lands.

With that, the day's work is 112 entries: 12 new lines, 277 replaced, 47
unchanged, no collisions. Notes row 58.

## v2.21.0 — 2026-11-28

The repair queue could not see the collisions the gate was making.

**A repair run of 20 fixed 15 and left five the queue could never have
found.** `rejected_items` graded each draft with the shipped-name check only,
while the live gate also compares against the names drafted so far in the same
run. `tiv review --recheck` computed both and reported 20 failures; the runner
saw four. The rule is now one pure function — `style.duplicate_names` — used by
both, and it blames only the later entry of a pair, so a repair asks one of two
duplicates to move rather than telling both (which would make them swap names
until the attempts ran out).

**A tier in the dataName is not a name.** Three Cascade Extraction entries came
back as "… Water Tier V": the dataName ends in `T5`, and the model translated
bookkeeping into prose. The prompt now says that a `T3`/`T6` suffix is the tree's
position, not part of the name (`style-v15`), while hardware keeps its own
designation.

**`(errors on last attempt: N)` was counting gate failures.** A status line
that conflates "the endpoint refused" with "the gate said no" sends the reader
looking for a server problem that does not exist; it now says `failed`.

Notes row 57.

## v2.20.0 — 2026-11-28

Three entries, one name.

**The rename pass renamed "CP Efficiency Enhancer", "CP Maintenance
Specialist" and "Advanced CP Maintenance" to the same thing: "Control Point
Capacity".** Every draft is checked against the names that are *shipped*, and
none of those three were shipped as "Control Point Capacity" — so each draft
was unique in isolation and a duplicate in the set. The mod ships 1,153 names
with 0 duplicates; the base game tolerates them (7 projects are called "Talent
Development"), which is why nothing had ever enforced this.

`N9` now refuses a name another entry already uses: against the shipped text
via `Context.name_collision`, and against every name drafted so far in the same
run via a registry the loop maintains. `review --recheck` reports the same
collisions for runs that finished before the rule existed, which is how these
three were found. `fold_name()` moved into `style.py` so the writer and the
reviewer compare names the same way (case, punctuation and spacing out).

Notes row 56.

## v2.19.0 — 2026-11-28

The default model was a name that answers nothing.

**58 calls, HTTP 500, 0.0 s each — the same bug class as v2.16.0, one layer
down.** `llm-config.yml` still named `qwen3.8-flash-next-iq3_s`, the proxy alias
that resolves to nothing while Inkling is the loaded model, and
`resolve_model()` returned `None` when no flag or run id supplied one. So a run
that did not name a model explicitly — a rename pass, a fresh `--new` — asked
for a model that is not installed, instantly, for every entry. The config now
names `inkling-2-mini-sq-10`, `DEFAULT_MODEL` agrees with it, and
`resolve_model()` returns the config default rather than `None` so the profile
lookup always has an id to look up.

**A default without a profile is a silent truncation.** The two models differ
by 16x in context and by the whole thinking level (Inkling: 16K, `low`; Qwen:
256K, `xhigh`). An id with no `profiles:` entry falls through to 24K/xhigh,
which on a 16K window truncates the answer instead of raising anything. There
is now a test: the configured default must carry its own measured settings.

Notes row 55.

## v2.18.0 — 2026-11-28

A rename pass that only touches names that need it, and chunked bulk runs.

**`describe --rename` re-drafts the names that break a rule today.** A rename
pass over all 1,153 entries would churn names that are fine — the model keeps
a name unless it is clearly wrong, which is why 42 of 69 sample names came back
unchanged. So the queue is built by auditing `Mods/` with `style.check_name()`
(the naming rules only, no prose noise): **58 shipped names fail one**, mostly
`N8` (`Tier 0`) and `N7` ("…Technology"), plus over-long `N4` and a few `N5`
acronyms. Each candidate is handed to the model as a rejected draft, with the
rule that rejected it quoted — the same machinery as `--repair`, aimed at names
that are already shipped instead of drafts from this morning.

**`--exclude RUN` keeps chunked runs honest.** The agreed shape for the bulk is
chunks of ~200, and rebuilding the queue from `--all` each time would re-draft
everything already finished. `exclude_recorded()` drops any entry that already
has a recorded result in a named run, so chunk two costs exactly what chunk two
should.

The prompt block also stopped quoting empty fields back at the model ("summary:
null") when a rename carries no summary: only what the entry actually answered.

## v2.17.0 — 2026-11-28

The 69-entry sample, written down where the next session will look.

`docs/CONTENT_PLAN.md` gains "First bulk sample": the two runs, what moved
between them, and the four things the sample settles — prose works, names are
mostly right by staying put, repair is cheap (12 of 13), and a verdict ages.
The concentrated naming problems are named and counted (33 `Tier` names, 4
ending in "Technology") so the fix is a targeted pass rather than a rewrite.

Item #30's handover now says where the work actually stands: the loop is
complete and proven, the remaining step is the full 1,128-entry bulk at ~47 s
per entry, resumable, followed by one repair pass and `tiv apply`.

## v2.16.0 — 2026-11-28

The repair pass, and the bug that made its first attempt look like a server
outage.

**Thirteen calls returned HTTP 500 in 0.0 s, and the cause was our own
default.** `--repair` resolved its model from `--model` or the fallback alias
(`qwen3.8-flash-next-iq3_s`, a proxy name the backend does not serve), not from
the run being repaired. So a repair of an Inkling run asked for a model that is
not installed, thirteen times, and the recorded error was "model call failed".
`resolve_model()` now prefers the source run's model; the flag still wins, and
the profile (thinking level, timeout, context budget) follows the resolved id.

**Repaired: 13 of 13, twelve on the first attempt.** The one holdout failed
`T4` for its own name — "Model 01" in the prose — which the `T4` allowance
missed because it used a length guard. It now uses a boundary guard: a
name token containing digits is stripped wherever it stands alone, so "Model
01" passes while "0.6 GW" in the same paragraph still fails. That is the whole
difference between a rule that protects prose and a rule that rubber-stamps it.

**The sweep result on 69 entries: 69 pass.** 14 names changed, 13 were decided
by the hardware rule, 42 kept their existing name — and reading those 42, most
are fine ("Academia Prime", "Bastion Protocols", "Asteroid Resonance"). The
naming complaint is real but it is concentrated: 33 `Tier` names, 4 names ending
in "Technology", a handful of odd keeps like "Certified 'Gigantuan' Siege
Optics". That is a targeted fix, not a reason to rename everything.

Notes row 54.

## v2.15.0 — 2026-11-28

The gate moved, so the queue is re-graded instead of remembered.

**A recorded verdict ages.** Two of the first forty-nine bulk entries passed
this morning and fail now: `N7` and `N8` did not exist when they were graded.
`tiv review --recheck` re-grades every stored draft with the current rules and
reports how many moved, and `describe --repair` now selects its queue the same
way — the model is handed *today's* complaints, not the ones its run recorded,
so a draft that passed `style-v12` and fails `style-v14` still gets repaired.

Without the context argument `rejected_items` falls back to the recorded
verdict, which is what the tests pin: one assertion for each behaviour, so the
fallback cannot silently become the default.

Residue on 49 finished entries, re-graded: **9 failures, 7 of them `T4` stat
dumps** — the model pasting hardware stats ("50m long and 64 tons", "magazine
of 400, cooldown of 45 seconds") into prose. One was a false positive that is
now gone (the own-name allowance), one is `N8`, one `N7`.

## v2.14.0 — 2026-11-28

The sweep of the first 39 bulk entries, turned into rules.

**`Tier` is our bookkeeping, not a thing in the world.** No base template names
anything by tier — 0 of 947 tech and project names, across all 72 `.en` files —
while this mod does it 33 times. `N8` rejects it. `Mk`/`MRK`+digit stays
allowed: it is ordinary in hardware names (48 of 70 base magnetic guns, 12 of 16
plasma weapons), so the problem was never the designation, it was the tier.

**`T4` was firing on the entry's own name.** "Micro Missile Bay MRK1" failed
because the prose echoed "MRK1" — a designation, like the "25mm" the rule
already allowed. A name token of three or more characters containing a digit is
now stripped before the digit scan; a real statistic in the same paragraph still
fails, which the test pins in both directions. This was one of two false
positives among 39 passes.

**The hardware name rule needed an escape hatch.** `name_rule` says to use the
suggested item name character for character, and the base game's item names
sometimes carry a template clause — "Automated Point Defense Array - only for
small autonomous bases or platforms." is 77 characters and ends in a full stop,
so the prompt insisted on a name the length rule rejects, forever. The prompt
now says to keep the core designation and drop the clause.

Residue after 39 entries: 8 failures, of which 7 were `T4` stat dumps in one
shape (hardware stats pasted into prose). That is what `--repair` is for, and it
is a single rule rather than a scatter.

Notes row 53.

## v2.13.0 — 2026-11-28

The first bulk entries show what the model will not fix on its own.

**A name ending in "Technology" is a tell, and now a rule.** Four entries into
the Inkling batch the model had kept every existing name, including "Advanced
Quantum Core Fission Reactor Technology". Measuring the base game settles
whether that is taste or evidence: it ends a *tech* name with "Technology" 0
times in 193, and a *project* name 1 time in 754 — against 2 of 25 and 2 of
1128 in the mod. So `N7` rejects it, the prompt says so in one line, and
"Advanced " as a prefix is left alone (15/193 base techs use it, 20/754 base
projects). `STYLE_VERSION` is `style-v13`; the run in flight keeps `style-v12`
in its manifest, which is why the version is recorded there at all.

**`tiv review` counts the residue by rule.** A batch-level tally of
`problems_by_rule` plus transport errors, in both the compact table and `--md`.
The question the sweep has to answer is "which rule is eating the retries",
and that is a count, not sixty-five paragraphs to read.

Notes row 52. One test pins `N7` in both directions: the trailing word fails,
usage in the middle of a name does not.

## v2.12.0 — 2026-11-28

The step where drafted text becomes the mod's text.

**`tiv apply` closes the loop.** `describe` writes to `reviews/` and nothing
else; this is the one command that changes what players read. It reads a run's
accepted entries, plans an exact line edit per field, and prints the plan — old
line, new line — before anything exists on disk. `--write` is required (the
command table refuses to run it without the flag), and the first write of the
day takes `backup/data-<date>.tar.gz` first, which is the name
`backup/README.md` allows and `tiv backup` audits. A per-run archive directory
would look tidier and would fail that check on the next sync.

**A missing description is a decision, not an omission.** The base game
describes 59 of 754 projects; the mod describes all 1128 with one boilerplate
paragraph each. So when a draft returns no description (`D0`), apply *removes*
the line instead of leaving the old text in place — otherwise the rewrite
would silently keep exactly the prose it is meant to replace.

**A gate failure is refused by name.** Applying a run that is still running is
normal, so entries with no recorded attempt are skipped quietly; entries that
recorded a failure are printed with their rules and left alone. Writing one
needs `--force`, which exists for a human override and not for a loop.

Four tests hold the guarantees: a dry run changes no byte and takes no
snapshot; a write replaces name and summary and deletes an emptied
description; the snapshot contains the file that was rewritten; a failed draft
leaves `Mods/` untouched. Item #30's handover is refreshed with the state of
the bulk runs.

## v2.11.0 — 2026-11-28

A redo that knows what it got wrong.

**The retry kept repeating the mistake, because it never saw the verdict.** An
entry that fails the gate is retried by `--new`/resume, but the model receives
the same prompt it already answered: on the Inkling batch, three of sixteen
failures were the same `T4` stat dump, and a blind re-roll reproduces it. The
gate knows exactly what broke, in words the model can act on, so `--repair` now
hands that back — the rule ids, the messages, and the previous answer quoted
field by field, with "fix exactly these problems and change nothing else".

**Repair reads the previous run, not the current one.** It takes the rejected
entries out of the latest run (`--run` to pick one), creates its own run for
them, and each item keeps a `history` of what it answered and what it broke,
plus an `attempt` counter. A passing entry is left alone: re-asking it spends a
call and hands the reviewer a second opinion nobody requested. Entries that
already burned all three attempts are skipped rather than looped.

Two tests pin the behaviour: the repair prompt must name the rule and quote the
offending sentence, and a clean run must queue nothing.

Notes row 51.

## v2.10.0 — 2026-11-28

Per-model settings, and a measurement that reverses yesterday's conclusion.

**Correctly installed, the smaller model is the better one.** Inkling's first run
was cold and unconfigured: two `503 LLM1 failed to wake up`, `xhigh` reasoning on
a 16K window, and 275 s per entry. Installed properly (`inkling-2-mini-sq-10`,
thinking `low`): all 16 entries completed with no errors, **39.1 s** median
against Qwen's 119.9 s, description median 624 against 566, and prose that is at
least as good — "the quiet cost that keeps a frontier from fraying" against
Qwen's "the problem shifts from finding it to holding it" for the same entry.

What it loses is cleanliness: 11/16 gate passes against 13/16, and every one of
its failures is mechanical — three stat dumps, one sentence-name, one acronym.
The acronym was our fault: `N5` rejected "GDP", the game's own word, so an
acronym appearing in an entry's facts now counts as vocabulary.

**Per-model profiles.** `scripts/ai/llm-config.yml` gains a `profiles:` map, and
the thinking level, timeout and context budget now resolve from the model id
(flags still win). The two models genuinely differ — 256K/xhigh against 16K/low —
and a run that forgets one produces truncated output or a forty-minute silence.
Inkling's 16K window also caps the bundle budget to 8k characters, which lands
per-entry prompts near 2k tokens and leaves room for reasoning.

**A stronger no-numbers rule**, because the stat dumping was the one defect that
kept recurring: the prompt now names the offending patterns ("salvo of 8",
"different tier") and says what to write instead. On a four-entry retest that
converted two of the four remaining failures to passes.

Notes row 50. Decision recorded in `docs/CONTENT_PLAN.md`.

## v2.9.0 — 2026-11-28

The model comparison, recorded while it is still warm.

Two models on one endpoint, same 16 entries, same prompt. Inkling stopped at 8
viable candidates (four failures: one 900 s timeout, one `502 Proxy error`, two
`503 LLM1 failed to wake up`). Re-graded under the current rules:

- **Qwen 6/8 pass, Inkling 4/8.**
- Inkling's two extra failures are both `T4` — it writes spec sheets, quoting
  salvo sizes and magazine depths that the stat line already shows.
- The other two failures are shared: an empty technology description and a name
  written as a sentence. Both were prompt bugs, fixed in v2.7.0, which means
  neither model is to blame for them.
- On voice they are a draw. Qwen's Bastion Protocols opens "Once a system is
  identified as viable, the problem shifts from finding it to holding it";
  Inkling's opens "As we push outward, the territory we hold grows faster than
  our ability to keep it in order." Both are fine.
- Latency: 120 s versus 275 s. The premise for the smaller model — that it would
  be much faster — did not hold on this hardware.

Decision recorded in `docs/CONTENT_PLAN.md`: Qwen stays the default for the bulk
run; Inkling is viable but owes a fair test under the current prompt, and its
`503 failed to wake up` errors point at on-demand loading rather than anything
in the code.

Notes row 49.

# CHANGELOG

One entry per version, NEWEST FIRST. Written for future maintainers: why
the change exists, the user's actual ask (verbatim when it proves why),
what the change does, what alternatives were rejected and why, what
verification shipped with it. Not a diff summary — git already knows the
diff.

## v2.8.0 — 2026-11-28

A statistic is not a name: rule `T4`.

The first Inkling samples are accurate and unreadable, and the gate approved
them: "It fires a salvo of 8 shots with a 4 s cooldown, drawing from a magazine
of 8000 at a muzzle velocity of 3.4 kps, with ammo mass of 6.5 kg. The weapon
itself comes in at 2 tons and needs a crew of one."

Every one of those numbers is real. Every one is already on the weapon's own
stat line, which is where a player reads it. `T2` allowed them because it only
asked whether a number appeared in the bundle — a rule written for percentages,
which the model was inventing, and now doing duty against spec dumps it is not
suited to.

`T4` narrows it: in `summary` and `description`, a number may appear only as
part of a designation (`25mm`, `155mm`, `4GW`). Anything else numeric is a
statistic and fails. Re-gating the finished Inkling entries flips the 25mm
autocannon from pass to `T4`, and the point-defence entry now carries `T4` on
top of `N4`/`N6`.

Worth recording: under the same prompt, Qwen did not write spec sheets. That is
a real capability difference between the two models, and exactly the kind of
thing the three-way comparison exists to find.

Notes row 48.

## v2.7.0 — 2026-11-28

Three regressions the second batch introduced, fixed at the prompt rather than
the gate.

Comparing the same 16 entries under `style-v6` and `style-v9` (new `tiv
compare`) showed the task-verb rule working and overshooting: openings went from
6 noun-phrase / 3 task-verb / 7 first-person to **16 noun-phrase**, against a
base-game mix of roughly a quarter first-person. Uniform noun phrases are as
homogeneous as uniform "We …" — the rule now asks for a *mix*, not a
replacement.

Two failures came from a contradiction between prompt and gate: the prompt said
"return an empty description when `description_needed` is false" while the gate
requires one for `kind: tech`, so both technologies failed `D1` with a blank
panel as the player-facing result. The prompt now says a technology always gets
a description, which is what the gate already enforced.

The third was a name written as a sentence — "Automated Point Defense Array -
only for small autonomous bases or platforms." (77 characters, trailing full
stop). Nothing had said a name is a label rather than a clause; now something
does.

`tiv review` also stops conflating two different things: "the model kept the
name" and "the data decided the name" are reported separately, because 11 of 16
unchanged names in that batch was mostly the `name_rule` working correctly.

Notes rows 46-47.

## v2.6.0 — 2026-11-28

Operational hardening, learned by running 16 entries for real.

**A slow endpoint must not end the batch.** At entry 7 a 300-second read
timeout raised out of the loop and killed the run. Nothing was lost — the state
is the filesystem, so six finished entries survived and the resume continued
from the gap — but a multi-day job against an endpoint shared with the user's
other work will see timeouts again. Calls now default to 900 s, and a failing
call is recorded as an error (`X3`) with the loop carrying on to the next entry;
the failed entry stays retryable.

**`--model` recorded a model it never used.** The flag went into the run
manifest and was never passed to the request, so a run labelled
`qwen3.8-flash-next-iq3_s` was produced by whatever `TI_AI_MODEL` or
`llm-config.yml` pointed at. That would have silently invalidated the planned
comparison against a smaller model — the one thing a model comparison cannot
tolerate. Fixed, with a test that asserts the flag reaches the call.

**Progress numbers have to add up.** `counts()` printed `exhausted -2` because a
failure was counted once as a failure and once as still pending. It is now a
partition — `done + pending + exhausted == total` — with `errored` reported
separately as the overlapping diagnostic it is.

**`tiv compare`** answers "did the model change?" for two runs: per-entry name
and length deltas plus batch measures — names changed, opening mix, description
median and range, median latency. Built for the upcoming three-way comparison
(two models, one judge) and usable between any two runs, including two runs of
the same model under different prompts.

Also recorded per entry: token usage, so a slow entry can be attributed to
thinking rather than network.

Notes row 45.

## v2.5.0 — 2026-11-28

Names stop being a writing task, and batches become reviewable.

Three findings from the 16-entry batch, each turned into a rule rather than a
note to remember:

**Hardware names are data.** Of the base game's 246 projects that unlock exactly
one item, **214 use that item's name verbatim**; the mod does it 50 times and
differs 46 times, which is exactly why `Project_25mmAutocannon` ("…ETC
Autocannon") unlocks a gun called "25mm Light Rapid Autocannon". A model asked
to invent that name kept the wrong "ETC" twice, with the correct name in front
of it. So `tiv bundle` now emits a `name_rule`: one unlocked item decides the
name (collision-guarded), everything else stays model-named. Live re-runs
returned "25mm Light Rapid Autocannon" and "Small Automated Mining & Refining
Module" — both correct.

**Task verbs are not voice.** 19% of the batch opened with "Develop…" or
"Improve…", the same imperious register the old model used 1128 times. Rule `S5`
now rejects it; the next run returned 5/5 noun-phrase openings.

**The current text is what we are replacing.** After the rename, prose still
repeated the old summary's "ETC", so the prompt now says so explicitly. That one
is prompt-only and not yet re-tested — the next batch is its test.

`tiv review` renders a finished run as one table with drift statistics no single
line reveals: how many names changed, the mix of summary openings (the base game
is 23% first-person; a batch that is 90% "We …" is homogenising even when every
line passes), and description-length distribution. `--flagged`, `--failed` and
`--md` for pasting into a review session.

Notes row 44.

## v2.4.0 — 2026-11-28

Context in layers, and the reasoning effort made explicit.

The user's ruling on the previous release was unambiguous: "since prefill is
cheap on the model and we will do this only once; I think we should add as much
information as possible". So the per-entry package now carries, cheapest first:

1. the base facts (as in v2.3.0);
2. **same-category base-game entries quoted in full** — the voice of *this*
   domain, not just the game's voice — topped up with base entries whose effects
   touch the same systems, because written prose is scarce (57 base
   descriptions across 7 categories) while summaries exist for 754;
3. **peers** at the same depth and cost band;
4. **the chain up and down, two hops each way**, so a tier reads as a step;
5. **one more hop through the hardware**, so the prose can say what the module
   or weapon actually enables.

Prompts grew to ~6.8k characters (~1.7k tokens) per entry, and the layering is
deliberate rather than "dump everything": two probes showed the endpoint caches
prompt prefixes (`cached_tokens: 54 of 59` on a repeat call), so the constant
preamble — style, examples, glossary — is nearly free and only the entry block
is re-read. Anything appended below the entry would have paid full price on
every call.

`reasoning_effort` is now sent explicitly as `xhigh`. Measurement: with and
without the parameter the endpoint returns identical output and the same 28
reasoning tokens, so the model is already at its configured effort — but the
request no longer depends on an invisible server default.

Notes rows 42-43.

## v2.3.0 — 2026-11-28

The bundle now carries what the thing *is*, not just its name.

A 16-entry review sample made the flaw obvious: `Project_AutomatedRefinery`
produced prose about "feedstock handling, separation and output routing" for a
module whose actual purpose was already written in another file —
`TIHabModuleTemplate.description.AutomatedRefinery` says it "enhance[s] mining
and refining operations at outposts, improving resource extraction and
processing efficiency by 30%", with `specialRules: ["Efficiency"]` at 0.3,
5 power draw, no crew. The bundle had told the model one thing: that it unlocks
`AutomatedRefinery (TIHabModuleTemplate)`, and nothing about it.

So the context package grew, deliberately and measurably:

- **Every `.en` in both localization trees** is loaded, not just projects,
  techs and effects. The hardware descriptions were the missing half.
- **Unlocked hardware carries its own payload**: in-game name, its description
  and summary, and a curated `stats` set per template — hab modules (tier,
  power, crew, specialRules, mining modifier, build time), guns, laser /
  particle / plasma / magnetic / missile weapons, drives, power plants, armour,
  hulls, radiators, heat sinks.
- **Prereqs and short unlock lists carry a one-line summary**, so the work is
  situated in what led to it.
- **Effect contexts became a separate `affects` field**, humanised
  (`MiningNoblesBonus` → "mining nobles bonus") instead of trailing inside the
  effect sentence.
- **Two base-game entries are quoted as few-shot exemplars** of the voice, read
  from the game's own files at run time.

Re-running the same project produced "Automated Mining & Refining Module" and
prose about mining at outposts. A second run produced, for Bastion Protocols,
"This is not a machine but a discipline" — much closer to how the base game
writes.

Two failure modes surfaced during the same work and are closed in the same
release, both from watching what the model did with new context rather than
from theory: it **recited** a long successor list as prose ("diamond
exploitation, ecosystem adaptation, volatile extraction, …"), so successors get
summaries only when there are three or fewer; and an unmapped specifier `{13}`
reached the prompt verbatim, so unknown specifiers now render as `<value>`
instead of leaking.

Cost: 762 → ~1,240 prompt tokens per entry and 165–291 s per entry. That is the
right trade for the user's stated preference — "I'd rather it takes longer and
we do it properly" — especially since the run state is resumable.

Notes row 42.

## v2.2.1 — 2026-11-28

`tiv describe --all` would have rewritten the base game.

The bundle merges base and mod tables on purpose — prereqs do not resolve
otherwise (golden rule 1) — but the queue was built from that merged table, so
`--all` would have queued 739 base-game projects alongside the mod's own 1128 +
25. Nothing had been run that way yet; it surfaced while drawing a stratified
review sample, when the first pick was `Project_TheirSignatures`, a base-game
project.

`Context` now records which names the mod file actually defines
(`mod_projects`, `mod_techs`), `--all` queues only those, and `family` is
restricted to entries we own so a mod tier does not present a base-game sibling
as its progression. One test asserts the split (1139 projects + 25 techs queued,
739 base-only names excluded).

Also fixed in passing: techs looked their current strings up under
`TIProjectTemplate.*` instead of `TITechTemplate.*`, so every tech bundle
reported an empty "current" and would have failed `N1` for a reason that was
not the model's fault.

## v2.2.0 — 2026-11-28

The naming machinery: a context package, an executable house style, and a batch
runner that survives being interrupted — which it must, because the endpoint
serves one caller at a time and the job is measured in days.

**`tiv bundle`** builds the facts one entry may be described from: prereqs and
unlocks resolved to in-game names (through the graph, so `requiredProjectName`
hardware links are included), effects rendered into sentences with `{3}`/`{8}`/
`{18}` evaluated, the entry's depth and cost-to-reach, and its family — the
sibling tiers, capped at 25 entries because a fifty-item "family" is noise to a
model and a lie to a reviewer.

**`tiv style`** is the gate, and its bands are the base game's own. `--measure`
prints the evidence: base summaries median 54 characters against the mod's 106;
base descriptions exist for **59 of 754** projects (median 533 characters, 1–3
paragraphs) while the mod ships one for all 1128 at median 106 characters and
always exactly one paragraph; only 23% of base summaries start with "We", so the
mod's uniform "We <verb> …" voice is itself the tell. That is why rule `D0`
makes a description optional unless the entry unlocks hardware or carries
effects — 1128 paragraphs was never the base game's standard.

Rule `T2` is the counter to the model's one persistent bad habit: it restates
percentages that the effect line already prints. Numbers are allowed only when
they appear in the bundle, so "cuts the signal by 28%" fails even though 28 is
arithmetically right.

**`tiv describe`** drafts into `reviews/<run>/` and never writes `Mods/`. It is
resumable by construction: every finished entry is its own atomically written
file, `running` is never persisted (an item file means done, its absence means
try again), a pid lock refuses a second writer because the endpoint takes one
caller, a stale lock is taken over rather than honoured, `--limit`/`--interval`
run a chunk, and SIGINT finishes the entry in flight and saves. Re-running the
same command continues from the first unfinished entry.

Verified: 82 passed / 1 skipped (10 new tests, including resume, the crash
window where the item file disagrees with the manifest, the attempt limit, both
lock directions, "describe must never write `Mods/`", and that `--dry-run`
creates nothing). A live single-entry run passed the gate at 180.5 s with a
902-character, two-paragraph description and a grammatical name fix
("Masked" → "Masking"). Notes row 41.

## v2.1.0 — 2026-11-28

The graph layer: the first tool that can answer "where does this sit in the
tree, and what does it cost to get here?"

Step A1 of `docs/CONTENT_PLAN.md`, and the piece both phases stand on. Two
measurements made it necessary, both taken while building it:

- **Depth over `Mods/` alone is meaningless.** 968 of 1164 mod nodes collapse to
  depth 1, because their prereqs are base-game nodes. Over the merged tables
  (2052 nodes = 888 base + 1164 mod) the base game reaches depth 14 and the
  mod's own content spreads across 1–22. "Tier 3 vs tier 7" is only answerable
  here.
- **Unlocks are not only `prereqs`.** The mod contributes 192 `requiredProjectName`
  links from 13 non-project templates; merged there are **1356**, reaching 518
  projects. A consumer reading only `prereqs` describes `Project_25mmAutocannon`
  without knowing it unlocks the 25mm gun — which is exactly what the graph now
  reports: depth 3, cost to reach 6500, unlocks
  `TIGunTemplate.25mmAutocannon_LightRapid`.

`scripts/analysis/graph.py` (`tiv graph`) exposes `depth`, `ancestors`,
`cost_to_reach`, `unlocks` and `peers` — the last being the cohort Phase B
compares against: same category, depth ±1, cost within ±50%.

**Six shipped base-game templates are not strict JSON.** `TISpaceShipTemplate`,
`TIPlayerTemplate`, `TISpaceFleetTemplate`, `TITimeEventTemplate`,
`TIMapGroupVisualizerTemplate` and `TIMetaTemplate` contain trailing commas that
the game accepts and Python rejects, so a strict loader silently contributes zero
nodes for them — indistinguishable from a template with no content. The loader
retries once with the commas removed and records the filenames in
`LENIENT_FILES` so the report names them rather than hiding them.

Verification: 8 new tests (72 passed, 1 skipped), all derived from the facts
above rather than from the implementation — one asserts that depth *changes*
when the base game is merged (a check that would pass both before and after a
regression otherwise), one that the hardware link is in `unlocks`, one that
`cost_to_reach` equals the sum over the real ancestor set, one that the cohort
stays inside its category/depth/cost band, and one that the lenient parse
records the file it had to repair. `unresolved prereqs: 0` across the merged
tree is golden rule 1 holding over all four namespaces at once.

Notes row 40. Backlog #29 closed; #20/#21 retargeted v2.2 (a feature release
took the v2.1 number first).

## v2.0.1 — 2026-11-28

The content programme, written down before any of it is built.

`docs/CONTENT_PLAN.md` now states what Phase A (names, summaries, descriptions)
and Phase B (peer-level balance audit) consist of, in what order, and how each
step is verified. Three decisions were taken by the user and are recorded there
with their reasons: regenerate **all** 1128 display names rather than fixing
families piecemeal; rename **all** `dataName`s in a single migration, accepting
one deliberate save break; and write descriptions at **vanilla depth** — 2-3
paragraphs joined by `<br/><br/>`, no numbers.

The plan is evidence-first, because the numbers changed its shape:

- `summary` is identical to `description` on **1122 of 1139** projects, so the
  same sentence renders twice on screen. Mean description length is 108
  characters against base-game prose of several hundred. The naming problem is
  the visible symptom; the prose is the bigger gap.
- **"Tier" is not a field.** Over `Mods/` alone, 968 of 1164 nodes look like
  tier 1 because their prereqs are base-game nodes; over the merged graph (2052
  nodes, base depth 14, mod content spread 0-16) the real progression appears.
  Any balance judgement must use the merged graph, which is why the graph layer
  is step A1 and shared with Phase B.
- **192 unlock links live outside `prereqs`**, in `requiredProjectName` across 13
  templates (102 drives, 21 plasma, 17 guns, …). Context gathering that reads
  only `prereqs` writes descriptions for a project without knowing it unlocks
  the 155mm gun.

The local model was rated on the real job rather than assumed: five live calls
produced valid JSON and factually faithful text — correct prereq names, and
percentages correctly derived from effect values — but it restates numbers in
prose, leaks internal vocabulary ("alien hate", "0.85 multiplier") and writes
one fifth of vanilla length. So it drafts, deterministic gates decide, and a
human approves. Measured throughput is ~90 s per project (~3 h at 8 workers),
which makes review, not generation, the bottleneck; the plan is built around
that.

New backlog items #29-#33. Nothing in `Mods/` changed in this release; the
`dataName` migration (#31) is the only step that will break existing saves, and
it ships as its own version with release notes.

## v2.0.0 — 2026-11-28

The structural-integrity gate. Nothing in this release changes how the mod
plays; everything in it is the reason the last 14 point releases were safe to
make.

**What the gate means.** v2.0.0 was defined by a rule, not a date: it ships when
the repo layout, the test harness, the docs and the tooling are trustworthy, and
when every base-game override in `Mods/` is a *partial* override that the engine
merges rather than a full definition that replaces the base entry. That is now
true and it is checked, not asserted:

- **`Mods/` is data; tooling is replaceable.** All 14 overrides were rewritten to
  ship only the fields they change (v1.3.0), because the engine merges them — a
  fact confirmed three ways: a deliberate in-game probe (notes rows 24-25), the
  game's own log line `Successfully Merged Mod Template:` per template per
  scenario load, and `Previous launch failed due to bad mod templates: False`
  (row 34, readable at any time with `tiv game-log`).
- **Every claim has a probe behind it.** The specifier table is now verified in
  game rather than inherited: `{3}` = value×100, `{8}` = (value−1)×100 and
  `{18}` = (1/value−1)×100, read off two tooltips that carry all three at once
  (row 39). The vanilla `// 18:` annotation disagrees and is wrong; golden rule 3
  says so, so the 8 effects using `{18}` are not "fixed" back.
- **One entry point and a ratchet.** Every script is a `tiv` command
  (`scripts/tiv.py`), grouped by whether it writes; 15 `one_off/` scripts were
  triaged into `analysis/`, `content/` and `deprecated/` (row 33); the three that
  had already produced the current data were retired rather than left looking
  runnable. Lint is a ratchet at 1298 violations that may only fall, and
  `tests/` is strict-clean.
- **Behaviour is tested, and the tests are mutation-tested.** 64 tests: every
  script parses, every write command refuses a bare run *and* leaves `Mods/`
  byte-identical, `sync` defaults to a dry run and preserves the Steam Workshop
  metadata on apply, and the release gate itself is asserted.
- **Nothing is lost.** Recovery material lives in the gitignored `backup/`
  (audited by `tiv backup`), including a full bundle of the 34 pruned branches;
  `sync_mods.sh` is relocatable and warns about strays.

**What is deliberately not in it.** #20 (12 missile variants), #21 (ETC gun MRK
tiers) and #22 (moving projects into their own tech trees) all change the
research tree a player is already part-way through, so they wait for v2.1. The
user's ruling, made when the content items were first scoped: "v2.0.0 should
only be structural integrity for the mod, all content changes should be saved
for v2+."

**The one item left open is #28**, and it is documentation of a real quirk
rather than a gate: 81 of 1139 projects render under a `displayName` that differs
from their `friendlyName` field, which is why `tiv find` searches all three names
and why golden rule 2 exists. Deciding whether `friendlyName` should be generated
from `displayName` or dropped touches data, so it belongs with the content work.

Verified at the cut: `pytest` 64 passed / 1 skipped, `tools/lint.sh --strict`
clean, `tools/lint.sh` at baseline 1298, `tiv validate` and `tiv loc` exit 0,
`tools/check_structure.sh --tag` green against `v2.0.0`, and the synced install
in the game's `Mods/Enabled/LongWar` matches `Mods/`.

## v1.9.1 — 2026-11-28

`{18}` is settled: it renders the inverse, and the game's own comment about it
is wrong.

The user read two tooltips of the mod's MC-masking line, which is the one string
in the project that carries all three disputed specifiers
(`...presence in space by {18} ... (+{3}/{8} MC usage)`):

| Effect | value | in-game reading |
|---|---|---|
| Mission Control Usage Masked - Basic | 0.85 | `18%` / `+85%` / `-15%` |
| Mission Control Usage Masked - Intermediate | 0.77 | `30%` / `+77%` / `-23%` |

`(1/0.85 − 1) × 100 = 17.6` and `(1/0.77 − 1) × 100 = 29.9`, so `{18}` is the
inverse multiplicative form `(1/value − 1) × 100` — the reading the table has
carried since before this repo was restructured, and the opposite of what the
vanilla annotation `// 18: value as percentage increase` implies (that would
have printed `85%` and `77%`, wrong by 67 and 47 points). `{3}` and `{8}` are
confirmed by the same two reads.

Why this mattered enough for its own entry: eight mod effects use `{18}`, all
MC-usage and freighter multipliers between 0.5 and 0.875. If the vanilla comment
had been right, all eight would have needed rewriting to `{3}`. Instead the data
is correct as authored — its `_comment_calc_percentage` notes already spelled out
the inverse formula — and the documentation was the only thing at risk. Golden
rule 3 now states the formula and says explicitly that the vanilla comment is
misleading, so a future maintainer cannot "fix" those eight effects back into
agreement with it.

Notes row 39; backlog item #3 closed. Item #28 remains the last open one.

## v1.9.0 — 2026-11-28

A tool for the question "why can I not find this project in the game?", and
the reason the answer was not obvious.

**The game shows `displayName`, not `friendlyName`.** The user searched the
in-game research list for "Hiding" and "plain" and found nothing, although
`Project_HidingInPlainSight_Beginner` exists in the data. It exists under a
third name: `TIProjectTemplate.displayName.<dataName>` renders it as "Mission
Control Usage Masked - Basic". `friendlyName` is a JSON field that scripts use
and the game never displays. Comparing the two across the template: 1047 of
1139 projects agree, **81 differ**, and 11 have no mod `displayName` at all
because those are the base-derived drive overrides that inherit theirs. Most
differences are cosmetic; some are substantive — `Project_25mmAutocannon` is
"25mm Light Rapid Autocannon" in JSON and "25mm Light Rapid **ETC** Autocannon"
in game. Whether `friendlyName` should be generated from `displayName` or
dropped is item #28, deliberately not decided here.

`tiv find <pattern>` (`scripts/analysis/find_project.py`) searches all three
names, prints the in-game name beside each match, marks `[name mismatch]` where
the JSON and the game disagree, and on no match suggests the near misses —
`tiv find SpacTugs` now points at `Project_SpaceTugs -> Space Tugs` instead of
returning nothing. Two tests cover the matching and the suggestion. The rule
"the game shows `displayName`, never `friendlyName`" was promoted to golden rule
2 in `AGENTS.md`, because "the project does not exist" is a wrong answer that
costs a session.

Also in this release: notes row 37 records that the vanilla `.en` files
annotate their own `{N}` specifiers, corroborating golden rule 3 for every
specifier except `{18}`, where the vanilla comment ("value as percentage
increase") and our inherited table (inverse multiplicative) disagree by a
factor of two at `value: 0.5`. That is item #3 and needs an in-game reading,
not another document.

## v1.8.0 — 2026-11-28

A place for recovery artefacts, and a rule that keeps it from becoming the
next junk drawer.

**`backup/` exists, and is gitignored except its README.** The v1.7.0 ref
bundle had been written next to the repo rather than inside it — the user went
looking for it and could not find it, which is exactly what happens to
anything parked outside a project. Recovery material now lives at
`backup/<kind>-<YYYYMMDD>.<ext>`: `refs-*.bundle` for `git bundle` snapshots
and `data-*.tar.gz` for `Mods/` snapshots. The README says why nothing here is
part of the mod: the source of truth is the data in `Mods/` plus the tooling,
and the tooling can regenerate everything else.

The directory needed a guard precisely because it is invisible: gitignored
means no diff, no review, and no `git status` entry. So the rule is
executable rather than aspirational:

- `scripts/tools/backup_audit.py` (`tiv backup`) checks names against the
  approved patterns and exits 1 on anything else under `--strict`.
- `tiv sync` runs it warn-only before syncing, so a stray file is mentioned at
  the moment the user is already thinking about file placement.
- `test_backup_dir_holds_only_approved_artefacts` fails the harness on a
  stray, and a second test proves the check bites on a throwaway directory.

`backup/refs-20261128.bundle` (24 MB, `git bundle verify`: "records a complete
history") holds every ref as it stood at v1.7.0, immediately before the stale
branches were pruned. Item #13 is closed on the local side: 34 stale local
branches are gone, `main` and `refactor-repo-surface` remain.

**The remote prune is filed as item #27, not silently skipped.** The user
authorised it, conditioned on the bundle being in place and verified, and that
condition is met — but this environment cannot push: `~/.ssh` has no key,
`ssh-add -l` finds no agent, and `git` additionally trips over
`/etc/ssh/ssh_config.d/20-systemd-ssh-proxy.conf` being owned by
`nobody:nogroup` instead of root (notes row 35). The exact command is recorded
in the backlog row, deriving the branch list so it cannot go stale.

Verification, output read: `pytest` 62 passed 1 skipped; `lint --strict` clean
on `tests/` with the ratchet held at 1298; `tiv backup --strict` exits 0 on the
real directory and 1 on a directory containing a stray; `tiv sync` prints the
warning without blocking; `tiv validate`/`loc` exit 0; `check_structure` green.

## v1.7.0 — 2026-11-28

The last three tractable open items, and the scope decision that makes
v2.0.0 well-defined.

**#24 — read the live log instead of a pasted copy.** `GameLog.log` in the
repo root has always been a symlink to the running game's `Player.log`; the
analysis it used to feed ran off `log_errors.txt`, a hand-pasted excerpt that
was six builds and one DLC stale. `scripts/analysis/game_log.py` (`tiv
game-log`) now reads the symlink (falling back to the Proton path, and
`--path` for anything else) and reports what the game actually loaded from the
mod, which templates it merged, its error lines with two lines of context, and
its own verdict on the previous launch.

That last part produced a finding worth more than the tool: the log says, per
template, `Successfully Merged Mod Template: <path>`, and says once per
scenario load `Previous launch failed due to bad mod templates: False`. So the
engine has been confirming merge semantics in plain text on every launch since
the mod was installed — v1.2.1's deliberate in-game probe need never have been
necessary to know it (notes row 34). The tool also flags a log that predates a
change to `Mods/`, because a stale verdict is exactly the failure the pasted
log caused.

**#13 — stale branches pruned.** User's call: "kill the stale branches; they'll
be hopelessly outdated no matter what." All 34 local branches except `main` and
`refactor-repo-surface` were deleted — February to July 2026 work, none merged
or tagged. A `git bundle` of every ref was written and verified first
(`/home/martin/src/games/terra-invicta-refs-20261128.bundle`, 24 MB, "records a
complete history"), so the deletion is reversible and the recovery path is
recorded in the backlog row. **Remote branches are untouched**: `origin` still
carries 32 refs, and removing those means pushing deletions to GitHub — a
shared-system action that deserves its own decision rather than riding along.

**#3 stays open.** The localization specifier table (`{8}` vs `{3}`) is still
inherited rather than measured; the user is checking it in game. Nothing in
this release depends on it.

## Scope for v2.0.0, set now

v2.0.0 is the **structural-integrity gate**: it ships when item #3 closes and
not before, with the repo layout, harness, docs and tooling trustworthy and
every base-game override partial. Content that changes how an existing
campaign plays waits for v2+:

- #20 (12 missile variants) and #21 (gun MRK tiers) are **additive** — new
  equipment, no existing project moves — so they are v2.0.0 work.
- #22's tech-tree migration is **v2+**: it moves projects players are already
  researching, which changes the game under them and needs to be announced as
  a content release rather than a tidy-up.

Verification, output read: `pytest` 60 passed 1 skipped; `lint --strict` clean
on `tests/` with the ratchet held at 1298; `tiv validate` and `tiv loc` exit 0;
`check_structure` green; `tiv game-log` reports the real session (33,140 bytes,
618 lines, 52 merge confirmations, verdict `False` in 8 scenario loads).

## v1.6.0 — 2026-11-28

Item #7: `scripts/one_off/` is triaged. It was never one thing — 15 scripts
had accumulated under a name that meant "we are not sure about these" —
so it became three directories that say what they are:

| Directory | Contents | Reachable from `tiv` |
|---|---|---|
| `scripts/analysis/` | 6 reports + 1 validator, all read-only | `analyze-*`, `exotic` |
| `scripts/content/` | 3 writers, all `--dry-run`/`--apply` | `balance-effects`, `balance-prereqs`, `generate` |
| `scripts/deprecated/` | 5 finished or unsafe scripts + a README | nothing, by design |

Two subagents audited every file (flags, paths, idempotency, what each would
do to today's data) before anything moved. The verdict was not the reputation:
**12 of the 15 were still useful**, and only 5 were dead, each for a measured
reason — `consolidate_mc_hl` and `consolidate_military` have already produced
the current data and would duplicate 7 and 2 effect definitions
(`consolidate_military` is also destructive: its keep-set shrinks, so a rerun
deletes 12 of the 40 correct projects and drops MilitaryPriority from 400% to
220%); `generate_funding_effects` was never applied and blind-appends 45
entries; `reduce_effects` has 0 deletions left behind a frozen whitelist;
`update_research_costs` has 0 targets left and rewrites the template with
unrelated `random.randint` costs.

**The real defect was paths, not logic.** Ten code sites used
`/home/martin/Games/TerraInvicta/templates`, which does not exist on this
machine. Three reports therefore crashed on every invocation. Three more
degraded *silently*, because their loaders return `[]` for a missing file:
`ai/runner.py` had been running the whole generation pipeline with no
base-game project or effect names, `content/generate_content.py` treated all
750 base-game projects as available names, and `mods/scan_effects.py` quietly
skipped its context section. All now resolve through the repo's `Game-ModsDir`
symlinks (notes row 32).

Repointing exposed a second bug underneath: the three comparison reports
priced only `Mods/` projects, so every base-game row read cost 0 and the
averages they printed were meaningless. `scripts/analysis/common.py` now
builds the merged base+mod cost table (notes row 24) and treats the game's
`researchCost: -1` "not researchable" sentinel as unknown instead of dividing
by it. `analyze_heatsink_balance` went from `FileNotFoundError` to
`cap/cost=0.5950` where it had printed `0.0000`.

`balance_effects.py` was repaired rather than retired: it had no flags at all,
just an `input("Apply changes? [y/N] ")` that `tiv --dry-run` could not
satisfy (EOFError in a pipe), and it rewrote the 670 KB template even when the
plan was zero changes. It now takes `--dry-run`/`--apply`, backs up before
writing, and leaves the file alone when there is nothing to do.

`tiv` gained `analyze-priority` for the one report nothing referenced, lost
`research-costs`, `consolidate-mc-hl` and `consolidate-military` (their
scripts are now deprecated), and re-pointed the remaining ten. Both hidden
caches moved with their scripts, so the 93 KB balance cache and the 60 KB
generate cache still resolve — deleting them would cost hours of regeneration.

Three new harness guards came out of this, all mutation-tested: no script may
reference a dead home path; `scripts/deprecated/` must be referenced by
nothing (not by `tiv`, not by `runme.sh`/`sync_mods.sh`); and every read-only
analysis command must exit 0 against the shipped data. Before this phase,
three of those seven commands exited 1 on every run and no test noticed.

Verification, output read: `pytest` 57 passed 1 skipped; `lint --strict`
clean on `tests/` with the ratchet lowered 1306 → 1298; `tiv validate` and
`tiv loc` exit 0; `check_structure` green.

## v1.5.0 — 2026-11-28

Phase 5: the AI pipeline answers. `scripts/ai/client.py` is now the only
transport — OpenAI chat-completions against the project's endpoint — and the
Ollama layer that made every call fail is gone.

The client resolves the endpoint and model in a fixed order: argument, then
`TI_AI_BASE_URL`/`TI_AI_MODEL`, then `scripts/ai/llm-config.yml`, then the
default (`https://ai.skytech.dk`, `qwen3.8-flash-next-iq3_s`). That file had
never been opened by any code and named `gemma2:2b` on a local Ollama that
has no models pulled, so it told anyone reading it to target a model that
cannot answer. It is real config now, and a test asserts it names the live
endpoint rather than drifting back.

The response rule is the part worth protecting. `choices[0].message.content`
is the answer; `choices[0].message.reasoning_content` is the model's chain of
thought. The client reads only `content` and **raises** when it is empty
instead of falling back, because concatenating or falling back feeds the JSON
extractor the answer twice, once inside its own working-out (notes row 10).

Removed with the Ollama layer: `/api/generate`, `ollama run`, the
`ollama list` probe, `call_model_via_cli`, `call_model_via_http`, the
`--probe-wait` flag, and `swarm.py`'s two `qwen2.5-coder` model names (the
endpoint serves one usable model). `--ollama-url`, `--brain-ollama-url` and
`--worker-ollama-url` became `--base-url`, `--brain-base-url` and
`--worker-base-url` in all three CLIs.

**The pipeline had a second, earlier failure nobody had measured.**
`python scripts/ai/worker.py` — which is exactly how `tiv ai` runs it — puts
`scripts/ai` on `sys.path`, so `import scripts.ai.helpers` failed with
`No module named 'scripts'` and the relative-import fallback failed too.
The script died on line 29 and never reached a model, which means the
transport had been getting the blame for a layer below it (notes row 31).
Fixed with a repo-root bootstrap above the import block in `worker.py`,
`runner.py` and `swarm.py`; `test_ai_entry_points_start` runs `--help` on the
argparse entry points so it cannot silently regress.

Verification against the real server, not a mock: `/v1/models` still lists
`qwen3.8-flash-next-iq3_s`; a single chat call returns `{"ok":true}` in
`content` with 112 chars in `reasoning_content`; `tiv ai --dry-run --once`
completed a full cycle and staged a schema-shaped candidate
(`Project_EconomicStabilization_I`, one whitelisted effect) with its raw
output and metadata; the opt-in live test passes under `TI_AI_LIVE=1`.
`pytest` 47 passed 1 skipped, `lint --strict` clean on `tests/`,
`tiv validate` and `tiv loc` exit 0.

Unrelated but settled in the same pass: `Mods/longwar.png` (845×461, 710 KB)
is the Steam-sized derivative of `assets/longwar.png` (2816×1536, 8.7 MB) —
the original exceeds what the Workshop accepts for a preview, so it was
scaled down rather than replaced. The shipped copy is tracked in git for the
first time; before this, a fresh clone plus `tiv sync` would have pushed a
mod with no preview image.

## v1.4.0 — 2026-11-28

Phase 4: the harness now covers the tooling, not just the data — and the
first test written against `scripts/` found a live hazard in it.

**New module, `tests/test_scripts.py` (12 checks).** `test_mod_integrity.py`
could prove the data is coherent while every script around it was free to
misbehave; a green suite that never runs a command cannot notice that the
command's *default* is destructive. The new checks run the real entry point:
every script must parse; `tiv`'s usage listing must cover its own command
table; every write command must refuse a bare run and leave `Mods/`
byte-identical; `sync` must preview by default; `validate` must accept the
partial overrides and still reject a mod-authored entry missing fields; `loc`
must flag an orphaned key; the release gate and the lint ratchet must pass.

**The hazard it found.** `test_every_writing_command_refuses_a_bare_run`
iterates every command whose `writes` is not `reads` and runs it with no
flags, expecting exit 2. `cleanup-saves` writes the **save directory**, the
guard's condition was `cmd.writes == WRITES_MODS`, and its no-argument mode
is documented as "run continuously every 5 minutes" — archiving older saves
and deleting beyond 50 per type, through a `terra-invicta-save/` symlink that
points into the real Proton save directory. The test hung instead of failing,
which is how it surfaced in a 120-second timeout. **No saves moved**: both
logs from the runs are 0 bytes, and `tiv cleanup-saves --dry-run --once`
afterwards reports "Would move 0 files into archive, delete 0 files". Fixed
by guarding every write target, not just `Mods/`, and by giving every
subprocess call in the tests a short timeout so a hanging command fails the
suite rather than stalling it.

**Item #23, DLC namespaces.** The four-part prereq namespace (notes row 3) is
the *base* game. DarkSkies overlays a further 46 projects and 4 techs that
exist nowhere in `StreamingAssets` (notes row 18). The harness now finds those
scenario directories and asserts the mod's own prereqs never resolve only
there — such a prereq is invisible to every player without the DLC, so the
mod must stay playable on a vanilla install. It skips cleanly when no DLC is
present. Getting there needed `.resolve()` on the `Game-ModsDir` symlink:
`Path.parents` of the unresolved link path walks the repo, so `DLC_Content`
looked absent and the test skipped on a machine that has the DLC (notes row
29). A check that silently does nothing had produced a green suite.

`sync_mods.sh` also stopped hardcoding `$HOME/src/games/terra-invicta` — the
notes-row-13 bug class, which resolves somewhere else the moment the repo
moves — and derives both sides from its own location, with `SYNC_SRC`/
`SYNC_DEST` overrides. That is what lets the two sync checks exercise a real
`rsync --delete` apply, and prove notes row 22 (workshop metadata survives),
without touching the installation.

Every new assertion was mutation-tested: injecting a DarkSkies-only prereq,
removing `validate.py`'s override exemption, and emptying `EXCLUDES` each
turned exactly the intended test red, and restoring the code turned it green.

Verification, output read: `pytest` 33 passed, 0 skipped; `lint --strict`
clean on `tests/`, ratchet held at 1319; `check_structure` green;
`tiv validate` and `tiv loc` exit 0 on the shipped data.

## v1.3.0 — 2026-11-28

Item #25(b): every override of base-game content is now **partial**, and the
harness validates the **merged** view the engine actually uses. No gameplay
value changed; what changed is what the mod pins down.

v1.2.1 proved the engine merges a partial override into the base entry. That
made the full-object form the *riskier* one: a full override silently freezes
every base field it copies — `researchCost`, `prereqs`, `deltaUnlockChance` —
so a future game patch to those projects would be overwritten by our stale
copy with nothing to show for it. The user's call was "All overrides partial",
on the reasoning that an override should say only what it changes.

Inventory went **17 overrides across 4 template files → 14 across 2**:

- `TIProjectTemplate.json` — the 11 drive overrides reduced to
  `{dataName, initialUnlockChance: 100, maxUnlockChance: 100,
  factionAvailableChance: 100}`. Category, prereqs and cost now come from base.
- `TIHabModuleTemplate.json` — the 3 base-module overrides (`Battlestations`
  +20%, `LayeredDefenseArray` +14%, `PointDefenseArray` +7% and its
  `upgradesFromName`) reduced to the fields they set.
- `TIEffectTemplate.json` — `Effect_ImprovedSpaceCombatDamageControl5`
  removed (116 → 115). It was byte-identical to the base entry, so the
  override did nothing.
- `TIRegionTemplate.json` — **deleted**. Its only content was two forgotten
  test overrides (Denmark, Greenland); the user confirmed "the region changes
  were tests I forgot about". Base regions are untouched again.

Removing that effect override exposed a second, invisible override: our
`Localization/en/TIEffectTemplate.en` still carried the key, and it did not
match the base text (`-Improved Space Combat Damage Control by {8}` vs base
`-Our damage control teams conduct repairs {8} faster`). A localization key
survives the removal of its template entry and keeps overriding the base
wording, so the line was deleted too. The file is now exactly 1:1 with the
115 effects the mod defines.

**Correction to my own v1.1.x report.** I had recorded the two region
overrides as having "nulled" `localizationAlias`/`referenceAlias`. They had
not: the keys were *absent*, and I read them with a `.get()` that cannot tell
missing from null. There was never an alias bug — only a script that printed
one. The region overrides are reverted on their merits, not because of a
defect that did not exist.

The harness had to follow the data. `tests/conftest.py` gained a
`merged_projects` fixture (base first, mod `.update()`d over it) and the
completeness, category and prereq checks moved onto it — checking raw mod
entries would now report all 14 overrides as broken, which is the exact false
alarm to avoid. Two checks are deliberately base-exempt: `effects` (480 of the
750 base projects omit the key) and `prereqs` (14 base roots have none). The
project-only prereq false-alarm constant moved 233 → 532 on the merged view,
and the override allowlist shrank to one file pair with a
`PERMITTED_OVERRIDE_FIELDS` guard that fails if an override starts carrying a
field it does not change.

`scripts/mods/validate.py` needed the same lesson, and only `pytest` passing
hid it: `tiv validate` began exiting **1** with `ERROR: TIProjectTemplate.json`
/ `ERROR: TIHabModuleTemplate.json` because it demanded `friendlyName`,
`AI_techRole` and `AI_criticalTech` on every entry. Those fields are now
inherited, so a `dataName` that also exists in the base game is exempt from
them; mod-authored entries still must supply them, which was proven by
appending a bare `{"dataName": "Project_ZzBogusNew"}` to a copy of `Mods/` and
watching the same two errors come back, exit 1.

Verification, output read: `pytest` 20 passed; `lint --strict` clean on
`tests/`, ratchet **lowered 1323 → 1319** (the deleted long lines); `tiv
validate` exits 0 with "All templates match localization. Clean." and `tiv loc`
likewise; `tiv sync` dry run announced exactly one deletion
(`TIRegionTemplate.json`) before `--apply`, and the installed copy was
inspected directly — `Project_CavityDrive` present as the 4-field partial
object, `WorkshopItemInfo.xml` and `ItemData.txt` survived.

## v1.2.1 — 2026-07-24

Answered item #25(a) in game rather than by argument, and reverted the
probe afterwards. No shipped data changed: this version is the evidence.

The question was whether a partial template override is **merged** with
the base entry or **replaces** it. It matters because the mod's 11 drive
overrides all reuse base-game `dataName`s, and if the engine replaced, a
partial object would have stripped a 150,000-point project down to nothing.

The probe: `Project_CavityDrive` was reduced to the original broken shape
plus `researchCost: 4242`. The marker was the point — without it, "merged"
and "our override was ignored entirely" would look identical at the base
value of 750. Three outcomes were separable and only one survived the
playtest:

> "Cost: 4242, Prereq: Vapor Core Fission Reactor, Category: SpaceScience"

Cost came from our entry; the prereq and the category were fields the probe
never supplied. **Merged.** (notes row 24)

Three consequences:

- The 11 partial overrides were never harming the game. The "make these
  drives always reachable" intent genuinely worked, and v1.1.3's warning
  about a free endgame drive was a hypothetical under replace semantics
  that did not obtain. v1.1.3's rebuild is still correct, just less urgent
  than it was written.
- The same playtest confirmed the unlock-chance overrides actually fire:
  the Unlocks panel showed `Advanced Cavity Drive (100%)` where vanilla
  caps at 20%, `Quantum Flux Accelerator Mk III (100%)`, and
  `CP Integrity Enhancer (52%)` sitting between its 19 initial and 63 cap.
  (notes row 25)
- Because merging works, a **partial** override is now the *lighter and
  safer* form: a full object pins base fields (cost, prereqs,
  `deltaUnlockChance`) that a future game patch would then be unable to
  change. That reopens the full-vs-partial choice from v1.1.3 as item
  #25(b)(i) — deliberately not actioned here, since it reverses a decision
  made with less evidence.

Verification, output read: probe synced to the live game install, observed
in game, then reverted — installed `Project_CavityDrive` back to cost 750 /
SpaceScience, 1139 entries intact, `WorkshopItemInfo.xml` and
`ItemData.txt` still present (the v1.2.0 `EXCLUDES` fix proven against a
real sync, not just a dry run). Working tree back to the v1.2.0 data with
`pytest` 19 passed and the lockstep gate green. Branch
`test-override-semantics` is obsolete and must never be merged.

## v1.2.0 — 2026-07-24

Phase 3: one entry point for ~30 scripts, one rule set for localization,
and the first real cut into the lint debt.

**`./scripts/tiv.py`** is now the front door. It holds a single command
table covering every tool, grouped by whether the command reads or writes,
and dispatches by subprocess so each script stays the only source of truth
for its own rules — the dispatcher reimplements no checks. `tiv` with no
arguments lists everything; an unknown name gets a "did you mean".

Two safety behaviours, aimed at the two ways this repo can hurt itself:

- `tiv sync` silently adds `--dry-run` unless you pass `--apply`. It is the
  only command that writes into the game installation.
- any command that rewrites `Mods/` **exits 2** unless you passed the
  script's own `--dry-run` or `--apply`. It cannot be run bare by accident,
  which matters because several of them rewrite hundreds of entries.

`runme.sh` survives as the daemon supervisor; `tiv start|stop|status`
delegates to it. The division is now documented: `tiv` = one-shot commands,
`runme.sh` = long-running processes.

**Four entry points deleted.** `check_localization.py` was a strict subset
of `loc_audit.py` — displayName+summary for one template, hardcoded prefix
— and had become actively wrong, since it knew nothing about projects that
inherit base-game localization. The three `check_{weapons,armor,drives}.py`
shims existed only because `balance_checker/` uses relative imports and so
can only run as `-m`; `tiv` dispatches it that way directly. Localization
rules now live in exactly one file, with `validate.py` delegating.

**A live hazard found by running the dry-run.** `sync_mods.sh --dry-run`
revealed that a plain sync would delete `WorkshopItemInfo.xml` and
`ItemData.txt` from the installed mod: both exist only on the destination
side, so `rsync --delete` removes them, taking the Steam Workshop item
metadata with them. The two rsync invocations had also duplicated their
exclude list, which is how it drifted. One shared `EXCLUDES` array now
serves both, and dry-run deletions went 2 → 0. What those two files
actually are is still unknown (item #26).

Lint: 1349 → **1327** by clearing every zero-risk category — 16 f-strings
without placeholders, and the trailing-whitespace/EOF family. The
placeholder fix was not blind: each rewritten literal was `eval`-compared
against the original, which matters because one of them
(`swarm.py:411`) used escaped `{{braces}}` and naively dropping the `f`
would have changed its output. All 10 touched modules were then imported to
prove they still load. The remaining 1,189-odd `E501` long lines are
untouched deliberately: at 100 columns 505 violations remain, so there is
no cheap lever, and a `black` reformat would touch nearly every file in one
unreviewable diff. That is a decision, not an oversight.

Verification, output read: `pytest` **19 passed** — the two new tests are a
drift guard (every `tiv` command must point at a file that exists) and a
safety-net test (a bare `generate` must exit 2 *and leave the data
byte-identical*). The drift guard was mutation-tested by pointing
`validate` at a nonexistent file — it failed naming the command, then
passed on restore. `validate.py`, `loc_audit.py`, `tiv weapons` all exit 0
from the new entry point; `tiv sync` defaults to dry-run; `check_structure
--tag` passing; lint ratchet lowered to 1327 with `tests/` strict-clean.

## v1.1.3 — 2026-07-24

Closes the three data questions, and in doing so found that two of them
were not design questions at all and one of them was a serious bug.

**The 11 "empty drive projects" were broken overrides of real base-game
content.** The user's hunch was that these were prereqs for much of the
new content, added after a playthrough showed the drives were missable.
The data agrees: all 11 exist *completely* in the base game (500 to
150,000 research points, SpaceScience/Energy, base localization), and the
mod re-declared them carrying only `dataName`, `initialUnlockChance`,
`maxUnlockChance` and `factionAvailableChance` — every one forced to 100.
The mod's project list otherwise overlaps the base game in *exactly*
these 11 and nowhere else, so they are deliberate overrides, and the
intent (always reachable, never RNG-gated away) is unambiguous.

What was missing was everything else: cost, category, prereqs, name. Under
replace semantics that would have turned a 150,000-point endgame drive into
a free, prerequisite-less unlock for 56 base-game drives and modules at
turn one. Per the user's call, they were rebuilt from their base
definitions with only the three chances changed — correct whichever way
the engine behaves — and `effects` normalised to `[]`.

Whether the engine merges or replaces is still **unverified**; the user
completed a full game with the mod in its broken state, which is evidence
for merge but not proof. Item #25 now tracks both that question and the
larger one the user raised: stop overriding core content at all. There are
in fact **17 overrides across four template files** — projects, three hab
modules, two regions, one effect — not just the 11 projects. A harness test
fails on any new one.

The other two questions evaporated on inspection:

- **The 3 effect-less projects needed no design decision.** All three
  unlock equipment through `requiredProjectName` on the heat-sink, armour
  and radiator templates — which is how 117 of their siblings work too.
  They were just missing `"effects": []`.
- **The duplicate localization key was a no-op.** Both copies held
  byte-identical text; the second was deleted.

**And two validators were lying.** `validate.py` reported 1,777 "bad
prereq"/"bad effect" errors because its default base-game path was
`~/Games/TerraInvicta/templates`, which does not exist here — so every
game-aware check silently no-opped (`matched_game: 0`). With the default
pointed at the repo's `Game-ModsDir` symlink: `matched_game: 4`, deep
validation **0 errors**, total issues 0, exit 0. `loc_audit.py` now exempts
base-derived dataNames from missing-localization (15 exempted), since their
strings live in the base game — the vanilla text uses the engine token
`<shipmodule>` for 198 of 754 project summaries, which can only render if
the base entry is read.

A correction to the previous handover: v1.1.2 claimed `validate.py`'s
complaints all traced to the 11 skeletons. That was wrong — the output had
been filtered and the 1,777 deep errors were below the cut. The skeletons
were only the top of it; the validator itself was the bigger problem.

Verification, output read: `pytest` **17 passed** (was 11 + 2 xfailed; both
`xfail` markers and both allowlists are gone). The new override guardrail
was mutation-tested by injecting a base effect as a new mod override — the
suite failed with the offending name, then passed again after restore.
`validate.py` exit 0 and `loc_audit.py` exit 0, both fully clean.
`check_structure.sh --tag` passing. Lint ratchet steady at 1349 with
`tests/` strict-clean. The project JSON edit was applied via a
round-trip-verified dump (`indent=2`, byte-identical on unchanged input) so
the diff touches only the 14 intended entries.

## v1.1.2 — 2026-07-24

Phase 2: collapse six overlapping docs into the four canonical ones, empty
the backlog out of the mod's metadata file, and fix the two scripts that
the doc merge proved were broken.

Decisions taken by the user, and why they hold up:

- **`docs/log_errors.txt` deleted.** The reasoning was that the game has
  had several updates plus DLC, so error reporting must be rebuilt on
  current facts rather than a paste. Probing confirmed it emphatically: the
  deleted excerpt began `[INFO ] TerraInvicta v1.0.32`, the live
  `Player.log` says **v1.0.65** and logs `Adding DLC Directory:
  DLC_Content/DarkSkies` (notes row 17). `GameLog.log` already symlinks to
  the live log, so the replacement is a reader over that symlink, never
  another copy (item #24).
- **`Mods/ModInfo.json` TODO payload removed.** The user believed all the
  items had been added. Verification agreed for the guns and the
  `DONE -` claims, and **disagreed for the missiles**: the mod ships exactly
  one missile (`MicroMissileBayMRK1`) and none of the 12 listed variants
  exists anywhere except in the TODO list itself (notes row 16). So the
  payload was migrated into items #20-22 instead of dropped — the metadata
  file is clean, and no real work is lost.
- **`Mods/longwar.png` left alone.** The user's recollection is a
  mod-manager size limit with the 710KB file being a downscaled derivative
  of the 8.7MB original — explicitly a guess. Recorded as item #19 with
  that hypothesis and deferred, since nothing depends on it.

Docs: `adding_projects.md`'s field breakdown became a project field
reference in `MODULES.md`; `one_off_docs.md`'s recipes and
`ai_guidelines.md`'s outline-generator description became sections of
`SCRIPTS.md`. `README.md` was rewritten from scratch as a developer front
door — the old one carried a hand-maintained copy of the script table that
`SCRIPTS.md` now owns, and documented `gemma3:12b` for a pipeline that
cannot reach any model at all.

**Two more path bugs, same family as v1.1.1's, and one of them mattered:**

1. `scripts/mods/validate.py` used `parents[1]`, resolving to `scripts/`
   instead of the repo root — so `mods_dir` became `scripts/Mods` and the
   validator exited 2 with "Mods directory not found" on a healthy repo.
   This is the script `AGENTS.md` tells agents to run first. The bug
   arrived when files were filed into subdirectories: `parents[1]` was
   correct at `scripts/validate.py`, wrong at `scripts/mods/validate.py`.
2. `scripts/tools/generate_outline.py` had the identical mistake and
   raised. `scripts/tools/mining_bonus.sh` also used a CWD-relative
   `../../Mods/...` and now resolves against its own directory.
   Rather than fix these one at a time, every `parents[N]` and
   `dirname(__file__), ".."` expression in the repo was audited at once;
   exactly these two resolved to a directory with no `Mods/` (notes row 15).

A bonus discovery worth recording: the `DarkSkies` DLC ships per-scenario
template overlays including `TIProjectTemplate.json` and
`TITechTemplate.json`, at `<game>/DLC_Content/DarkSkies/<Scenario>/`. The
`2003_Scenario` set alone adds 30 projects and 3 techs absent from the
`StreamingAssets` base data. No mod prereq resolves only in DLC data, so
the four-part namespace still validates cleanly — but it is not the whole
universe, and items #23 records that (notes row 18).

Verification, output read: `pytest` 11 passed / 2 xfailed; lint ratchet
steady at 1349 with `tests/` still strict-clean; `validate.py` now runs and
its 11 complaints all trace to the known skeletons, finding nothing else
wrong with the mod; `generate_outline.py` writes
`docs/Projects_Outline.md` (604,793 bytes, gitignored); lockstep gate
passing in `--tag` mode.

## v1.1.1 — 2026-07-24

Phase 1 of the tidy-up: give the repo a defensible surface, and kill one
subsystem's worth of duplicated location.

The ask was simply "go ahead" on the plan recorded in `BACKLOG.md`. No new
mod content — the whole change is about where things live.

Layout before: 19 loose files at the root, savegame tooling mixed in with
docs, the LLM subsystem split across two top-level directories
(`ai-worker/` config + `scripts/ai/` code), and one dead directory
(`scripts/utils/`) holding only stale bytecode.

Layout after:

```
scripts/data/   extraction.py, show-data.py, config.py, cleanup_saves.py
scripts/ai/     worker, runner, swarm, helpers, + its config/schema/prompts/staging
data/           campaign_history.csv, space_infrastructure.csv,
                project_effects.txt, update_effects.txt, dashboard_state.json
assets/         longwar.png
```

The root is down to 11 files: the constitution, backlog, README, mod
summary, version, packaging/lint config, the two shell entry points and
the workspace file.

Deletions, all reversible via git: `ai-worker/README.md` documented
`scripts/ai_worker.py` and `ai-worker/config.yml`, neither of which has
existed for some time; `ai-worker/requirements.txt` listed three
dependencies already in the root `requirements.txt`.

**Three real bugs were found and fixed while doing this**, all of the same
family — a path that pointed somewhere plausible but wrong:

1. `scripts/ai/runner.py` computed `ROOT` with three `..` segments
   instead of two, so it resolved to the repo's *parent* and `AI_DIR` to a
   directory that does not exist. The runner could never load its prompts,
   config or the `Mods/` templates. `worker.py` had two `..` and worked —
   which is exactly why the bug survived (notes row 13).
2. `scripts/tools/project_list.sh` read
   `/home/martin/Games/TerraInvicta/templates/TIProjectTemplate.json`,
   which does not exist on this machine; the real location is the repo's
   `Game-ModsDir` symlink (notes row 14).
3. `show-data.py` looked for `dashboard_state.json` relative to the
   *current working directory*, so the dashboard's preferences silently
   reset whenever streamlit was launched from anywhere else. Now derived
   from `config.py`.

`config.py`'s `BASE_DIR` is no longer a hardcoded absolute path — it is
derived from the file's own location, so the checkout is relocatable.

Verification, output read: `python3 -m pytest` → 11 passed, 2 xfailed
after the moves; both AI modules imported and their resolved paths
printed (`runner.ROOT` = repo root, `AI_DIR` = `scripts/ai`, all five
config files present); `scripts/data/config.py` imported with every path
constant checked against the filesystem; `cleanup_saves.py --help` and
`extraction.py` (import, since it has no argparse and `--help` starts the
watchdog) run clean; streamlit served **HTTP 200** from
`scripts/data/show-data.py` on a scratch port, then was stopped and the
port confirmed free; `runme.sh status` still reports all three processes;
lint ratchet 1353 → **1349** (config.py got shorter); every remaining
reference to a moved path in README, AGENTS.md, `docs/SCRIPTS.md`,
`docs/MODULES.md` and `tests/AGENTS.md` updated and re-grepped.

## v1.1.0 — 2026-07-24

Adopt the `agents-template` workflow: a project constitution, a backlog,
an evidence log, module docs, and a version/tag/changelog lockstep gate.

The ask: *"I have a pretty massive tasks lined up for today… I've pulled
in a git clone of my preferred working habits into the folder
github-agents-template/; if you could start there and get a feeling for
how we can hopefully run this."* The template's premise is that the
process should live in versioned files a harness must read plus
executable checks it cannot argue with, so it survives changes of model
and harness — which is exactly the problem here: several thousand lines
of Python, no docs, no tests, and an LLM integration that only worked
while a particular local Ollama happened to be running.

What this version does:

- **Replaces `AGENTS.md`.** The old file was actively misleading: it
  documented `pip install -e .` when the repo has no packaging file, and
  listed `pytest`/`flake8` commands that were not installed. It also
  carried the `{N}` localization specifier table, which is project
  *state* and belongs in the evidence log. The new constitution is short,
  contains only rules true in every session, and every Golden Rule cites
  the probe that earned it.
- **Seeds the corpus.** `BACKLOG.md` (15 numbered items plus this
  handover), `docs/notes.md` (11 evidence rows), `docs/history/CHANGELOG.md`,
  `docs/MODULES.md`, `tests/AGENTS.md`.
- **Installs the lockstep gate.** `tools/check_structure.sh` enforces
  `VERSION` == `Mods/ModInfo.json` == changelog head, and `--tag` mode
  additionally requires the newest git tag. Deviation from the template:
  the version lives in its own `VERSION` file rather than being scraped
  from `ModInfo.json`, because that file stores `"1.0"` (two parts, notes
  row 8) and grep-scraping a player-visible metadata file is fragile.
  A project-specific check asserts the two agree.
- **Tags the baseline.** `v1.0.0` is an annotated tag on the old `main`
  HEAD (`b719afe`), so the 189 commits of history before the workflow
  existed have a named boundary.

The most valuable thing this version produced was not code but
correction. Probing the data before writing rules changed two intended
rules and caught a would-be catastrophic "fix":

- A prereq check against `TIProjectTemplate.json` alone reports **225**
  dangling references. All 225 are false positives: 214 are base-game
  techs/projects and 11 are mod tech gates (notes rows 2-3). Acting on
  that report would have rewritten prereqs across most of the mod.
- The old `AGENTS.md` implied `{N}` placeholders were a localization-wide
  convention. They appear in exactly one file — `TIEffectTemplate.en` —
  and in none of the other 15 (notes row 4).
- 11 project entries are empty skeletons with null cost, category,
  prereqs, effects and no localization at all (notes row 6). The old docs
  claim 1,128 projects; the real count is 1,139.

Alternatives rejected: copying the template verbatim (its commands do not
exist here — a bad rule is worse than no rule); leaving the template
folder in the repo as untracked debris (moved to
`../agents-template-reference/`, history intact); starting versions at
`v0.1.0` (players already see "1.0" in the mod manager, so the count
continues from there).

Verification shipped: `tools/check_structure.sh` run and its output read,
then mutation-tested by desyncing `ModInfo.json` and `VERSION` separately
(both correctly FAIL, exit 1); `python3 -m pytest` → 11 passed, 2 xfailed,
then mutation-tested by injecting a bogus prereq and a null
`techCategory` (4 tests correctly fail); `tools/lint.sh` → at baseline
1358, and a deliberately bad file correctly trips it. The harness found
two real data bugs on its first run, recorded as items #16 and #17 and
marked `xfail(strict=True)` rather than fixed — both need content
decisions. Lint debt was **not** cleared: 1358 pre-existing violations
remain, under a ratchet. Full details in the v1.1.0 handover in
`BACKLOG.md`.

## v1.0.0 — 2026-07-24

Baseline, tagged retrospectively. LongWar as it stood at commit `b719afe`
(`Merge pull request #44 from MartinUnity/fix-techs-01`), immediately
before the agents-template workflow was adopted.

This entry exists so the lockstep gate has a starting point: it describes
no new work, and the tag is placed on a commit whose own message predates
this file. Contents at this point: 1,139 research projects, 25 tech gates,
plus new weapons, drives, power plants, armor, hulls and hab modules, with
~15.6k lines of Python for generation, validation and balancing, and no
tests.
