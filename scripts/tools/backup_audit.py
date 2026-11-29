#!/usr/bin/env python3
"""Check that `backup/` holds only the recovery artefacts it is for.

The directory is gitignored, which means nothing else will ever tidy it: a
stray file there is invisible to review, to CI, and to `git status`. So the
rule is written down in `backup/README.md`, enforced here, warned about during
`tiv sync`, and asserted by the harness.

Exit codes: 0 = clean (or warnings only), 1 = strays found with `--strict`,
2 = the directory itself is missing.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
BACKUP_DIR = os.path.join(REPO_ROOT, "backup")

# What may live in backup/. Deliberately narrow: a name that does not say when
# it was taken or what it contains is a file nobody will dare delete later.
ALLOWED = (
    "README.md",
    "refs-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].bundle",
    "data-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].tar.gz",
    "reviews-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].tar.gz",
)


def approvals(name: str) -> bool:
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in ALLOWED)


def scan(directory: str) -> tuple[list[str], list[str], int]:
    """Return (approved, unexpected, total_bytes) for one directory."""
    approved: list[str] = []
    unexpected: list[str] = []
    total = 0
    for entry in sorted(os.listdir(directory)):
        path = os.path.join(directory, entry)
        if os.path.isdir(path):
            unexpected.append(entry + "/")
            continue
        if approvals(entry):
            approved.append(entry)
            total += os.path.getsize(path)
        else:
            unexpected.append(entry)
    return approved, unexpected, total


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dir",
        default=BACKUP_DIR,
        help="directory to audit (default: <repo>/backup)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when unexpected files are present (the harness uses it)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="say nothing when the directory is clean",
    )
    args = parser.parse_args(argv)

    if not os.path.isdir(args.dir):
        print(f"backup: no such directory: {args.dir}", file=sys.stderr)
        return 2

    approved, unexpected, total = scan(args.dir)

    if not args.quiet or unexpected:
        megabytes = total / (1024 * 1024)
        print(
            f"backup: {len(approved)} approved artefact(s), {megabytes:.1f} MB"
        )
        for name in approved:
            print(f"  ok       {name}")
    for name in unexpected:
        print(
            f"  STRAY    {name}  <- not an approved snapshot name "
            f"({', '.join(ALLOWED[1:])})",
            file=sys.stderr,
        )
    if unexpected:
        print(
            "backup: this directory is gitignored, so nothing else will tidy "
            "it.\n"
            "        Either rename it to <kind>-<YYYYMMDD>.<ext>, or delete "
            "it (see backup/README.md).",
            file=sys.stderr,
        )
        return 1 if args.strict else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
