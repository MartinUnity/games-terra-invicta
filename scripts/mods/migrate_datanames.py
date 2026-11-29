#!/usr/bin/env python3
"""Rename every mod project and tech, and every reference to one.

The mod's `dataName`s are the names it was authored with, not the names the
game shows: `Project_HidingInPlainSight_Beginner` is "Mission Control Usage
Masked - Basic" in the research list, so a maintainer cannot go from the screen
to the file (backlog #28/#31). This one-shot migration renames them from the
display name, which is the name the player, the wiki and the bug report use.

What it touches, measured:

  * `dataName` on 1,151 mod projects and techs (1,126 projects, 25 techs);
  * 192 `prereqs` entries and 207 `requiredProjectName` fields that point at
    one of them, across all 16 templates;
  * 3,478 `.en` keys: `<Template>.<field>.<dataName>`.

What it deliberately does not touch:

  * **effects and hardware.** Their names are already their identity
    (`Effect_ShipLaserDamage20`, `25mmAutocannon_LightRapid`) and 436
    references point at the effects alone;
  * **the 11 base-game overrides.** Their `dataName` is not theirs to change:
    it is how the mod replaces a core entry, so renaming one would turn a
    deliberate override into a new entry and silently drop the override
    (backlog #33 -- which is why #33 needs no work: an override keeps its base
    name and therefore inherits the base display name, which is correct).

How it rewrites: a name only ever appears as a whole JSON string or as the
third segment of a localization key, so the writer decodes each string literal
and replaces it only when the whole value *is* one of the old names. No
substring matching, so a description that happens to mention a project is out
of reach by construction.

Save compat is broken: every save references the old names. That is the
accepted one-time cost of the v2 close-out, which is why this ships as its own
version with release notes.

    tiv rename-datanames              the map and the collisions, no writes
    tiv rename-datanames --write      apply it
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "analysis"))
import common  # noqa: E402

SCOPE = {
    "TIProjectTemplate": "Project_",
    "TITechTemplate": "",
}

MODS = common.MODS_DIR
BASE = common.BASE_TEMPLATES
LOC_DIR = os.path.join(MODS, "Localization", "en")

# A display name ends a rung with one of these; the dataName keeps a mark
# `bundle.Context.ladder_rung` reads back (`_Mk4`, `_lvl2`, `_T3`).
MARK = re.compile(
    r"^(?P<stem>.*?)[\s_-]*"
    r"(?:Mk\.?\s*(?P<mk>\d+)|(?P<roman>I{1,3}|IV|VI{0,3}|IX|X))$",
    re.IGNORECASE,
)


def pascal(words: list[str]) -> str:
    return "".join(word[:1].upper() + word[1:] for word in words)


def slug(display_name: str) -> str:
    """The dataName body a display name asks for.

    "Mission Control Usage Masked - Advanced"
        -> "MissionControlUsageMasked_Advanced"
    "Twinspire Mk4" -> "Twinspire_Mk4"
    """
    text = (display_name or "").strip()
    if not text:
        return ""
    # An apostrophe is part of the word, not a separator: "Citizen's Accord"
    # is CitizensAccord, not CitizenSAccord. Both typographic forms appear.
    text = text.replace("\u2019", "").replace("'", "")
    # A trailing qualifier after a dash is a variant, and keeps its separator
    # so the name stays readable at a glance.
    main, _, tail = text.partition(" - ")
    body = pascal([w for w in re.split(r"[^A-Za-z0-9]+", main) if w])
    match = MARK.match(body)
    if match and match.group("stem") and (match.group("mk")
                                          or match.group("roman")):
        number = match.group("mk")
        if number is None:
            from_roman = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
                          "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
            number = str(from_roman[match.group("roman").upper()])
        body = "%s_Mk%s" % (match.group("stem"), number)
    if tail:
        body = "%s_%s" % (body, pascal([w for w in re.split(r"[^A-Za-z0-9]+",
                                                            tail) if w]))
    return body


def load(template: str) -> list[dict]:
    path = os.path.join(MODS, template + ".json")
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def base_names(template: str) -> set[str]:
    path = os.path.join(BASE, template + ".json")
    if not os.path.exists(path):
        return set()
    try:
        with open(path, encoding="utf-8") as handle:
            entries = json.load(handle)
    except ValueError:
        return set()
    return {e["dataName"] for e in entries
            if isinstance(e, dict) and e.get("dataName")}


def loc_key_map(template: str) -> dict[str, str]:
    """`{dataName: {field: value}}` for one template's `.en` file."""
    out: dict[str, dict[str, str]] = {}
    path = os.path.join(LOC_DIR, template + ".en")
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if "=" not in line or not line.startswith(template + "."):
                continue
            key, value = line.rstrip("\n").split("=", 1)
            _, field, name = key.split(".", 2)
            out.setdefault(name, {})[field] = value
    return out


def plan() -> dict:
    """Everything the migration would do, without doing it."""
    rename: dict[str, str] = {}
    skipped: list[tuple[str, str]] = []
    no_text: list[tuple[str, str]] = []
    per_template = {}
    for template, prefix in SCOPE.items():
        entries = load(template)
        loc = loc_key_map(template)
        base = base_names(template)
        for entry in entries:
            name = entry.get("dataName")
            if not name:
                continue
            if name in base:
                skipped.append((template, name))
                continue
            shown = (loc.get(name) or {}).get("displayName", "").strip()
            if not shown:
                no_text.append((template, name))
                continue
            rename[name] = prefix + slug(shown)
        per_template[template] = (entries, loc)

    # Collisions: two entries asking for one name, or a base-game name.
    seen: dict[str, str] = {}
    collisions: list[tuple[str, str, str]] = []
    for name, proposed in sorted(rename.items()):
        if proposed in seen:
            collisions.append((name, proposed, seen[proposed]))
        else:
            seen[proposed] = name
    taken = set(rename) - set(rename.values())
    base_clash = [(n, p) for n, p in rename.items()
                  if p in base_names("TIProjectTemplate")
                  or p in base_names("TITechTemplate")]
    unknown_clash = [(n, p) for n, p in rename.items() if p in taken]
    return {
        "rename": rename,
        "skipped": skipped,
        "no_text": no_text,
        "collisions": collisions,
        "base_clash": base_clash,
        "unknown_clash": unknown_clash,
        "per_template": per_template,
    }


STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


def rewrite_names(text: str, rename: dict[str, str]) -> tuple[str, int]:
    """Replace every JSON string value that *is* one of the old names."""
    count = 0

    def swap(match: re.Match) -> str:
        nonlocal count
        value = json.loads(match.group(0))
        new = rename.get(value)
        if new is None:
            return match.group(0)
        count += 1
        return json.dumps(new)

    return STRING.sub(swap, text), count


def rewrite_loc(text: str, rename: dict[str, str]) -> tuple[str, int]:
    """Rewrite the `<dataName>` tail of a `<Template>.<field>.<name>` key."""
    count = 0
    lines = []
    for line in text.split("\n"):
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            parts = key.split(".", 2)
            if len(parts) == 3 and parts[2] in rename:
                key = "%s.%s.%s" % (parts[0], parts[1], rename[parts[2]])
                line = "%s=%s" % (key, value)
                count += 1
        lines.append(line)
    return "\n".join(lines), count


def read(path: str) -> str:
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path: str, text: str) -> None:
    """Replace a file's contents in one step, keeping its line endings."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def write_all(rename: dict[str, str]) -> list[tuple[str, int]]:
    """Rename in every template and every localization table; report counts."""
    done: list[tuple[str, int]] = []
    for path in sorted(glob.glob(os.path.join(MODS, "TI*.json"))):
        if os.path.basename(path) == "ModInfo.json":
            continue
        text, count = rewrite_names(read(path), rename)
        if count:
            write(path, text)
            done.append((path, count))
    for path in sorted(glob.glob(os.path.join(LOC_DIR, "*.en"))):
        text, count = rewrite_loc(read(path), rename)
        if count:
            write(path, text)
            done.append((path, count))
    return done


def recheck() -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Plan again after writing: nothing should still be waiting to move.

    A textual leftover scan cannot answer this, because two of the renames
    trade places -- `Project_AquaGenesis` becomes "Genesis Waterworks" and
    `Project_Aqua_Genesis` becomes `Project_AquaGenesis`, so the old spelling
    is also a correct new one. Re-planning asks the only question that matters:
    does every entry now carry the name its own display text derives to?
    """
    again = plan()
    return ({old: new for old, new in again["rename"].items() if old != new},
            again["no_text"])


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    result = plan()
    rename = result["rename"]
    # 109 entries already carry the name their display text derives to. They
    # are part of the map -- they hold a name and must not be handed to
    # anyone else -- but there is nothing to write for them.
    moves = {old: new for old, new in rename.items() if old != new}

    print("entries whose name moves: %d (of %d derived, %d already correct)"
          % (len(moves), len(rename), len(rename) - len(moves)))
    for template in SCOPE:
        subset = {n: p for n, p in moves.items() if n in
                  {e.get("dataName")
                   for e in result["per_template"][template][0]}}
        print("  %-22s %d  e.g. %s" % (
            template, len(subset),
            ", ".join(sorted(subset.values())[:2]) or "-"))
    print()
    print("left alone (base-game override: its name is the override key): %d"
          % len(result["skipped"]))
    for template, name in result["skipped"]:
        print("  %-22s %s" % (template, name))
    if result["no_text"]:
        print()
        print("no display name so nothing to derive from (skipped): %d"
              % len(result["no_text"]))
        for template, name in result["no_text"]:
            print("  %-22s %s" % (template, name))

    problems = (result["collisions"] + result["base_clash"]
                + result["unknown_clash"])
    if problems:
        print()
        print("REFUSING: %d name(s) would collide" % len(problems))
        for name, proposed, *rest in result["collisions"]:
            print("  %-46s -> %-46s (already %s)" % (name, proposed, rest[0]))
        for name, proposed in result["base_clash"]:
            print("  %-46s -> %-46s (a base-game dataName)"
                  % (name, proposed))
        for name, proposed in result["unknown_clash"]:
            print("  %-46s -> %-46s (another mod entry's current name)"
                  % (name, proposed))
        return 1

    if "--write" not in argv:
        print()
        print("dry run: nothing written")
        return 0

    print()
    done = write_all(moves)
    for path, count in done:
        print("  %-42s %d name(s)" % (os.path.relpath(path), count))
    print("rewritten: %d file(s), %d replacement(s)"
          % (len(done), sum(count for _, count in done)))

    stale, no_text = recheck()
    if stale or no_text:
        print()
        print("FAIL: %d name(s) would still move, %d without a display name"
              % (len(stale), len(no_text)))
        for old, new in sorted(stale.items())[:20]:
            print("  %-46s still reads %s" % (old, new))
        for template, name in no_text[:10]:
            print("  %-22s %s has no display name" % (template, name))
        return 1
    print("verified: every entry carries the name its display text derives to")
    return 0


if __name__ == "__main__":
    sys.exit(main())
