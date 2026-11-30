# Starting the game: what to look out for

A ten-minute pass over a build, in the order the game exposes things. It exists
because the failures that matter are visual and the tests cannot see them: a
name that reads as a number, a rung without its mark, an entry nobody can
research.

Keep the **What changed in this build** table at the bottom current — that is
the part that goes stale and stops being read.

## 1. Before you launch (twenty seconds)

```bash
git log --oneline -1                 # what am I actually testing?
./sync_mods.sh                       # Mods/ -> the game install
./.venv/bin/python scripts/mods/validate.py
./.venv/bin/python -m pytest -q
```

If `sync_mods.sh` has not been run since the last `Mods/` edit, you are testing
the previous build and every observation is worthless.

## 2. Does it load at all?

Launch, and read the log rather than guessing:

```bash
tiv game-log                        # merge confirmations, errors, verdict
tiv game-log --errors               # just what went wrong
tiv game-log --grep "LongWar"
```

- **Crash or error dialog on the main menu** is almost always a template the
  engine cannot parse (a JSON comma) or a `prereqs` entry that resolves to
  nothing. Both have happened; the log names the file.
- `bad mod templates` in the verdict means the engine rejected a file. The log
  quotes the line.
- A warning that the log **predates the current mod state** means you have not
  relaunched since syncing. Relaunch before believing anything.

## 3. The research list

The list is where naming defects live, and there are more of them than the gate
catches. In the research panel, look for:

| What you see | What it is | Where it is recorded |
|---|---|---|
| A name that is a bonus — "Ship Laser Damage", "Build Army Priority" | A project named after its effect (`N12`) | 7 entries re-drafted in v2.55.0; none left |
| Two rows that read the same | Names that fold together (`N9`) | 2 pairs fixed in v2.50.0 |
| A rung with no mark, or "IV" instead of "Mk4" | Ladder mark drift (`N10`) | swept in v2.40.0 |
| "Tier" or "Technology" in a name | `N8` / `N7` | 33 + 1 entries, swept |
| The raw key, e.g. `TIProjectTemplate.displayName.Project_X` | Missing localization | `tiv loc` names every one |
| An entry you can never be offered | `initialUnlockChance: 0` with a small delta, or a prereq nobody can reach | `tiv graph --node NAME` |
| A project that unlocks nothing and grants nothing | An orphan; `tiv loc` and `tiv graph` both see it | ask before deleting — one was a deliberate crutch |

An **orphan** is worth chasing precisely: a project with no effects, no
unlocks, and a prereq that nothing else needs is either a stub someone meant to
finish or dead weight. `Project_PointDefenseArray_T0` was the first kind
(v2.50.0), the two oversized station lasers were the second (v2.51.0).

## 4. The numbers

Hover a few entries and check the tooltip against what the data says:

- **A weapon-damage project** should give more the deeper it sits. A shallow
  one gives +3–7%, a deep one +30% and up (v2.46.0). If two projects at very
  different costs give the same percentage, the banding has drifted.
- **Effect values that render as `+0%`** mean a `{8}`/`{3}` specifier mismatch
  (`docs/notes.md`, the format-specifier table in `AGENTS.md`).
- A **point defense module** that is not offered, or an early base that the AI
  picks off with one ship, means `Project_PointDefenseArray_T0` ("Early Point
  Defense Array") is not being offered — it must be 100%.

## 5. What the AI does

Start a campaign, run it a while on the speed you actually play, and watch:

- does the AI **research** the new tree at all, or sit on the base one?
- does it **build** station modules (the defense arrays in particular)?
- does it **fit** something absurd to a hull (the 4096 cm cannon was fittable
  to a ship mount and the AI used it — that is what mounts are for checking)?

## 6. Reporting

Paste the log tail, the entry name, and what you saw. `tiv game-log --tail 60`
is the useful slice; a screenshot helps for anything visual. The point of this
page is that "something looked wrong" turns into a name and a rule.

## What changed in this build

v3.0.0 is a boundary: nothing player-visible differs from v2.63.0, so a
pass over this build validates the v2 close-out rather than a change.


| Change | What to verify in game |
|---|---|
| **Every project and tech got a new internal name** (v2.60.0) | nothing on screen changed: the same rows, the same display names. **Existing saves lose their research state**, so pass this build on a new game. The check is that the tree loads at all and that 1,137 projects are still there |
| Three names came back after a bad apply (v2.58.0) | "Xeno Cognition Archive" and "Genesis Waterworks" are the rows you read, not "XenoCognition" / "AquaGenesis" |
| The point-defense stopgap is now **Improvised Point Defense** (v2.62.0) | the project and the module both read "Improvised Point Defense", and it sits *below* "Point Defense Array" |
| The MC-masking ladder uses one convention (v2.62.0) | five rungs read Basic / Intermediate / Advanced / Expert / Master, none mixing `Mk2` with `- Expert` |
| Weapon damage rungs banded by `cost_to_reach` (v2.45–v2.46) | shallow grants small, deep grants large, in all four families |
| The early point-defense stopgap is offered at 100% (v2.50.0) | the project appears early and the module is buildable |
| Two oversized station lasers deleted (v2.51.0) | the 2048/4096 cm cannons are gone from guns and from the tree |
| Two folded name pairs split (v2.50.0) | no duplicate rows in the water-mining or research-boost families |
| `friendlyName` realigned with the displayed name (v2.47.0) | `tiv find <name>` finds what the screen shows |
| 7 names that were their own bonus re-drafted, 312 descriptions de-slopped (v2.55.0) | no name reads as a number; no two descriptions open the same way |
