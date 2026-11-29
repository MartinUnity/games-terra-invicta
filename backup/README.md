# `backup/` — local snapshots, never committed

Everything in this directory is **gitignored except this README**. Nothing
here is part of the mod, and nothing here is required to rebuild the project:
the source of truth is the data in `Mods/` plus the tooling in `scripts/`,
and the tooling can regenerate everything else.

It exists because recovery material kept getting written *next to* the repo,
where it is then impossible to find. Keeping it here means `ls backup/` always
answers "what did we keep, and when".

## What is allowed in here

`scripts/tools/backup_audit.py` enforces this list, `tiv sync` warns about
anything that does not match it, and `tests/test_scripts.py` fails if a stray
file is left behind.

| Pattern | What it is |
|---|---|
| `refs-<YYYYMMDD>.bundle` | `git bundle` of every ref (`--all`): the recovery copy taken before branches or history are pruned. |
| `data-<YYYYMMDD>.tar.gz` | Snapshot of `Mods/` taken before a bulk rewrite. |
| `reviews-<YYYYMMDD>.tar.gz` | The `describe` draft chain (`reviews/`): the AI drafts every name, summary and description came from. Gitignored, so this is the only copy — taken before the `dataName` migration renames the entries it refers to. |
| `README.md` | This file. |

Anything else — a stray `.json`, an old `*.bak`, a downloaded archive — is
housekeeping debt and should be deleted, not explained.

## Current contents

- `refs-20261128.bundle` (24 MB) — every ref as it stood at v1.7.0, taken
  immediately before the 34 stale local branches and 30 stale remote branches
  were deleted. Verified with `git bundle verify` ("records a complete
  history").

- `reviews-20261129.tar.gz` (2.6 MB, 2,287 entries) — the draft chain as it
  stood at v2.48.0, 116 runs. The `describe` run still in flight
  (`20261129T151135Z`) is excluded because a live directory does not tar
  cleanly; re-take this file after that run's drafts are applied and before
  the `#31` rename, and this note should then say 117 runs.

## How to use one

```bash
# What is in it?
git bundle list-heads backup/refs-20261128.bundle

# Restore a single branch out of it (without touching the working tree)
git fetch backup/refs-20261128.bundle 'refs/heads/*:refs/heads/restored/*'

# Or clone the whole thing somewhere else
git clone backup/refs-20261128.bundle /tmp/terra-invicta-2026-11-28
```
