# CHANGELOG

One entry per version, NEWEST FIRST. Written for future maintainers: why
the change exists, the user's actual ask (verbatim when it proves why),
what the change does, what alternatives were rejected and why, what
verification shipped with it. Not a diff summary — git already knows the
diff.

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
