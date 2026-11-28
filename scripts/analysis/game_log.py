#!/usr/bin/env python3
"""Read the game's live log instead of a pasted copy of it.

Backlog #24: error and talent analysis used to run off `log_errors.txt`, a
hand-pasted excerpt of a Unity `Player.log` that was six builds stale by the
time anyone read it. The live file is one symlink away -- `GameLog.log` in the
repo root points at the Proton prefix's `Player.log` -- so this reads it
directly and never writes anything.

It answers the three questions the pasted log was used for:

  * what the game actually loaded from the mod  (`--mod`)
  * what it complained about                      (`--errors`)
  * whether a specific dataName or template file shows up at all (`--grep`)

Exit codes: 0 = report produced, 2 = no log found (the message says where it
looked and how to point at one).
"""

from __future__ import annotations

import argparse
import collections
import os
import re
import sys
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))

# The repo symlink first: it is the documented, machine-independent name.
REPO_LOG = os.path.join(REPO_ROOT, "GameLog.log")
# Proton prefix, in case the symlink is missing on a fresh machine.
PROTON_LOG = os.path.expanduser(
    "~/.local/share/Steam/steamapps/compatdata/1176470/pfx/drive_c/"
    "users/steamuser/AppData/LocalLow/Pavonis Interactive/TerraInvicta/"
    "Player.log"
)

# Unity writes these shapes. "Error initializing animator" is a real example
# from this install; the exception names are the ones Terra Invicta emits.
ERROR_PATTERNS = (
    re.compile(r"^Error\b"),
    re.compile(r"^ERROR\b"),
    re.compile(r"^Exception\b"),
    re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(Exception|Error)\b"),
    re.compile(r"^Assertion failed"),
    re.compile(r"^(MissingReference|NullReference|IndexOutOfRange)Exception"),
    re.compile(r"\bException: "),
)

MOD_DIR_PATTERN = re.compile(r"Adding Enabled Mod Directory:\s*(.+?)\s*$")
MERGED_PATTERN = re.compile(r"Successfully Merged Mod Template:\s*(.+?)\s*$")
VERDICT_PATTERN = re.compile(
    r"Previous launch failed due to bad mod templates:\s*(\w+)"
)


def resolve_log(explicit: str | None) -> str | None:
    """First existing candidate: --path, the repo symlink, the Proton path.

    An explicitly passed `--path` is authoritative: if it does not exist this
    returns None rather than quietly reading a different log, which would
    report the wrong session without saying so.
    """
    if explicit:
        return explicit if os.path.exists(explicit) else None
    for path in (REPO_LOG, PROTON_LOG):
        if os.path.exists(path):
            return path
    return None


def read_lines(path: str) -> list[str]:
    # utf-8-sig because Unity logs start with a BOM on Windows;
    # errors="replace" because a half-written log can end mid-codepoint.
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        return handle.read().splitlines()


def is_error(line: str) -> bool:
    stripped = line.strip()
    return any(pattern.search(stripped) for pattern in ERROR_PATTERNS)


def error_blocks(lines: list[str], context: int = 2) -> list[dict]:
    """Group error lines by message, with line numbers and some context."""
    blocks = []
    for index, line in enumerate(lines):
        if not is_error(line):
            continue
        end = min(index + 1 + context, len(lines))
        blocks.append(
            {
                "line": index + 1,
                "message": line.strip(),
                "context": [
                    lines[i].strip()
                    for i in range(index + 1, end)
                    if lines[i].strip()
                ],
            }
        )
    return blocks


def session_summary(lines: list[str]) -> dict:
    engine = ""
    mod_dir = ""
    for line in lines:
        if not engine and "Initialize engine version" in line:
            engine = line.split("Initialize engine version", 1)[1].strip(" :")
        match = MOD_DIR_PATTERN.search(line)
        if match and not mod_dir:
            mod_dir = match.group(1)
    return {
        "engine": engine,
        "mod_dir": mod_dir,
        "clean_exit": any("OnApplicationQuit" in line for line in lines),
        "lines": len(lines),
    }


def mod_files(lines: list[str], mod_dir: str) -> list[str]:
    """The files the game listed under the enabled mod directory."""
    if not mod_dir:
        return []
    found = []
    started = False
    for line in lines:
        if MOD_DIR_PATTERN.search(line):
            started = True
            continue
        if not started:
            continue
        stripped = line.strip()
        if stripped.startswith(mod_dir):
            found.append(stripped[len(mod_dir) :].lstrip("/"))
            continue
        if stripped:
            break
    return found


def print_header(path: str, lines: list[str]) -> None:
    size = os.path.getsize(path)
    mtime = datetime.fromtimestamp(os.path.getmtime(path))
    print(f"Log:     {path}")
    print(f"Written: {mtime:%Y-%m-%d %H:%M}  ")
    print(f"         {size:,} bytes, {len(lines):,} lines")
    summary = session_summary(lines)
    if summary["engine"]:
        print(f"Engine:  {summary['engine']}")
    exited = (
        "yes (OnApplicationQuit)" if summary["clean_exit"] else "not recorded"
    )
    print(f"Exited:  {exited}")
    print()


def print_mod_section(lines: list[str]) -> None:
    summary = session_summary(lines)
    mod_dir = summary["mod_dir"]
    if not mod_dir:
        print("Mod load: the log has no 'Adding Enabled Mod Directory' line.")
        print("          The mod has never been loaded in this log.")
        return
    files = mod_files(lines, mod_dir)
    print(f"Mod load: {mod_dir}  ({len(files)} files listed)")
    for name in files:
        print(f"  {name}")
    if not files:
        print("  (the directory line is present but no files follow it)")
    print()


def print_error_section(lines: list[str], verbose: bool) -> None:
    blocks = error_blocks(lines)
    if not blocks:
        print("Errors:   none.")
        return
    grouped = collections.OrderedDict()
    for block in blocks:
        grouped.setdefault(block["message"], []).append(block)
    print(f"Errors:   {len(blocks)} line(s), {len(grouped)} distinct")
    for message, occurrences in grouped.items():
        where = ", ".join(str(b["line"]) for b in occurrences[:5])
        print(f"  [{len(occurrences)}x] line {where}: {message[:160]}")
        if verbose:
            for context_line in occurrences[0]["context"]:
                print(f"        {context_line[:160]}")
    print()


def merged_templates(lines: list[str]) -> collections.Counter:
    """Per-template merge confirmations, keyed by file name.

    The engine logs `Successfully Merged Mod Template: <path>` for every
    template it merges, which is the game itself confirming merge (not
    replace) semantics on real data (notes rows 24, 34).
    """
    counts: collections.Counter = collections.Counter()
    for line in lines:
        match = MERGED_PATTERN.search(line)
        if match:
            counts[os.path.basename(match.group(1))] += 1
    return counts


def template_verdicts(lines: list[str]) -> list[str]:
    """The game's own `bad mod templates` answer, one per scenario load."""
    return [
        match.group(1)
        for match in (VERDICT_PATTERN.search(line) for line in lines)
        if match
    ]


def mod_files_on_disk() -> set[str]:
    """Template files currently in Mods/, for comparison with the log."""
    mods = os.path.join(REPO_ROOT, "Mods")
    if not os.path.isdir(mods):
        return set()
    # Templates are TI*.json; ModInfo.json is metadata, not a template.
    return {
        name
        for name in os.listdir(mods)
        if name.startswith("TI") and name.endswith(".json")
    }


def print_merge_section(lines: list[str]) -> None:
    counts = merged_templates(lines)
    verdicts = template_verdicts(lines)
    if not counts and not verdicts:
        print("Templates: the log records no mod-template merge lines.")
        return

    if counts:
        total = sum(counts.values())
        print(f"Templates: {total} merge(s) of {len(counts)} file(s)")
        on_disk = mod_files_on_disk()
        stale, absent = [], []
        for name in sorted(counts):
            marker = ""
            if on_disk and name not in on_disk:
                marker = "  <- no longer in Mods/ (log predates removal)"
                stale.append(name)
            print(f"  {name}  x{counts[name]}{marker}")
        for name in sorted(on_disk - set(counts)):
            absent.append(name)
        if absent:
            print(
                "  not loaded in this session: " + ", ".join(absent)
            )
        if stale:
            print(
                "  NOTE: log is from an older mod state; relaunch and "
                "re-read it before trusting its verdict."
            )
    if verdicts:
        unique = sorted(set(verdicts))
        print(
            f"Verdict:   'bad mod templates' reported {', '.join(unique)} "
            f"({len(verdicts)} scenario load(s) in this log)"
        )
    print()


def print_grep(lines: list[str], pattern: str) -> None:
    regex = re.compile(pattern, re.IGNORECASE)
    hits = [
        (index + 1, line.strip())
        for index, line in enumerate(lines)
        if regex.search(line)
    ]
    if not hits:
        print(f"No line matches {pattern!r}.")
        return
    print(f"{len(hits)} line(s) match {pattern!r}:")
    for lineno, text in hits[:40]:
        print(f"  {lineno}: {text[:160]}")
    if len(hits) > 40:
        print(f"  ... {len(hits) - 40} more")
    print()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        default=None,
        help="Player.log to read (default: ./GameLog.log, then Proton)",
    )
    parser.add_argument(
        "--mod", action="store_true", help="only the mod-load section"
    )
    parser.add_argument(
        "--errors",
        action="store_true",
        help="only errors and exceptions, with their first context lines",
    )
    parser.add_argument(
        "--grep", default=None, help="only lines matching this regex"
    )
    parser.add_argument(
        "--tail",
        type=int,
        default=0,
        help="only look at the last N lines (0 = whole file)",
    )
    args = parser.parse_args(argv)

    path = resolve_log(args.path)
    if path is None:
        print("No game log found. Looked at:", file=sys.stderr)
        for candidate in (args.path, REPO_LOG, PROTON_LOG):
            if candidate:
                print(f"  {candidate}", file=sys.stderr)
        print(
            "\nStart the game once, or pass --path to a Player.log.",
            file=sys.stderr,
        )
        return 2

    lines = read_lines(path)
    if args.tail > 0:
        lines = lines[-args.tail :]

    print_header(path, lines)
    if args.grep:
        print_grep(lines, args.grep)
        return 0
    if args.mod:
        print_mod_section(lines)
        print_merge_section(lines)
        return 0
    if args.errors:
        print_error_section(lines, verbose=True)
        return 0

    print_mod_section(lines)
    print_merge_section(lines)
    print_error_section(lines, verbose=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
