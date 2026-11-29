#!/usr/bin/env python3
"""The house style, as executable rules plus the measurements behind them.

`docs/STYLE.md` is the human-readable half; this module is the half the gate
runs. The numbers below were measured on the base game's own files, not
guessed (see `--measure`, which prints them again on demand):

* summaries: 754 of them, median **54** characters, p90 102, and only 23%
  start with "We" -- the mod's 1128 are all 83-133 characters, all one shape.
* descriptions: only **60** of 754 base projects have one at all, median
  **518** characters, 1-3 paragraphs joined by `<br/><br/>`. The mod gives all
  1128 a description, median 106 characters, always a single paragraph.

So the base game treats `description` as reserved for projects worth a
paragraph, and the mod's uniform 108-character copy is the anomaly. Rule
`D0` encodes that rather than asking the model to write 1128 paragraphs.

    ./scripts/tiv.py style --measure              # the evidence
    ./scripts/tiv.py style --project Project_X    # check current strings
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
MODS = os.path.join(REPO_ROOT, "Mods")
BASE = os.path.join(REPO_ROOT, "Game-ModsDir")
LOC_DIRS = (
    os.path.join(REPO_ROOT, "Game-ModsDir-Localization"),
    os.path.join(MODS, "Localization", "en"),
)

# Bands measured on the base game, widened by a margin so a good sentence is
# not rejected for being three characters long.
SUMMARY_MIN = 20
SUMMARY_MAX = 140
DESCRIPTION_MIN = 250
DESCRIPTION_MAX = 1200
MAX_PARAGRAPHS = 3

# Hardware is not an entry in the research tree: the base game describes a gun
# or a drive in one sentence (median 81 characters, 0 of 233 multi-paragraph)
# where a project gets 2-3 paragraphs. Measured across the base templates
# (notes row 61).
LINE_MIN, LINE_MAX = 40, 240
PARAGRAPH_BREAK = "<br/><br/>"

# Vocabulary that belongs to the data model or to us, never to the fiction.
# Internal vocabulary, matched on word boundaries: a plain substring test
# rejected "The heuristic models weigh the character of a vein" because
# "the model" is inside "the models", which failed a correct entry in the bulk
# run (notes row 62).
BANNED_TERMS = (
    "alien hate",
    "multiplier",
    "datatable",
    "dataname",
    "techcategory",
    "researchcost",
    "factionavailablechance",
    "the model",
    "as an ai",
    "this project",
    "gameplay",
    "player will",
    "mod ",
)

# Openings that read like a task list rather than in-world prose. The base
# game writes noun phrases ("A training regimen and ship module design ..."),
# first-person ("We track signs of alien activity ...") and in-world news
# ("China seeks hegemony over all of East Asia.") -- never an imperative, and
# never the third-person "Develops ..." the old model produced 1128 times.
# Names the mod has retired. "Maelstrom" was the one nickname the author
# could not place -- it reached 18 entries as a name, as a quoted marketing
# nickname ("Hypervelocity Kinetic Cannon \"Maelstrom\"") and inside prose --
# and the decision is to drop it entirely rather than keep a word nobody
# chose twice the same way. Recorded as a rule so a later run cannot bring
# it back (notes row 73).
RETIRED_NAMES = ("maelstrom",)

# Effect names carry shorthand that a display name spells out: a context is
# `ShipMagDamage`, which humanises to "Ship Mag Damage", while the entry that
# grants it was shown as "Shipboard Magnetic Damage". Folding the two means
# undoing the shorthand on both sides before comparing (rule `N12`).
EFFECT_LABEL_SHORTHAND = {
    "shipboard": "ship",
    "mag": "magnetic",
    "conv": "conventional",
}


def effect_label(folded: str) -> str:
    """One effect label reduced to what it says, shorthand spelled out."""
    return " ".join(EFFECT_LABEL_SHORTHAND.get(word, word)
                    for word in folded.split())


def effect_label_clash(display_name: str, affects) -> str | None:
    """Which of this entry's effect labels the name is, if it is one (N12).

    Compares against the labels of the effects the entry *grants*, not against
    every effect in the game: "Ship Laser Damage" is a defect on a project that
    grants `ShipLaserDamage` and a fine name on one that does not.
    """
    folded = fold_name(display_name)
    if not folded:
        return None
    wanted = effect_label(folded)
    for label in affects or []:
        candidate = fold_name(label)
        if candidate and effect_label(candidate) == wanted:
            return label
    return None


TASK_VERBS = (
    "Develop", "Develops", "Improve", "Improves", "Increase", "Increases",
    "Automate", "Automates", "Build", "Builds", "Research", "Researches",
    "Unlock", "Unlocks", "Reduce", "Reduces", "Provide", "Provides",
    "Create", "Creates", "Enable", "Enables", "Expand", "Expands",
)

# A number that is part of a designation ("25mm", "155mm", "4GW") is a name,
# not a statistic. Everything else numeric in prose is a spec sheet: "a salvo
# of 8 shots", "4 s cooldown", "magazine of 8000", "tier 1", "2 tons"
# (notes row 48).
# Digits that are part of a name rather than a statistic. `Mk1`/`Mk2` is how
# the base game labels successive hardware models (48 of 70 magnetic gun
# names), and `30mm`/`2048 cm` are calibres, so both are designations (notes
# row 61).
#
# `x1`..`x6` is the third one: a hardpoint count, and it scales the machine it
# counts. Measured on the mod's drives -- `PebbleBedTorchx1` 450 kN, `x2`
# 900 kN, `x6` 2.7 MN, and `QuantumFluxAccelerator_Mk5x1` 88,128 N against
# `Mk5x6` 528,768 N -- so the digit names the fit, not a spec sheet. Without
# this allowance `T2` refused 120 hardware entries in one batch, every one of
# them for keeping the count its shipped name already carries (notes row 67).
DESIGNATION = re.compile(
    # Mk4, "Mk 4 x5" and the closed-up "Mk4x5" are one label: the mark and the
    # hardpoint count always travel together.
    r"(?:Mk|MRK|Mark)\s*\d+(?:\s*x\s*\d+)?"
    r"|\d+\s*(?:mm|cm|km|MW|GW|kW|MJ|GJ|kg|kps|tons|m)\b"
    r"|\bx\s*\d+\b",
    re.IGNORECASE,
)

# Acronyms the mod legitimately uses; everything else shouted is a defect.
ALLOWED_ACRONYMS = {
    "ETC", "MC", "EMP", "EW", "AI", "NATO", "UN", "USA", "US", "UK", "EU",
    "LEO", "GEO", "ICBM", "SSTO", "PD", "EL", "RF", "IR", "UV", "X", "II",
    "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII",
}


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'-]*", text or "")


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", text or "")


def check(
    display_name: str | None,
    summary: str | None,
    description: str | None,
    facts: str = "",
    description_required: bool = False,
    summary_required: bool = True,
    shape: str = "prose",
) -> list[dict]:
    """Return the rule violations for one entry, empty when it passes.

    `facts` is the rendered context the entry was written from: numbers that
    appear in it are allowed in the text, because they are what the effect
    line says. Anything else is invented and fails `T2`.
    """
    problems: list[dict] = []

    def fail(rule: str, message: str) -> None:
        problems.append({"rule": rule, "message": message})

    _check_name(display_name, fail, facts)
    if summary_required:
        _check_summary(summary, fail)
    _check_description(description, description_required, fail, shape)
    _check_text(
        (("displayName", display_name), ("summary", summary),
         ("description", description)),
        facts,
        fail,
        own_name=display_name,
    )
    return problems


def check_name(display_name: str | None, facts: str = "") -> list[dict]:
    """Only the naming rules, for auditing names that are already shipped.

    The full `check()` needs a summary and a description, which a rename audit
    of `Mods/` does not have -- it is asking one question, whether these names
    break the naming conventions, and answering it with `D`/`T` noise would
    bury the answer.
    """
    problems: list[dict] = []

    def fail(rule: str, message: str) -> None:
        problems.append({"rule": rule, "message": message})

    _check_name(display_name, fail, facts)
    return problems


def _check_name(display_name: str | None, fail, facts: str = "") -> None:
    # N: the name -----------------------------------------------------
    if not display_name or not display_name.strip():
        fail("N1", "displayName is empty")
    else:
        name = display_name.strip()
        if name != display_name:
            fail("N2", "displayName has leading or trailing whitespace")
        if name.startswith("Project ") or name.startswith("Project_"):
            fail("N3", "displayName keeps the 'Project' prefix")
        if not 3 <= len(name) <= 48:
            fail("N4", f"displayName length {len(name)} outside 3-48")
        known = set(ALLOWED_ACRONYMS)
        # An acronym the game itself uses in this entry's facts is vocabulary,
        # not shouting: "GDP" failed a Gibraltar project even though the effect
        # line says GDP (v2.10.0).
        known.update(
            word for word in _words(facts)
            if word.isupper() and len(word) > 1
        )
        shouted = [
            w for w in _words(name)
            if w.isupper() and len(w) > 1 and w not in known
        ]
        if shouted:
            fail("N5", f"unrecognised acronym(s) in name: {shouted}")
        if name.endswith("."):
            fail("N6", "displayName ends with a full stop")
        # N7: the base game says "Technology" in a name 1 time in 947 entries
        # (0 of 193 techs, 1 of 754 projects). A name ending in it is the
        # shape that made the tree read like a generated list (notes row 52).
        if name.lower().endswith("technology"):
            fail("N7", "displayName ends with 'Technology'")
        # N8: no base template names anything by tier (0 of 947); the mod does
        # it 33 times. "Tier" is our own bookkeeping, not a thing in the world
        # (notes row 53).
        if re.search(r"\btier\b", name, re.IGNORECASE):
            fail("N8", "displayName names a tier")


def _check_summary(summary: str | None, fail) -> None:
    # S: the summary --------------------------------------------------
    if not summary or not summary.strip():
        fail("S1", "summary is empty")
    else:
        text = summary.strip()
        if not SUMMARY_MIN <= len(text) <= SUMMARY_MAX:
            fail(
                "S2",
                f"summary length {len(text)} outside "
                f"{SUMMARY_MIN}-{SUMMARY_MAX}",
            )
        if text.count(".") + text.count("!") + text.count("?") > 1:
            fail("S3", "summary is more than one sentence")
        if "%" in text:
            fail("S4", "summary states a percentage")
        first = text.split()[0].strip(",.")
        if first in TASK_VERBS:
            fail(
                "S5",
                f"summary opens with a task verb ({first!r}); the base game "
                "uses a noun phrase, first person, or in-world news",
            )


def _check_description(
    description: str | None, description_required: bool, fail,
    shape: str = "prose",
) -> None:
    # D: the description ----------------------------------------------
    if not description or not description.strip():
        if description_required:
            fail("D1", "description missing for a project that needs one")
    elif shape == "line":
        text = description.strip()
        low, high = LINE_MIN, LINE_MAX
        if not low <= len(text) <= high:
            fail("D2", f"description length {len(text)} outside {low}-{high}")
        if PARAGRAPH_BREAK in text:
            fail("D3", "a hardware line is one paragraph, not several")
        if "<br" in text:
            fail("D5", "unexpected markup")
    else:
        text = description.strip()
        if not DESCRIPTION_MIN <= len(text) <= DESCRIPTION_MAX:
            fail(
                "D2",
                f"description length {len(text)} outside "
                f"{DESCRIPTION_MIN}-{DESCRIPTION_MAX}",
            )
        paragraphs = text.split(PARAGRAPH_BREAK)
        if len(paragraphs) > MAX_PARAGRAPHS:
            fail("D3", f"{len(paragraphs)} paragraphs, max {MAX_PARAGRAPHS}")
        if any(not p.strip() for p in paragraphs):
            fail("D4", "empty paragraph")
        if "<br" in text.replace(PARAGRAPH_BREAK, ""):
            fail("D5", "unexpected markup")


def _check_text(fields: tuple, facts: str, fail,
                own_name: str | None = None) -> None:
    # T: the text, name included --------------------------------------
    for field, value in fields:
        if not value:
            continue
        lowered = value.lower()
        for term in BANNED_TERMS:
            if re.search(rf"\b{re.escape(term.strip())}\b", lowered):
                fail("T1", f"{field} uses internal vocabulary: {term!r}")
        for retired in RETIRED_NAMES:
            if re.search(rf"\b{re.escape(retired)}\b", lowered):
                fail(
                    "N11",
                    f"{field} uses the retired name {retired.title()!r}",
                )
        allowed = set(_numbers(facts))
        # A name is allowed its designation: `Heavy Railgun Battery Mk2` has a
        # digit that no facts line prints, and the base game names 48 of 70
        # magnetic guns that way (notes row 61).
        counted = (_numbers(DESIGNATION.sub("", value))
                   if field == "displayName" else _numbers(value))
        invented = [n for n in counted if n not in allowed]
        if invented:
            fail(
                "T2",
                f"{field} states number(s) absent from the facts: {invented}",
            )
        if "  " in value:
            fail("T3", f"{field} contains a double space")
        bare = DESIGNATION.sub("", value)
        if own_name and field != "displayName":
            # An entry repeating its own name is not quoting a statistic:
            # "Micro Missile Bay MRK1" and "Prototype Plasma Cannon - Model
            # 01" both carry a digit that is a designation, and the gate
            # cannot tell it from a salvo size unless it is told the name
            # (notes rows 53, 54). The boundary guard is what makes a short
            # token safe: stripping "0" as a bare substring would eat the
            # zero in "0.6" and hide a real statistic.
            for token in own_name.split():
                if re.search(r"\d", token):
                    bare = re.sub(
                        rf"(?<![\w.]){re.escape(token)}(?![\w.])", " ", bare
                    )
        if field != "displayName" and re.search(r"\d", bare):
            fail(
                "T4",
                f"{field} states a statistic; the effect and stat lines print "
                "numbers, prose does not",
            )


def opening_kind(summary: str | None) -> str:
    """How a summary opens: first_person, noun_phrase, task_verb, other.

    Used to measure drift across a batch. The base game's mix is 23%
    first-person; a run that returns 90% "We ..." is homogenising even though
    every line passes the gate on its own.
    """
    text = (summary or "").strip()
    if not text:
        return "empty"
    first = text.split()[0].strip(",.")
    if text.startswith("We "):
        return "first_person"
    if first in TASK_VERBS:
        return "task_verb"
    if text[0].isupper() and first[0].isupper():
        return "noun_phrase"
    return "other"


def description_needed(unlocks: list[str], effects: list[str]) -> bool:
    """Is this entry worth a paragraph? Base game says 60 of 754 are.

    The threshold is "unlocks something concrete, or changes a mechanic".
    Pure percentage bonuses keep a summary only, which is what the base game
    does and what keeps this review tractable.
    """
    return bool(unlocks or effects)


def fold_name(text: str) -> str:
    """A name reduced to what a reader sees: case, punctuation and spacing out.

    Two entries called "Control Point Capacity" and "control point capacity."
    are the same row twice in the research list, which is what `N9` refuses.
    """
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def duplicate_names(pairs: list[tuple[str, str, str]]) -> dict[str, str]:
    """`{dataName: the entry that already took this name}` for one batch.

    Only the *later* entry in a batch is blamed, so a repair tells one of the
    two duplicates to move rather than telling both, which would make them
    swap names instead of settling.

    Names are compared **within a group**, because this mod deliberately gives
    a technology and the project that unlocks it the same name: three
    `Quantum Cascade Drive Mk I/II/III` pairs ship that way. Within a group the
    mod has no duplicates at all -- 1,128 projects with 1,128 distinct names,
    25 techs with 25 -- so a run that produces one is a regression (notes row
    60).
    """
    owner: dict[tuple[str, str], str] = {}
    out: dict[str, str] = {}
    for name, shown, group in pairs:
        folded = fold_name(shown)
        if not folded:
            continue
        key = (group, folded)
        if key in owner:
            out[name] = owner[key]
        else:
            owner[key] = name
    return out


def load_loc(path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            key, value = line.rstrip("\r\n").split("=", 1)
            out[key] = value
    return out


def merged_loc() -> dict[str, str]:
    """Base first, then the mod, so an override wins."""
    out: dict[str, str] = {}
    for directory in LOC_DIRS:
        out.update(load_loc(os.path.join(directory, "TIProjectTemplate.en")))
    return out


def measure() -> dict:
    """The base-game and mod distributions this module's bands come from."""
    base = load_loc(
        os.path.join(LOC_DIRS[0], "TIProjectTemplate.en")
    )
    mod = load_loc(
        os.path.join(LOC_DIRS[1], "TIProjectTemplate.en")
    )

    def band(loc: dict[str, str], field: str) -> dict | None:
        values = [
            v for k, v in loc.items() if f".{field}." in k and v.strip()
        ]
        if not values:
            return None
        lengths = sorted(len(v) for v in values)
        pick = lambda f: lengths[int(f * (len(lengths) - 1))]  # noqa: E731
        return {
            "count": len(values),
            "min": lengths[0],
            "p10": pick(0.1),
            "median": int(statistics.median(lengths)),
            "p90": pick(0.9),
            "max": lengths[-1],
        }

    paragraphs = [
        round(v.count(PARAGRAPH_BREAK) + 1)
        for k, v in base.items()
        if ".description." in k and v.strip()
    ]
    return {
        "base": {
            "summary": band(base, "summary"),
            "description": band(base, "description"),
            "description_paragraphs": (
                {"1": paragraphs.count(1),
                 "2": paragraphs.count(2),
                 "3": paragraphs.count(3)}
            ),
            "projects_with_summary": sum(
                1 for k in base if ".summary." in k
            ),
        },
        "mod": {
            "summary": band(mod, "summary"),
            "description": band(mod, "description"),
        },
        "bands": {
            "summary": [SUMMARY_MIN, SUMMARY_MAX],
            "description": [DESCRIPTION_MIN, DESCRIPTION_MAX],
            "paragraphs": MAX_PARAGRAPHS,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="House-style rules and the measurements behind them."
    )
    parser.add_argument("--measure", action="store_true",
                        help="print the base-vs-mod distributions")
    parser.add_argument("--project", action="append", default=[],
                        metavar="NAME", help="check one project's strings")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.measure or not args.project:
        data = measure()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            for label in ("base", "mod"):
                part = data[label]
                for field in ("summary", "description"):
                    band = part.get(field)
                    if not band:
                        continue
                    print(
                        f"{label:4s} {field:11s} n={band['count']:5d} "
                        f"p10={band['p10']:4d} median={band['median']:4d} "
                        f"p90={band['p90']:4d} max={band['max']:5d}"
                    )
            print(
                "base projects with a summary: "
                f"{data['base']['projects_with_summary']}, with a "
                f"description: {data['base']['description']['count']}"
            )
            print(f"gate bands: {data['bands']}")
        if not args.project:
            return 0

    loc = merged_loc()
    for name in args.project:
        display = loc.get(f"TIProjectTemplate.displayName.{name}")
        summary = loc.get(f"TIProjectTemplate.summary.{name}")
        description = loc.get(f"TIProjectTemplate.description.{name}")
        problems = check(display, summary, description)
        if args.json:
            print(json.dumps(
                {"dataName": name, "problems": problems}, indent=2
            ))
            continue
        print(f"\n{name}")
        if not problems:
            print("  passes")
            continue
        for problem in problems:
            print(f"  {problem['rule']}: {problem['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
