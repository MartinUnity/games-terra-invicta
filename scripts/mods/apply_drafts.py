#!/usr/bin/env python3
"""Land a describe run's accepted drafts in `Mods/` localization.

The run in `reviews/` is the review copy; this is the one step that changes
what players read. Three rules make that step safe:

* **Dry run is the default.** `--write` is required, and prints every line it
  would change first, so the reviewer sees the diff before it exists.
* **A snapshot comes first.** Writing rewrites files that took a full evening
  of drafting, so `backup/data-<date>.tar.gz` is created when the day does not
  have one yet (`backup/README.md` is the whitelist that allows exactly that
  name).
* **Only passed drafts are eligible.** A failed entry is refused by name
  rather than silently skipped, because an entry that failed the gate is a
  decision someone has to make, not a line to quietly write.
* **A draft only lands on the text it was written against.** Every item
  records the text the model was shown; when a line has moved since -- reworded
  by hand, or replaced by an apply of an older run -- that field is reported as
  `stale` and left alone (notes row 97).

Field policy follows `D0`: the base game gives 59 of 754 projects a
description, so a draft that returns no description means *this entry should
not have one* and the old line is removed rather than kept. Summaries and names
are always written.

    ./scripts/tiv.py apply --dry-run          # what would change
    ./scripts/tiv.py apply --write            # do it
    ./scripts/tiv.py apply --only Project_X --write
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import tarfile
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for _extra in (
    os.path.join(REPO_ROOT, "scripts"),
    os.path.join(REPO_ROOT, "scripts", "analysis"),
    os.path.join(REPO_ROOT, "scripts", "ai"),
):
    if _extra not in sys.path:
        sys.path.insert(0, _extra)

import bundle as bundle_module  # noqa: E402
import job as job_module  # noqa: E402
import style as style_module  # noqa: E402

MODS = os.path.join(REPO_ROOT, "Mods")
BACKUP = os.path.join(REPO_ROOT, "backup")

TEMPLATES = {"project": "TIProjectTemplate", "tech": "TITechTemplate"}
FIELDS = ("displayName", "summary", "description")
HARDWARE_FIELDS = ("displayName", "description")


def loc_path(template: str, mods: str = MODS) -> str:
    return os.path.join(mods, "Localization", "en", f"{template}.en")


def json_path(template: str, mods: str = MODS) -> str:
    return os.path.join(mods, f"{template}.json")


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read().splitlines()


def load_keys(lines: list[str]) -> dict[str, int]:
    """`{key: line index}`; a later duplicate wins, as the game does."""
    out: dict[str, int] = {}
    for index, line in enumerate(lines):
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        out[line.split("=", 1)[0]] = index
    return out


def template_for(context, name: str) -> str | None:
    """Which template file holds this entry: project, tech, or hardware."""
    kind = context.kind(name)
    if kind in TEMPLATES:
        return TEMPLATES[kind]
    return context.mod_hardware.get(name)


def plan_entry(context, item: dict) -> list[dict]:
    """The exact line edits one draft implies, without touching anything.

    Returned as data rather than applied here so the dry run, the writer and
    the tests all read the same decision.
    """
    name = item["dataName"]
    template = template_for(context, name)
    if template is None:
        return []
    fields = (HARDWARE_FIELDS if context.kind(name) == "hardware" else FIELDS)
    candidate = item.get("candidate") or {}
    current = item.get("current") or {}
    edits = []
    for field in fields:
        value = candidate.get(field)
        key = f"{template}.{field}.{name}"
        if field == "description":
            # D0: no description in the draft means it should not have one.
            edits.append({
                "name": name,
                "key": key,
                "field": field,
                "value": value if value else None,
                "action": "remove" if not value else "set",
            })
        elif value:
            edits.append({"name": name, "key": key, "field": field,
                          "value": value, "action": "set"})
        else:
            continue
        # The text the model was shown when it wrote this draft. `apply` needs
        # it to tell "a draft that changes the file" from "a draft whose
        # premise is gone" (notes row 97); a run recorded before this existed
        # has no `current` and keeps the old unconditional behaviour.
        if field in current:
            edits[-1]["was"] = current[field]
    return edits


def base_data_names(template: str) -> set[str]:
    """dataNames the base game already defines for this template.

    Such an entry is an override: the mod re-declares it to change one
    number, and everything it omits comes from the base file. Writing a
    `description` or `friendlyName` into it pins an inherited value, so a
    later game patch to that entry would be silently ignored -- the contract
    `test_overrides_carry_only_the_fields_they_change` guards (notes row 77).
    """
    path = os.path.join(bundle_module.BASE, f"{template}.json")
    if not os.path.exists(path):
        return set()
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            entries = json.load(handle)
    except ValueError:
        return set()
    return {entry["dataName"] for entry in entries
            if isinstance(entry, dict) and entry.get("dataName")}


@functools.lru_cache(maxsize=None)
def entry_blocks(path: str) -> frozenset:
    """dataNames that actually have a block in a mod template file.

    A name can reach the merge without one -- `Project_StraitofGibraltar-
    Crossing` is referenced as a prerequisite but never defined -- and
    writing localization for it creates an orphan key the game cannot show
    (notes row 77).
    """
    if not os.path.exists(path):
        return frozenset()
    return frozenset(json_blocks(read_lines(path)))


def apply_edits(lines: list[str], edits: list[dict]) -> tuple[list[str], list]:
    """Rewrite `lines` for these edits; return (lines, report).

    Removals work by index so a key that is absent is a no-op rather than an
    error: most entries have no description line to begin with.
    """
    index = load_keys(lines)
    report = []
    for edit in edits:
        key = edit["key"]
        field = edit["field"]
        position = index.get(key)
        old = None
        if position is not None:
            line = lines[position]
            old = line.split("=", 1)[1] if "=" in line else ""
        # A draft is written against the line the model was shown. If that line
        # has moved since -- reworded by hand, or overwritten by an earlier
        # apply of an older run -- then writing this draft reverts a decision
        # nobody asked to revisit, which is how v2.50.0's names disappeared
        # (notes row 97). Name it and leave the line alone.
        if "was" in edit and (edit["was"] or "") != (old or ""):
            report.append((field, "stale", old, edit["value"]))
            continue
        if position is None:
            if edit["action"] == "remove":
                report.append((field, "absent", None, None))
                continue
            lines.append(f"{key}={edit['value']}")
            index[key] = len(lines) - 1
            report.append((field, "added", None, edit["value"]))
            continue
        line = lines[position]
        if edit["action"] == "remove":
            lines[position] = None
            report.append((field, "removed", old, None))
            continue
        if old == edit["value"]:
            report.append((field, "unchanged", old, edit["value"]))
            continue
        lines[position] = f"{key}={edit['value']}"
        report.append((field, "replaced", old, edit["value"]))
    return [line for line in lines if line is not None], report


def write_lines(path: str, lines: list[str]) -> None:
    """Replace the file's contents atomically, keeping a trailing newline."""
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def json_blocks(lines: list[str]) -> dict[str, tuple[int, int]]:
    """`{dataName: (first line, last line)}` for one template file.

    No key repeats a `dataName`, so the block for one entry is the span between
    two of those lines. Editing by line keeps the diff to the fields that
    changed -- a `json.dump` round trip would reformat 1,139 entries and hide
    the actual change.

    The block starts at the entry's opening brace, not at its `dataName`: some
    blocks put `friendlyName` *above* `dataName`, and a span that began at the
    `dataName` left that property to the entry above it. `apply` then wrote
    every such name onto its predecessor -- 213 entries shipped one name off
    (notes row 86).
    """
    starts = []
    for index, line in enumerate(lines):
        match = re.match(r'\s*"dataName": "([^"]+)"', line)
        if not match:
            continue
        start = index
        while start > 0:
            above = lines[start - 1].strip()
            if above.endswith("{") or above.endswith("["):
                start -= 1
                break
            start -= 1
        starts.append((start, match.group(1)))
    return {
        name: (start, starts[position + 1][0] if position + 1 < len(starts)
               else len(lines))
        for position, (start, name) in enumerate(starts)
    }


def _drop_dangling_comma(lines: list[str], index: int) -> bool:
    """Remove the separator the property before `index` no longer needs.

    Removing the last property of a block leaves its predecessor ending in a
    comma before `}`, which JSON does not allow.
    """
    previous = index - 1
    while previous >= 0 and not lines[previous].strip():
        previous -= 1
    # Callers pass the slot the deleted line occupied, so the line that moved
    # into it IS the one after the property being checked.
    following = index
    while following < len(lines) and not lines[following].strip():
        following += 1
    closes = (following < len(lines)
              and lines[following].strip().startswith("}"))
    if closes and previous >= 0 and lines[previous].rstrip().endswith(","):
        lines[previous] = lines[previous].rstrip()[:-1]
        return True
    return False


def set_json_field(lines: list[str], span: tuple[int, int], field: str,
                   value: str | None) -> tuple[list[str], str]:
    """Set or remove one field inside one entry block; return (lines, action).

    A `None` value removes the line rather than writing an empty string: 1,105
    of the shipped entries have no `description` key at all, so its absence is
    a shape the game already accepts.

    Commas are the whole risk. The last property of a block has no trailing
    comma, so a replaced value must keep whatever the line had, an added field
    goes after `dataName` rather than after the last property, and a removed
    last property takes its separator with it. Writing all three cases with an
    unconditional comma is how the first apply produced 30 template files the
    game cannot parse (notes row 76).
    """
    first, last = span
    for index in range(first, last):
        pattern = rf'^(\s*)"{field}": "(?:[^"\\]|\\.)*",?$'
        match = re.match(pattern, lines[index])
        if not match:
            continue
        indent = match.group(1)
        if value is None:
            del lines[index]
            _drop_dangling_comma(lines, index)
            return lines, "removed"
        comma = "," if lines[index].rstrip().endswith(",") else ""
        lines[index] = f'{indent}"{field}": {json.dumps(value)}{comma}'
        return lines, "replaced"
    if value is None:
        return lines, "absent"
    # After the `dataName`, wherever that is in the block: a block can open
    # with `friendlyName`, and inserting above the identity key reads badly in
    # the file a maintainer opens first.
    after = first
    for index in range(first, last):
        if re.match(r'\s*"dataName":', lines[index]):
            after = index
            break
    indent = re.match(r"^(\s*)", lines[after]).group(1)
    # Commas again, now for the inserted line: a property that follows others
    # carries a comma, one that ends the block does not and instead makes the
    # property above it carry one.
    if lines[after].rstrip().endswith(","):
        new = f'{indent}"{field}": {json.dumps(value)},'
    else:
        lines[after] = lines[after].rstrip() + ","
        new = f'{indent}"{field}": {json.dumps(value)}'
    return lines[:after + 1] + [new] + lines[after + 1:], "added"


def snapshot(mods: str, backup: str = BACKUP) -> str:
    """Take today's `data-<date>.tar.gz` if it is not there yet.

    The name is the one `backup/README.md` allows and `tiv backup` audits; a
    per-run directory would be the tidier-looking choice and would fail that
    check on the next sync.
    """
    stamp = time.strftime("%Y%m%d")
    target = os.path.join(backup, f"data-{stamp}.tar.gz")
    if os.path.exists(target):
        return target
    os.makedirs(backup, exist_ok=True)
    with tarfile.open(target, "w:gz") as archive:
        archive.add(mods, arcname="Mods")
    return target


def merge_runs(runs: list) -> tuple[dict[str, dict], dict[str, dict]]:
    """The newest passing draft per entry, across a chain of runs.

    A bulk run, then its repair, then the repair of the repair: the final text
    for one entry can live in any of them, and the newest accepted draft is the
    one that should ship. Entries that only ever failed come back separately so
    they can be refused by name with the rule that rejected them, rather than
    disappearing into "nothing to apply".
    """
    accepted: dict[str, dict] = {}
    rejected: dict[str, dict] = {}
    for run in runs:
        for name in run.manifest["items"]:
            item = run.result(name)
            if not item:
                continue
            if item.get("verdict") == "pass":
                accepted[name] = item
                rejected.pop(name, None)
            elif name not in accepted:
                rejected[name] = item
    return accepted, rejected


def duplicate_drafts(entries: dict[str, dict], context,
                     mods_loc: dict[str, str]) -> dict[str, str]:
    """`{dataName: why}` for drafts that would put one name on two rows.

    The live gate compares drafts inside one run, and `recheck` compares
    against what is shipped; neither sees a chain where run A's final name
    equals run B's. The door is the only place that sees the finished set, so
    it checks the whole write before writing it (notes row 58).
    """
    clashes: dict[str, str] = {}
    owner: dict[tuple[str, str], str] = {}
    for name in sorted(entries):
        shown = (entries[name].get("candidate") or {}).get("displayName")
        folded = style_module.fold_name(shown or "")
        if not folded:
            continue
        key = (context.kind(name) or "other", folded)
        if key in owner and owner[key] != name:
            clashes[name] = f"{shown!r} is also used by {owner[key]}"
        else:
            owner[key] = name
    # Same kind only: a technology and its project share a name by design.
    shipped: dict[tuple[str, str], str] = {}
    for key, value in mods_loc.items():
        template, _field, data = key.split(".", 2)
        kind = {"TIProjectTemplate": "project",
                "TITechTemplate": "tech"}.get(template, "other")
        shipped.setdefault((kind, style_module.fold_name(value)), data)
    for name in entries:
        if name in clashes:
            continue
        shown = (entries[name].get("candidate") or {}).get("displayName")
        folded = style_module.fold_name(shown or "")
        other = shipped.get((context.kind(name) or "other", folded))
        if folded and other and other not in entries:
            clashes[name] = f"{shown!r} is also used by {other}"
    return clashes


def derive_rungs(context, *tables) -> None:
    """Rewrite each rung's name to the mark its dataName asks for.

    A draft that keeps "Twinspire Mk I" or "Proto Plasma Array Mk5 - Advanced
    Targeting" is repeating what the mod already ships, which no amount of
    re-drafting fixed: 22 of the 29 stragglers were exactly this. The mark is
    data, so the door derives it and says so, rather than writing an entry the
    gate refuses (notes row 74).
    """
    for table in tables:
        for name, item in table.items():
            candidate = item.get("candidate") or {}
            shown = candidate.get("displayName") or ""
            derived = context.derive_rung_name(name, shown)
            if not derived or derived == shown:
                continue
            print(f"derived {name}: {shown!r} -> {derived!r}")
            item["candidate"] = dict(candidate, displayName=derived)
            item["derived_name"] = derived


def grade(context, item: dict) -> list[dict]:
    """Today's rules, minus the collision check this command owns.

    `recheck` flags a name against what is *shipped*, and a rename pass changes
    several of those shipped names at once -- so a draft taking a sibling's
    current name is not a defect once that sibling changes too. Uniqueness of
    the finished set is `duplicate_drafts`, which sees the whole write.
    """
    return [p for p in context.recheck(item) if p["rule"] != "N9"]


def without_collisions(eligible: list[dict], context,
                       args) -> tuple[list[dict], list[tuple[str, str]]]:
    """Drop drafts whose name another row would already carry."""
    if args.allow_duplicates:
        return eligible, []
    shipped = {}
    for template in TEMPLATES.values():
        shipped.update({
            key: value for key, value in style_module.load_loc(
                loc_path(template, args.mods)
            ).items() if ".displayName." in key
        })
    clashes = duplicate_drafts({i["dataName"]: i for i in eligible},
                               context, shipped)
    kept, dropped = [], []
    for item in eligible:
        why = clashes.get(item["dataName"])
        if why:
            dropped.append((item["dataName"], f"name collides: {why}"))
        else:
            kept.append(item)
    return kept, dropped


def plan_loc(eligible: list[dict], context, args) -> tuple[
    dict[str, int], dict[str, list[str]], set[tuple[str, str]]
]:
    """The `.en` line edits, the counts the dry run prints, and the stale set.

    The stale set is decided here and only here: `apply_edits` compares each
    edit against the text the draft was written against, and the JSON writer
    follows that answer rather than making its own.
    """
    by_template: dict[str, list[dict]] = {}
    for item in eligible:
        for edit in plan_entry(context, item):
            by_template.setdefault(edit["key"].split(".", 1)[0], []).append(
                edit
            )
    counts = {"set": 0, "added": 0, "replaced": 0, "removed": 0,
              "unchanged": 0, "absent": 0, "stale": 0}
    pending: dict[str, list[str]] = {}
    stale: set[tuple[str, str]] = set()
    for template, edits in sorted(by_template.items()):
        path = loc_path(template, args.mods)
        if not os.path.exists(path):
            print(f"missing localization file: {path}")
            continue
        lines, report = apply_edits(read_lines(path), edits)
        pending[path] = lines
        for edit, (field, action, before, after) in zip(edits, report):
            counts[action] += 1
            if action == "stale":
                stale.add((edit["name"], field))
                # A skip nobody sees is the failure mode of notes rows 87 and
                # 95, so this prints even under --quiet.
                print(f"stale {edit['name']} {field}: the line is not the one "
                      f"the draft was written against")
                print(f"    draft saw: {(edit['was'] or '')[:100]}")
                print(f"    file says: {(before or '')[:100]}")
                continue
            if args.quiet or action in ("unchanged", "absent"):
                continue
            print(f"{edit['name']} {field}: {action}")
            if before:
                print(f"    - {before[:100]}")
            if after:
                print(f"    + {after[:100]}")
    return counts, pending, stale


def plan_json(eligible: list[dict], context, args,
              pending_json: dict[str, list[str]],
              stale: set[tuple[str, str]]) -> dict[str, int]:
    """Carry the same text into the template JSON's own fields.

    The text lives twice: `.en` is what the localization table shows, and the
    template JSON carries a `friendlyName` for every entry plus an inline
    `description` on 23 of them. Writing only `.en` leaves "an ancient weapon
    of unbridled rage" in the file a reader opens first (notes row 59).

    `stale` is the `.en` writer's answer about which fields moved since the
    draft was written; a field it refused is refused here too (notes row 97).
    """
    json_counts: dict[str, int] = {}
    for item in eligible:
        template = template_for(context, item["dataName"])
        if template is None:
            continue
        if item["dataName"] in base_data_names(template):
            # An override owns one number; its name and description are
            # inherited, and pinning them would freeze a base-game value.
            json_counts["override skipped"] = (
                json_counts.get("override skipped", 0) + 1
            )
            continue
        path = json_path(template, args.mods)
        if not os.path.exists(path):
            continue
        lines = pending_json.get(path) or read_lines(path)
        span = json_blocks(lines).get(item["dataName"])
        if span is None:
            continue
        candidate = item.get("candidate") or {}
        for field, key in (("friendlyName", "displayName"),
                           ("description", "description")):
            value = candidate.get(key)
            if field == "friendlyName" and not value:
                continue
            if (item["dataName"], key) in stale:
                label = f"{field} stale"
                json_counts[label] = json_counts.get(label, 0) + 1
                continue
            lines, action = set_json_field(
                lines, span, field, value if value else None
            )
            label = f"{field} {action}"
            json_counts[label] = json_counts.get(label, 0) + 1
            span = json_blocks(lines).get(item["dataName"], span)
        pending_json[path] = lines
    return json_counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="write accepted describe drafts into Mods/ localization",
    )
    parser.add_argument("--run", action="append", default=None,
                        help="run id under reviews/ (default: newest); repeat "
                             "to merge a chain, newest last")
    parser.add_argument("--reviews", default=None, help="reviews directory")
    parser.add_argument("--mods", default=MODS, help="Mods directory")
    parser.add_argument("--backup", default=BACKUP,
                        help="where the pre-write snapshot goes")
    parser.add_argument("--only", nargs="*", default=None,
                        help="restrict to these dataNames")
    parser.add_argument("--write", action="store_true",
                        help="actually write (default is a dry run)")
    parser.add_argument("--force", action="store_true",
                        help="also write drafts the gate rejected")
    parser.add_argument("--derive-rungs", action="store_true",
                        help="take a ladder rung's mark from the dataName, so "
                             "a roman numeral or a template clause after the "
                             "mark does not refuse the entry")
    parser.add_argument("--allow-duplicates", action="store_true",
                        help="write names that collide with another entry")
    parser.add_argument("--quiet", action="store_true",
                        help="counts only, no per-line detail")
    args = parser.parse_args(argv)

    reviews = args.reviews or os.path.join(REPO_ROOT, "reviews")
    runs = (
        [job_module.Run.open(os.path.join(reviews, path)) for path in args.run]
        if args.run else [job_module.Run.latest(reviews)]
    )
    if not runs or runs[0] is None:
        parser.error(f"no runs under {reviews}")

    context = bundle_module.Context()
    merged, failed = merge_runs(runs)
    if args.derive_rungs:
        derive_rungs(context, merged, failed)
    eligible, refused = [], []
    for name in args.only or sorted(set(merged) | set(failed)):
        if name in merged:
            item = merged[name]
            # Grade with today's rules, not the verdict the run recorded: a
            # draft can pass `style-v12` and fail `style-v14`, and the reverse
            # happens too -- a `T4` false positive from this morning's gate is
            # a pass today (notes rows 54, 58).
            problems = grade(context, item)
            if problems and not args.force:
                rules = ", ".join(p["rule"] for p in problems)
                refused.append((name, f"fails today's gate ({rules})"))
            else:
                eligible.append(item)
            continue
        item = failed.get(name)
        if item is None:
            refused.append((name, "no recorded draft"))
            continue
        problems = grade(context, item)
        if problems and not args.force:
            rules = ", ".join(p["rule"] for p in problems)
            refused.append((name, f"fails today's gate ({rules})"))
        else:
            eligible.append(item)

    # A name with no block in the template file cannot be shown: writing its
    # localization creates an orphan key. One such name reached the merge as a
    # prerequisite reference (notes row 77).
    kept = []
    for item in eligible:
        template = template_for(context, item["dataName"])
        if template and item["dataName"] not in entry_blocks(
            json_path(template, args.mods)
        ):
            refused.append((
                item["dataName"],
                f"no entry block in Mods/{template}.json",
            ))
            continue
        kept.append(item)
    eligible = kept

    eligible, duplicates = without_collisions(eligible, context, args)
    for name, why in duplicates:
        refused.append((name, why))
    for name, why in refused:
        print(f"refused {name}: {why}")
    if not eligible:
        print("nothing to apply")
        return 1 if refused else 0

    counts, pending_writes, stale = plan_loc(eligible, context, args)
    pending_json: dict[str, list[str]] = {}
    json_counts = plan_json(eligible, context, args, pending_json, stale)

    summary = ", ".join(f"{count} {name}" for name, count in counts.items()
                        if count)
    if json_counts:
        summary += " | json: " + ", ".join(
            f"{count} {name}" for name, count in sorted(json_counts.items())
        )
    if not args.write:
        print(f"dry run: would change {summary} "
              f"({len(eligible)} entries)")
        return 0

    # Parse every template before anything is written. The first apply wrote
    # 30 files the game could not load -- a comma after the last property --
    # and reported success, because nothing checked what it produced.
    for path, lines in sorted(pending_json.items()):
        try:
            json.loads("\n".join(lines))
        except ValueError as exc:
            raise SystemExit(
                f"refusing to write {os.path.relpath(path, REPO_ROOT)}: "
                f"the edit produced invalid JSON ({exc})"
            ) from exc

    archive = snapshot(args.mods, args.backup)
    print(f"snapshot: {os.path.relpath(archive, REPO_ROOT)}")
    for path, lines in sorted(pending_writes.items()):
        write_lines(path, lines)
        print(f"wrote {os.path.relpath(path, REPO_ROOT)}")
    for path, lines in sorted(pending_json.items()):
        write_lines(path, lines)
        print(f"wrote {os.path.relpath(path, REPO_ROOT)}")
    print(f"applied {summary} ({len(eligible)} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
