#!/usr/bin/env python3
"""Draft display names, summaries and descriptions -- resumably.

Step A4 of `docs/CONTENT_PLAN.md`. Three properties matter more than the
prompt text, because the prompt can be tuned and the rest cannot be
recovered:

1. **It never writes `Mods/`.** Candidates land in `reviews/<run>/items/`,
   one file per entry, with the raw response kept so a bad batch can be
   reproduced instead of guessed at.
2. **It resumes.** The endpoint serves one caller at a time and the whole
   job is ~29 hours at a measured ~90 s per entry, so a run is a sequence of
   sittings. `--limit N` finishes a chunk; re-running the same command
   continues from the first unfinished entry (`scripts/ai/job.py`).
3. **Gates decide, not the model.** `style.check` runs before anything is
   recorded as acceptable, and a failing entry is recorded as `failed` with
   its problems rather than silently retried forever.

    ./scripts/tiv.py describe --new Project_X Project_Y --limit 2
    ./scripts/tiv.py describe --status
    ./scripts/tiv.py describe --limit 10 --interval 5

Read-only with respect to the mod: `--dry-run` touches nothing at all.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for extra in (
    SCRIPT_DIR,
    os.path.join(REPO_ROOT, "scripts"),
    os.path.join(REPO_ROOT, "scripts", "analysis"),
):
    if extra not in sys.path:
        sys.path.insert(0, extra)

import bundle as bundle_module  # noqa: E402
import job as job_module  # noqa: E402
import style as style_module  # noqa: E402
from ai import client as ai_client  # noqa: E402

STYLE_VERSION = "style-v20"

STYLE_PROMPT = """You are writing in-game text for Terra Invicta, a hard
science-fiction grand strategy game. You are given a bundle of facts about one
research project or technology. Write its name, summary and description.

HOUSE STYLE (measured from the base game, follow it exactly):
- displayName: a short technical name, 3-48 characters, Title Case, no
  "Project " prefix, no full stop, no marketing words. Keep the mechanic in the
  name: if it unlocks a 25mm ETC autocannon, the name says 25mm and ETC.
- If "name_rule.kind" is "hardware", the name is DECIDED: use
  "name_rule.suggested" exactly, character for character. That is the house
  rule, not a suggestion -- in the base game 214 of 246 projects that unlock
  a single item carry that item's name. If that name is longer than 48
  characters or drags a clause after a dash ("... - only for small bases"),
  keep the core designation and drop the clause: those are template leftovers
  in the item's own name, and the length rule rejects them anyway.
- The nickname "Maelstrom" is RETIRED: never use it, in the name or anywhere
  in the text. If "current.displayName" contains it, the name must change --
  that is the one case where keeping the shipped name is wrong.
- Otherwise "current.displayName" is a DRAFT, not the answer. Keep it only
  if it already matches the mechanics. If it names the wrong thing -- wrong
  calibre, wrong weapon, wrong module, a tier that does not exist, a mechanic
  it does not have -- replace it. Saying the same thing more neatly is not
  the job.
- summary: ONE sentence, 20-140 characters, describing what the work does.
  This is what the research list shows. Do not open with a task verb
  ("Develop...", "Improve...", "Automate..."): use a noun phrase ("A bridge
  from Europe to Africa."), first person ("We track signs of alien
  activity."), or an in-world statement. Vary the opening between entries:
  the base game is roughly a quarter first-person and the rest noun phrases and
  in-world statements. A batch that is uniformly "We ..." -- or uniformly noun
  phrases -- reads like one author on one afternoon (notes row 46).
- description: 2-3 paragraphs of 250-1200 characters total, separated by the
  literal token <br/><br/>. Sober in-world engineering prose, first person
  plural. Explain what the work achieves and why it matters.
- Do not open the description with a formula. In the 1,044-entry run, 284
  entries opened with "We refine the ..." (99), "We have spent ..." (75),
  "The work is ..." (56), "We have tuned ..." (30) or "We are not ..." (24).
  The base game opens 0 of 60 descriptions with any of them. Start from the
  concrete thing instead: the machine, the place, the constraint, or who
  wanted it.
- NEVER write a number or a percentage. Not a salvo size, not a cooldown, not
  a mass, not a magazine depth, not a tier, not a power draw. The game prints
  those on its own stat line, one line below the text you are writing. The only
  digits allowed are part of a designation ("25mm", "155mm", "4GW"). If you
  find yourself writing "salvo of 8" or "different tier", delete the number
  and describe the consequence instead.
- NEVER use internal vocabulary: no "multiplier", "effect", "contexts",
  "alien hate", "dataName", "techCategory". Write about the world, not the
  data model.
- Do not invent mechanics that are not in the bundle.
- When "unlocks" contains hardware (a hab module, a weapon, a drive, a hull)
  with a description or stats, THAT is what the project delivers. Describe the
  hardware and what it lets us do, using its own words where they help.
  Its stats are context for you, NOT text for the reader: never copy them into
  the prose. "The salvo is 16 shots, with a magazine of 12000 rounds" failed
  eleven entries in a row -- the game prints those numbers itself, one line
  below your paragraph.
- LADDERS: 106 entries in this mod are six steps of one line (the "family"
  block lists them, and the dataName ends in L2/lvl3/T4). The steps must be
  tellable apart, and the base game's way of telling models apart is a number:
  "Heavy Railgun Battery Mk2". So keep the core name and add Mk2, Mk3, ... in
  that style. Never write "Tier 3", never a bare "L3"/"T4", and never give two
  entries the same name -- if the family block shows a sibling already called
  what you were about to write, that is the difference you must show.
- A suffix like "T3" or "T6" in the dataName is a tier marker, and a
  "Mk_II" on a project is a model number: both are bookkeeping. Never
  translate them into the name -- "Cascade Extraction: Water Tier V" fails
  `N8`, and the tree already shows the tier by position. Hardware keeps its
  own designation ("140mm Tungsten Autocannon ETC").
- Never end a name with "Technology". The base game does it 1 time in 947
  entries; "Advanced Quantum Core Fission Reactor Technology" is the shape
  that reads as generated. Name the thing, not the category (notes row 52).
- A name is a LABEL, not a sentence: no qualifiers, no "only for ...", no
  "for use in ...", no trailing clause. "Automated Point Defense Array" is a
  name; "Automated Point Defense Array - only for small autonomous bases or
  platforms." is a description that lost its way (notes row 46).
- "current.summary" and "current.description" are the text we are REPLACING,
  written by a model that had no facts. Do not inherit their claims: after the
  name rule renamed the 25mm autocannon correctly, the prose still repeated the
  old text's "ETC" (notes row 44). Read them to see what to avoid, not to copy.
- Never guess at engineering detail the bundle does not contain: no feedstock,
  no catalysts, no specific machinery that is not in the hardware description.
- Never enumerate what the project unlocks, or the "affects" list. The game
  already shows unlocks in its own panel; repeating them is a table, not prose.
- "affects" says which game systems an effect touches. Use it to understand the
  work. NEVER list it in prose: no "improves mining, welfare, military
  production and resource distribution" -- that is a table, not a sentence.

Return ONLY this JSON, nothing else:
{"displayName": "...", "summary": "...", "description": "..."}
If the bundle marks description_needed false AND its kind is "project", return
"" for description. A technology (kind "tech") always gets one: it is a named
concept in the tree, so an empty description leaves a blank panel.
"""

HARDWARE_PROMPT = """You are correcting the displayed text of ONE item of
hardware in a Terra Invicta mod: a weapon, drive, hab module, radiator, armour
or hull.
This is not a project about the item -- it is the item itself.

- Return ONLY {"displayName": "...", "description": "..."}. Do NOT return a
  summary: hardware shows none in the game.
- displayName: the machine's own designation, in the base game's style --
  "Heavy Railgun Battery Mk2", "30mm Autocannon", "Fission Reactor Array".
  Keep the words that say what it is and what it is for. Drop marketing
  adjectives and quotation-marked nicknames ("Unbridled rage", the quoted
  "Maelstrom"), and write successive models as Mk2 / Mk3, never "Version Two".
  3-48 characters, no trailing full stop.
- description: ONE sentence, 40-240 characters, saying what the item does in
  play and where it fits -- "Rapid-fire autocannon useful in a defensive role
  or against unarmored targets." is the base game's own shape for a gun.
  Hardware gets one sentence (base median: 81 characters); a project is the
  thing that gets paragraphs.
- NEVER write a number or a percentage. The game prints the stat line directly
  under your sentence. The only digits allowed are part of a designation
  ("30mm", "Mk2" when it is already in the name).
- Do not invent mechanics. "stats" is what the item actually does; "siblings"
  are the neighbouring models, which must not end up with the same name.
- The nickname "Maelstrom" is RETIRED: never use it, in the name or anywhere in
  the text. If "current.displayName" contains it, the name must change -- that
  is the one case where keeping the shipped name is wrong.
- "current" is the text we are replacing, written by a model with no facts.
  Read it to see what to avoid, never to copy.
"""


# Two base-game entries as few-shot exemplars of the target voice: one project
# with real prose, one hab module (short, factual). Measured, not invented --
# they are quoted from Game-ModsDir-Localization at run time, so if the game's
# own text changes the exemplars change with it.
EXEMPLARS = (
    ("TIProjectTemplate", "Project_TheirSignatures"),
    ("TIHabModuleTemplate", "AdministrationNode"),
)


def exemplar_block(context) -> str:
    lines = ["\nEXAMPLES of the house voice (base game, do not copy content):"]
    for template, name in EXEMPLARS:
        text = context.loc.get(f"{template}.description.{name}")
        summary = context.loc.get(f"{template}.summary.{name}")
        if not text:
            continue
        lines.append(f"- {name.replace('Project_', '')}: {summary or ''}")
        lines.append(f"  {text.strip()[:600]}")
    return "\n".join(lines) + "\n"


PROMPT_SHA = hashlib.sha256(
    (STYLE_PROMPT + STYLE_VERSION).encode("utf-8")
).hexdigest()[:12]

JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)


class Stop:
    """Cooperative stop: finish the entry in flight, then leave cleanly."""

    def __init__(self) -> None:
        self.requested = False
        self.signum = None

    def install(self) -> "Stop":
        def handler(signum, _frame):
            self.requested = True
            self.signum = signum
            print(
                f"\nreceived signal {signum}; finishing the current entry "
                "and saving. Run the same command again to resume.",
                flush=True,
            )

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, handler)
            except (ValueError, OSError):  # pragma: no cover - non-main thread
                pass
        return self


def repair_block(previous: dict | None) -> str:
    """The gate's complaints about the last attempt, in the model's own terms.

    Re-rolling blind wastes a call and usually reproduces the same mistake; the
    model cannot see what was wrong with it. Naming the rule and quoting the
    offending sentence turns a retry into a correction (notes row 51).
    """
    if not previous:
        return ""
    problems = previous.get("problems") or []
    candidate = previous.get("candidate") or {}
    if not problems or not candidate:
        return ""
    lines = ["\nYOUR PREVIOUS ATTEMPT WAS REJECTED. Fix exactly these "
             "problems and change nothing else:"]
    for problem in problems:
        lines.append(f"- {problem.get('rule')}: {problem.get('message')}")
    lines.append("Previous answer:")
    for field in ("displayName", "summary", "description"):
        value = candidate.get(field)
        if value:
            lines.append(f"  {field}: {json.dumps(value)}")
    return "\n".join(lines) + "\n"


def build_prompt(bundle: dict, context=None,
                 previous: dict | None = None) -> str:
    facts = json.dumps(bundle, indent=1, ensure_ascii=False)
    examples = exemplar_block(context) if context is not None else ""
    repair = repair_block(previous)
    body = (HARDWARE_PROMPT if bundle.get("kind") == "hardware"
            else STYLE_PROMPT)
    return f"{body}{examples}{repair}\nBUNDLE:\n{facts}\n"


def parse_answer(raw: str) -> dict:
    """Extract the JSON object, tolerating prose or a code fence around it."""
    match = JSON_BLOCK.search(raw or "")
    if not match:
        raise ValueError("no JSON object in the answer")
    payload = json.loads(match.group(0))
    if not isinstance(payload, dict):
        raise ValueError("answer was not a JSON object")
    return payload


def process_one(
    name: str,
    context: bundle_module.Context,
    run: job_module.Run,
    chat,
    temperature: float,
    dry_run: bool = False,
    context_chars: int = 24000,
    reasoning_effort: str | None = "xhigh",
    model: str | None = None,
    timeout: int = 900,
    previous: dict | None = None,
    taken: dict | None = None,
) -> dict:
    """One entry: bundle, ask, gate, record. Returns what was recorded.

    `taken` maps a folded display name to the entry using it: the names drafted
    by earlier entries of the same run, so a duplicate inside one batch fails
    the gate instead of shipping two identical rows to the research list.
    """
    bundle = (
        context.hardware_bundle(name, max_chars=context_chars)
        if context.kind(name) == "hardware"
        else context.rich_bundle(name, max_chars=context_chars)
    )
    if not bundle.get("known"):
        return {
            "dataName": name,
            "status": job_module.FAILED,
            "problems": [{"rule": "X1", "message": "not in merged tables"}],
        }
    prompt = build_prompt(bundle, context, previous)
    if dry_run:  # no model call, no writes
        return {
            "dataName": name,
            "status": "dry-run",
            "prompt_chars": len(prompt),
            "description_needed": bundle["description_needed"],
        }

    started = time.time()
    usage: dict = {}
    try:
        raw = chat(prompt, temperature=temperature,
                   usage_out=usage,
                   reasoning_effort=reasoning_effort, model=model,
                   timeout=timeout)
    except Exception as exc:  # noqa: BLE001 - one entry must not end the run
        # A read timeout killed a 16-entry batch at entry 7 while the user was
        # away; the work already done was fine, the run just stopped. An
        # endpoint that is slow, restarting or serving someone else is the
        # normal case for this job, so the failure is recorded and the loop
        # moves on (the job retries it later).
        payload = {
            "dataName": name,
            "status": job_module.FAILED,
            "verdict": "error",
            "error": f"{type(exc).__name__}: {exc}",
            "latency_s": round(time.time() - started, 1),
            "timestamp": job_module.now_iso(),
            "problems": [{"rule": "X3", "message": "model call failed"}],
            "bundle": bundle,
        }
        run.record(name, payload)
        return payload
    latency = time.time() - started
    try:
        answer = parse_answer(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        payload = {
            "dataName": name,
            "status": job_module.FAILED,
            "verdict": "fail",
            "error": f"{type(exc).__name__}: {exc}",
            "raw": raw,
            "latency_s": round(latency, 1),
            "timestamp": job_module.now_iso(),
            "problems": [{"rule": "X2", "message": "unparseable answer"}],
            "bundle": bundle,
        }
        run.record(name, payload)
        return payload

    # `grade` covers the shipped text; the registry of names drafted so far in
    # this run is the half only the runner can see (notes row 56).
    problems = context.grade(name, bundle, answer)
    proposed = (answer.get("displayName") or "").strip()
    if proposed and taken:
        other = taken.get(style_module.fold_name(proposed))
        # Per kind, like `name_collision` and the reviewer: a project may carry
        # the name of the item it unlocks -- 214 of 246 base-game projects do
        # -- so a hardware item's draft is not a reason to refuse the project.
        # Kind-blind, this refused "Hypervelocity Kinetic Cannon Mk2" against
        # its own gun (notes row 75).
        kinds = (context.kind(other), context.kind(name)) if other else ()
        same_kind = bool(kinds) and (kinds[0] == kinds[1] or None in kinds)
        if other and other != name and same_kind:
            problems.append({
                "rule": "N9",
                "message": f"displayName is already used by {other}",
            })
    flags = []
    current_name = (bundle.get("current") or {}).get("displayName") or ""
    rule = (bundle.get("name_rule") or {}).get("kind")
    unchanged = current_name and (
        (answer.get("displayName") or "").strip() == current_name.strip()
    )
    if unchanged and rule == "hardware":
        # Keeping the name here is correct: the data decided it.
        flags.append("name_from_rule")
    elif unchanged:
        flags.append("name_unchanged")
    if style_module.opening_kind(answer.get("summary")) == "first_person":
        flags.append("we_opening")
    payload = {
        "dataName": name,
        "status": job_module.DONE if not problems else job_module.FAILED,
        "verdict": "pass" if not problems else "fail",
        "flags": flags,
        "candidate": {
            "displayName": answer.get("displayName"),
            "summary": answer.get("summary"),
            "description": answer.get("description"),
        },
        "current": bundle["current"],
        "problems": problems,
        "raw": raw,
        "model": run.manifest.get("model"),
        "style_version": STYLE_VERSION,
        "prompt_sha": PROMPT_SHA,
        "latency_s": round(latency, 1),
        "usage": usage,
        "timestamp": job_module.now_iso(),
        "attempt": (previous or {}).get("attempt", 1) + 1 if previous else 1,
        "bundle": bundle,
    }
    if previous:
        history = list(previous.get("history") or [])
        history.append({
            "attempt": previous.get("attempt", 1),
            "candidate": previous.get("candidate"),
            "problems": previous.get("problems"),
            "timestamp": previous.get("timestamp"),
        })
        payload["history"] = history
    run.record(name, payload)
    return payload


def rejected_with_reasons(run: job_module.Run, context,
                          taken: dict | None = None) -> dict[str, list]:
    """`{entry: problems}` for drafts that do not pass today's gate.

    Includes the sibling collisions the live run checks: a draft can be unique
    against everything shipped and still repeat a name another entry in the
    same batch took, which is how three renames became "Control Point
    Capacity" (notes row 56). Only the later of a pair is blamed, so a repair
    asks one of them to move instead of both.
    """
    results = {}
    for name in run.manifest["items"]:
        result = run.result(name)
        if result:
            results[name] = (result, context.recheck(result))
    # A name taken by an entry outside this run is the same defect as one
    # taken inside it, and the live gate already refuses it that way; a repair
    # that re-graded against shipped text alone left four collisions in place
    # and reported "1 of 1 rejected" (notes row 70).
    for name in list(results):
        candidate = results[name][0].get("candidate") or {}
        shown = candidate.get("displayName") or ""
        other = (taken or {}).get(style_module.fold_name(shown))
        if shown and other and other != name:
            results[name][1].append({
                "rule": "N9",
                "message": f"displayName is already used by {other}",
            })
    duplicates = style_module.duplicate_names([
        (name,
         (results[name][0].get("candidate") or {}).get("displayName") or "",
         context.kind(name) or "other")
        for name in sorted(results) if not results[name][1]
    ])
    out = {}
    for name, (_, problems) in results.items():
        problems = list(problems)
        if name in duplicates:
            problems.append({
                "rule": "N9",
                "message": f"displayName is already used by "
                           f"{duplicates[name]}",
            })
        if problems:
            out[name] = problems
    return out


def rejected_items(run: job_module.Run, context=None,
                   taken: dict | None = None) -> list[str]:
    """Entries that do not pass the gate *as it is now*.

    Re-graded rather than trusted: the recorded verdict is from the rules of
    the run's own morning, and three of them (`N7`, `N8`, the `T4` own-name
    allowance) arrived afterwards. Retrying only the recorded failures would
    leave a draft in place that today's gate rejects.
    """
    if context is not None:
        return list(rejected_with_reasons(run, context, taken))
    out = []
    for name in run.manifest["items"]:
        result = run.result(name) or {}
        if result.get("verdict") not in ("fail", "error"):
            continue
        attempts = run.manifest["items"][name].get("attempts", 0)
        if attempts >= job_module.MAX_ATTEMPTS:
            continue
        out.append(name)
    return out


def render_status(run: job_module.Run) -> str:
    counts = run.counts()
    eta = run.eta_seconds()
    hours = f"{eta / 3600:.1f}h" if eta else "unknown"
    return (
        f"run {counts['run']} ({counts['model']})\n"
        f"  total {counts['total']}  done {counts['done']}  "
        f"pending {counts['pending']}  exhausted {counts['exhausted']}  "
        f"(failed on last attempt: {counts['errored']})\n"
        f"  estimated remaining: {hours}"
    )


def resolve_model(args, reviews: str) -> str | None:
    """Flag, then the run being read, then None (the caller's default).

    Inheritance matters: a repair is a second attempt at the same text, and
    the endpoint serves one model at a time. Repairing an Inkling run against
    whatever the default alias happens to be returned HTTP 500 thirteen times
    in a row (notes row 54).
    """
    if args.model:
        return args.model
    if args.repair or args.run:
        peek = (
            job_module.Run.open(args.run) if args.run
            else job_module.Run.latest(reviews)
        )
        if peek is not None and peek.manifest.get("model"):
            return peek.manifest["model"]
    # Never None: the profile (thinking level, context budget) is looked up
    # from the id, and an unresolved id silently runs a 16K model on the 24K
    # defaults.
    return ai_client.resolve_model()


def taken_names(runs: list) -> dict[str, str]:
    """Which entry is using each display name across these runs' drafts."""
    out: dict[str, str] = {}
    for run in runs:
        for name in run.manifest["items"]:
            result = run.result(name)
            if not result or result.get("verdict") != "pass":
                continue
            shown = (result.get("candidate") or {}).get("displayName")
            if shown:
                out.setdefault(style_module.fold_name(shown), name)
    return out


def chain_taken(paths: list[str] | None) -> dict[str, str]:
    """Names accepted in other runs, so a re-draft cannot quietly reuse one.

    A run only sees the names it drafted itself, and the collision that
    matters at the end is against the whole chain: `Project_Resource_Focus`
    and `Project_Material_Focus` were drafted in separate runs and both came
    back "Economy Investment Focus", which no single run can notice and which
    `apply` refuses (notes row 69).
    """
    out: dict[str, str] = {}
    for path in paths or ():
        out.update(taken_names([job_module.Run.open(path)]))
    return out


def rename_candidates(context) -> dict[str, dict]:
    """Shipped entries whose current name breaks a naming rule.

    A rename pass is deliberately narrow: the model keeps a name unless it is
    clearly wrong, so asking it to reconsider all 1,153 produces churn on names
    that are fine ("Academia Prime"). Asking it to reconsider the 37 names that
    fail `N4`/`N7`/`N8` today produces exactly the names that need work.
    """
    out = {}
    for name in context.mod_names():
        current = context.in_game_name(name) or ""
        problems = style_module.check_name(current)
        # `N12` needs the entry's own effects, which `check_name` does not
        # take, so a name that is its own bonus's label is asked for here --
        # the rule itself lives in one place (`Context.effect_label_clash`).
        clash = style_module.effect_label_clash(
            current, context.bundle(name).get("affects")
        )
        if clash:
            problems = list(problems) + [{
                "rule": "N12",
                "message": (
                    f"displayName is the label of an effect it grants "
                    f"({clash!r}); name the thing, not the bonus"
                ),
            }]
        if problems:
            out[name] = {
                "dataName": name,
                "candidate": {"displayName": current},
                "problems": problems,
                "attempt": 1,
            }
    return out


def exclude_recorded(names: list[str], runs: list[str],
                     reviews: str) -> list[str]:
    """Drop names that a previous run already recorded a result for.

    Chunking the 1,153-entry bulk means several runs against the same set, and
    re-drafting 200 finished entries because the queue was rebuilt from
    `--all` would double the cost of the whole job.
    """
    recorded: set[str] = set()
    for path in runs:
        other = job_module.Run.open(
            path if os.path.isdir(path) else os.path.join(reviews, path)
        )
        recorded.update(n for n in other.manifest["items"] if other.result(n))
    return [n for n in names if n not in recorded]


CLICHES = (
    "we refine", "we have spent", "the work is", "we have tuned", "we are not",
    "this effort", "it is not", "the work builds",
)


def cliche_problems(results: dict) -> dict[str, list]:
    """Drafts that open with one of the measured filler openings.

    Deliberately a *repair* reason and not a gate rule: a gate judges one entry
    and cannot see that 99 descriptions start "We refine the ...", but shipping
    that is the "one author on one afternoon" complaint the phase exists to
    fix. Base game: 0 of 60 descriptions open with any of these (notes row 64).

    The phrases are the measurement, so the entry does not need company to be a
    defect. It used to need it: an opening was flagged only when twenty entries
    *in the same run* shared it, and a run holds sixteen, so the rule could not
    fire for small runs -- seven descriptions sat unrepaired through two runs
    while the pass reported "nothing to repair" (v2.48.0, notes row 87).
    """
    out = {}
    for name, (result, problems) in results.items():
        if problems:
            continue
        text = ((result.get("candidate") or {}).get("description")
                or "").lower()
        for phrase in CLICHES:
            if text.startswith(phrase):
                out.setdefault(name, []).append({
                    "rule": "S6",
                    "message": f"description opens with {phrase!r}, one of "
                               f"the measured filler openings (312 of 1,139 "
                               f"shipped descriptions; base game 0 of 60)",
                })
                break
    return out


def plan_repair(source, context, limit: int, deslop: bool = False,
                taken: dict | None = None,
                only: list[str] | None = None) -> tuple[list[str], dict]:
    """What a repair pass would attempt, and what to tell the model about it.

    The complaints are re-graded rather than read from the run: a draft that
    passed `style-v12` can fail `style-v14`, and handing the model yesterday's
    verdict wastes the call.
    """
    reasons = rejected_with_reasons(source, context, taken)
    if deslop:
        results = {}
        for name in source.manifest["items"]:
            result = source.result(name)
            if result:
                results[name] = (result, reasons.get(name, []))
        for name, problems in cliche_problems(results).items():
            reasons.setdefault(name, []).extend(problems)
    # Filter before the limit, or `--only` names outside the first N are
    # silently dropped and the run reports "nothing pending".
    rejected = list(reasons)
    if only:
        keep = set(only)
        rejected = [name for name in rejected if name in keep]
    rejected = rejected[: max(limit, 0)]
    previous_map = {}
    for name in rejected:
        previous = dict(source.result(name))
        previous["problems"] = reasons[name]
        previous_map[name] = previous
    return rejected, previous_map


def prepare(args, context, model, reviews: str, parser, taken=None):
    """Build the run this invocation works on.

    Returns `(run, previous_map, pending)`, or None when there is nothing to do
    (a dry run has already printed what it would do). `pending` is None when
    the run's own queue should be used, which is the resume case.
    """
    if args.repair:
        source = (
            job_module.Run.open(args.run) if args.run
            else job_module.Run.latest(reviews)
        )
        if source is None:
            parser.error("no run to repair")
        rejected_all = rejected_items(source, context, taken)
        names, previous_map = plan_repair(source, context, args.limit,
                                          args.deslop, taken, args.only)
        if not names:
            print(f"nothing to repair in {os.path.basename(source.root)}")
            return None
        if args.dry_run:
            for name in names:
                rules = [p["rule"] for p in previous_map[name]["problems"]]
                print(f"  would repair {name}: {', '.join(rules)}")
            print("dry run: nothing written")
            return None
        run = create_run(names, model, reviews)
        print(
            f"repairing {len(names)} of {len(rejected_all)} rejected "
            f"entries from {os.path.basename(source.root)} "
            f"as {os.path.basename(run.root)}"
        )
        return run, previous_map, names

    if args.rename:
        previous_map = rename_candidates(context)
        names = sorted(previous_map)
        if args.only:
            # Filter before the run is created, not after: the queue is
            # truncated by `--limit` and filtered by `--only` at run time, so a
            # name that made it into the manifest but is not in `--only` stays
            # `pending` forever and `--status` reports work that will never
            # happen (notes row 95).
            keep = set(args.only)
            names = [name for name in names if name in keep]
        if not names:
            print("no shipped name breaks a naming rule")
            return None
        if args.dry_run:
            for name in names:
                rules = [p["rule"] for p in previous_map[name]["problems"]]
                shipped = previous_map[name]["candidate"]["displayName"]
                print(f"  would rename {name} ({', '.join(rules)}): "
                      f"{shipped}")
            print(f"dry run: {len(names)} names would be re-drafted")
            return None
        run = create_run(names, model, reviews)
        print(f"renaming {len(names)} shipped names as "
              f"{os.path.basename(run.root)}")
        return run, previous_map, None

    if args.new or args.all:
        names = (context.mod_names(hardware=args.hardware) if args.all
                 else args.new)
        if args.exclude:
            kept = exclude_recorded(names, args.exclude, reviews)
            print(f"excluding {len(names) - len(kept)} entries already "
                  f"drafted")
            names = kept
        if args.dry_run:
            prompts = [build_prompt(context.bundle(n)) for n in names[:3]]
            print(f"dry run: {len(names)} entries would be queued; "
                  f"sample prompt {len(prompts[0])} chars")
            return None
        run = create_run(names, model, reviews)
        print(f"started {os.path.basename(run.root)} "
              f"with {len(names)} entries")
        return run, {}, None

    run = (
        job_module.Run.open(args.run) if args.run
        else job_module.Run.latest(reviews)
    )
    if run is None:
        parser.error("no run to resume; use --new NAME... or --all")
    if args.retry_exhausted:
        retired = [
            name for name, state in run.manifest["items"].items()
            if state.get("attempts", 0) >= job_module.MAX_ATTEMPTS
            and not run.is_done(name)
        ]
        for name in retired:
            run.manifest["items"][name]["attempts"] = 0
        if retired:
            run.save()
            print(f"reset attempts on {len(retired)} retired entries")
    if args.regrade:
        moved = regrade_failures(run)
        if moved:
            print(f"regraded {moved} failure(s) that pass today's gate")
    print(render_status(run))
    return run, {}, None


def regrade_failures(run: job_module.Run) -> int:
    """Mark failures that today's gate passes, so a resume does not re-draft.

    A run records the verdict of the gate it ran under, and the rules move:
    v2.31.0 taught `T2` that `x6` is a hardpoint count, which cleared 163 of
    164 hardware drafts. Without this, repairing a batch pays the model to
    rewrite work that was already right -- and rewrites it differently, since
    a second draft is not the first one.

    The failure is kept as evidence rather than erased: `regrade` records what
    the old verdict was and the timestamp that cleared it.
    """
    context = bundle_module.Context()
    moved = 0
    for name in list(run.manifest["items"]):
        if run.is_done(name):
            continue
        item = run.result(name)
        if not item or not item.get("candidate"):
            continue
        if context.recheck(item):
            continue
        item["regrade"] = {
            "at": job_module.now_iso(),
            "cleared": sorted(
                {p.get("rule") for p in item.get("problems") or []}
            ),
        }
        item["status"] = job_module.DONE
        item["verdict"] = "pass"
        item["problems"] = []
        job_module.atomic_write_json(run.item_path(name), item)
        state = run.manifest["items"][name]
        state["status"] = job_module.DONE
        state["verdict"] = "pass"
        state["gates"] = []
        moved += 1
    if moved:
        run.save()
    return moved


def create_run(names: list[str], model: str | None, reviews: str):
    return job_module.Run.create(
        names,
        model=model,
        style_version=STYLE_VERSION,
        prompt_sha=PROMPT_SHA,
        parent=reviews,
    )


def main(
    argv: list[str] | None = None,
    chat=None,
    reviews: str | None = None,
) -> int:
    """`chat` and `reviews` are injection seams for the tests."""
    reviews = reviews or os.environ.get("TI_REVIEWS_DIR") \
        or job_module.REVIEWS
    parser = argparse.ArgumentParser(
        description="Draft naming for entries, resumably, into reviews/."
    )
    parser.add_argument("--new", nargs="+", metavar="NAME",
                        help="start a run over these entries")
    parser.add_argument("--all", action="store_true",
                        help="start a run over every mod project and tech")
    parser.add_argument("--run", metavar="DIR", help="resume this run")
    parser.add_argument("--status", action="store_true",
                        help="show progress of the newest run")
    parser.add_argument("--limit", type=int, default=5,
                        help="process at most N pending entries (default 5)")
    parser.add_argument("--interval", type=float, default=0,
                        help="seconds to wait between entries")
    parser.add_argument("--temperature", type=float, default=0.4)
    parser.add_argument("--model", default=None)
    parser.add_argument("--dry-run", action="store_true",
                        help="build prompts, call nothing, write nothing")
    parser.add_argument("--context-chars", type=int, default=None,
                        help="budget for the per-entry context block "
                             "(default: the model's profile, else 24000)")
    parser.add_argument("--rename", action="store_true",
                        help="re-draft entries whose shipped name breaks the "
                             "naming rules")
    parser.add_argument("--hardware", action="store_true",
                        help="include the mod's hardware entries (guns, "
                             "drives, hab modules, ...) in the queue")
    parser.add_argument("--exclude", action="append", default=None,
                        metavar="RUN",
                        help="skip entries already recorded in this run")
    parser.add_argument("--deslop", action="store_true",
                        help="with --repair: also re-draft entries whose "
                             "description opens like hundreds of others")
    parser.add_argument("--max-errors", type=int, default=5, metavar="N",
                        help="stop after N consecutive transport errors "
                             "(0 = never); default 5")
    parser.add_argument("--retry-exhausted", action="store_true",
                        help="reset the attempt counter on entries an outage "
                             "retired, so a resume can reach them")
    parser.add_argument("--regrade", action="store_true",
                        help="accept recorded failures that pass today's "
                             "gate, so a resume does not re-draft them")
    parser.add_argument("--only", nargs="+", default=None, metavar="NAME",
                        help="restrict this pass to these dataNames")
    parser.add_argument("--taken-from", action="append", default=None,
                        metavar="RUN",
                        help="treat names accepted in this run as taken, so a "
                             "re-draft cannot reuse one (repeat for a chain)")
    parser.add_argument("--avoid", action="append", default=None,
                        metavar="NAME",
                        help="treat this display name as taken")
    parser.add_argument("--repair", action="store_true",
                        help="re-attempt entries that failed the gate, "
                             "showing the model what it broke")
    parser.add_argument("--timeout", type=int, default=None,
                        help="seconds per model call (default: the model's "
                             "profile, else 900)")
    parser.add_argument("--reasoning-effort", default=None,
                        help="sent to the endpoint (default: the model's "
                             "profile, else xhigh)")
    args = parser.parse_args(argv)

    if args.status:
        run = (
            job_module.Run.open(args.run) if args.run
            else job_module.Run.latest(reviews)
        )
        if run is None:
            print(f"no runs yet under {reviews}")
            return 0
        print(render_status(run))
        return 0

    context = bundle_module.Context()
    chat_fn = chat or ai_client.chat

    # Flags win, then the run being read, then the model's profile, then the
    # built-in default.
    model = resolve_model(args, reviews)
    profile = ai_client.profile_for(model)
    context_chars = args.context_chars or profile.get("context_chars") or 24000
    timeout = args.timeout or profile.get("timeout") or 900
    reasoning_effort = (
        args.reasoning_effort
        if args.reasoning_effort is not None
        else profile.get("reasoning_effort", "xhigh")
    )

    # Seeds come first: a repair decides what is rejected, and a name taken by
    # another run is a rejection (notes row 70).
    seeds = chain_taken(args.taken_from)
    for name in args.avoid or ():
        seeds[style_module.fold_name(name)] = name
    prepared = prepare(args, context, model, reviews, parser, seeds)
    if prepared is None:
        return 0
    run, previous_map, pending = prepared
    if pending is None:
        pending = run.pending()[: max(args.limit, 0)]
    if args.only:
        # A rule change can strand a few entries in a large run; re-drafting
        # the rest of that run's failures would pay for unrelated work.
        keep = set(args.only)
        pending = [name for name in pending if name in keep]

    if not pending:
        print("nothing pending")
        return 0
    if args.dry_run:
        for name in pending:
            info = process_one(
                name, context, run, chat_fn, args.temperature, dry_run=True,
                context_chars=context_chars,
            )
            print(f"  would write {info['dataName']} "
                  f"({info['prompt_chars']} char prompt)")
        print("dry run: nothing written")
        return 0

    taken = taken_names([run])
    taken.update(seeds)
    stop = Stop().install()
    processed = 0
    broken = 0
    with run.lock():
        for name in pending:
            if stop.requested:
                break
            payload = process_one(
                name, context, run, chat_fn, args.temperature,
                context_chars=context_chars,
                reasoning_effort=reasoning_effort,
                model=run.manifest.get("model"),
                timeout=timeout,
                previous=previous_map.get(name),
                taken=taken,
            )
            processed += 1
            shown = (payload.get("candidate") or {}).get("displayName")
            if shown and payload.get("verdict") == "pass":
                taken[style_module.fold_name(shown)] = name
            verdict = payload.get("verdict", "error")
            print(
                f"[{processed}/{len(pending)}] {name}: {verdict}"
                + (
                    " -- " + ", ".join(
                        p["rule"] for p in payload.get("problems", [])
                    )
                    if payload.get("problems") else ""
                ),
                flush=True,
            )
            broken = broken + 1 if verdict == "error" else 0
            if args.max_errors and broken >= args.max_errors:
                # A dead proxy answered HTTP 504 in 15 s, 186 times in a row:
                # every one of those was a wasted attempt counted against
                # MAX_ATTEMPTS. Stopping is cheap; continuing is not.
                print(
                    f"stopping after {broken} transport errors in a row; "
                    f"last: {payload.get('error')}",
                    flush=True,
                )
                break
            job_module.sleep_between(args.interval)
    print(render_status(run))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
