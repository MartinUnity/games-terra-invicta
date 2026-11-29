# House style

The rules `scripts/analysis/style.py` enforces, and the measurements they come
from. Nothing here is a preference: every band is the base game's own
distribution, reproducible with `./scripts/tiv.py style --measure`.

## Why this exists

The mod's 1128 projects were named and described by a 2-billion-parameter model
in 2023, all in one shape, and the result is the most-reported problem in the
mod's comments. Two measurements say the style was the problem, not just the
names:

| | base game | the mod |
|---|---|---|
| summaries | 754, median **54** chars, p90 102 | 1128, median **106**, p90 133 |
| descriptions | **59**, median **533** chars, 1–3 paragraphs | **1128**, median **106**, always 1 paragraph |
| `summary` identical to `description` | — | **1122 of 1139** |

Two conclusions follow, and both are encoded below:

1. **The mod's summaries are twice as long as the game's**, in a uniformly
   perfect-sentence voice that no human writer sustains. Variance is part of
   the house style: the base game mixes "We …" (23%), noun phrases ("A training
   regimen and ship module design …") and in-world news ("China seeks hegemony
   over all of East Asia.").
2. **Descriptions are reserved for projects worth a paragraph** — 59 of 754.
   Writing one for every project is the anomaly, and it is also what made the
   review look like 1128 chores instead of ~150.

## The rules

Ids are stable; the gate reports them verbatim, so a reviewer can look one up.

| Id | Applies to | Rule |
|---|---|---|
| `N1`–`N8` | displayName | Not empty; no leading/trailing space; no `Project ` prefix; 3–48 chars; no unrecognised ALL-CAPS acronyms; no trailing full stop; no trailing "Technology" (base game: 1 in 947); no "Tier" (base game: 0 of 947) |
| `S1`–`S5` | summary | Not empty; 20–140 chars; one sentence; no `%`; **no task-verb opening** ("Develop…", "Improve…", "Automate…") |
| `D1`–`D5` | description | Present when required (see `D0`); 250–1200 chars; max 3 paragraphs split by `<br/><br/>`; no empty paragraph; no stray markup |
| `T1` | all three | No internal vocabulary: `multiplier`, `effect`, `contexts`, `alien hate`, `dataName`, `techCategory`, `researchCost`, `factionAvailableChance`, "as an AI", … |
| `T2` | all three | No number that is absent from the facts. The bundle is the only source of truth for digits, which is how "cuts the signal by 28%" is caught even when 28 is correct arithmetic |
| `T3` | all three | No double spaces |
| `N9`–`N12` | displayName | Needs data the text cannot carry: not a name another entry already uses (`N9`), a ladder rung ends with the mark its `dataName` records (`N10`), no retired nickname (`N11`), **and not the label of an effect the entry grants** (`N12`) |

`D0` is a scope rule rather than a check: **a description is needed when the
entry unlocks something concrete or has effects** (`style.description_needed`).
Pure percentage bonuses keep a summary only. On the current data that reserves
descriptions for the projects where a paragraph carries information — the same
choice the base game made 59 times out of 754.

## A name may describe an outcome; it may not be the bonus

`N12` refuses a display name that is, after folding, the label of one of the
entry's own effects: "Ship Laser Damage" on a project that grants
`ShipLaserDamage`, "Particle Laser Damage", "Build Army Priority". Seven
entries shipped that way, and the failure mode is worse than dull prose — a
name taken from an effect *follows the effect when the effect moves*. That is
how five projects ended up called things like "Magnetic Weapons Damage" while
granting laser damage, which took a whole pass to untangle (v2.44.0).

Effect contexts abbreviate ("ShipMagDamage", `ConvMissile`), so the comparison
spells the shorthand out on both sides before folding: `shipboard` → `ship`,
`mag` → `magnetic`, `conv` → `conventional`.

The line is *the bonus's own label*, not statistics in general. "Asteroid
Yield", "Aristocratic Yield" and "Administrative Efficiency" name a programme
and read perfectly well in a research list, so they are not flagged: a name may
describe an outcome, it may not be the name of the number.

## Names are decided by data, not by the writer

Measured on the base game: of **246** projects that unlock exactly one hardware
item, **214 carry that item's name verbatim** (11 contain it, 21 differ). The
mod does this 50 times and differs 46 — which is where "25mm Light Rapid **ETC**
Autocannon" unlocking the gun "25mm Light Rapid Autocannon" comes from.

So `tiv bundle` emits a `name_rule`: when a project unlocks exactly one item the
name is *decided* by that item (with a collision guard, because two mod modules
are both near "Small … Refining Module"), and only the prose is written. The
other 1,040 mod projects are not 1:1 and remain model-named, which is where
review attention belongs.

## What the numbers in a tooltip mean

Never restate them. `{3}`/`{8}`/`{18}` are evaluated by the game from the
effect's `value` (golden rule 3, verified in game — notes row 39) and the effect
line already prints the result. A description that repeats "18%" duplicates the
line above it and, worse, silently goes stale if the value is rebalanced.

## Where the text lives

`Mods/Localization/en/TIEffectTemplate.en` for effect lines;
`TIProjectTemplate.en` / `TITechTemplate.en` for `displayName`, `summary`,
`description`. Keys are `<Template>.<field>.<dataName>`, so renaming a
`dataName` (backlog #31) moves its keys with it.

## Reviewing a draft

1. `./scripts/tiv.py describe --status` — where the run is.
2. Open `reviews/<run>/items/<dataName>.json`: `candidate` is the draft,
   `current` is what ships today, `problems` is why the gate rejected it when
   it did.
3. Judge against this document, not against taste: a draft that passes the gate
   still has to read like the base game, and the base game is the reference, not
   the previous model's output.
