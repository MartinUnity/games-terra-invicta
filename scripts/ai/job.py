#!/usr/bin/env python3
"""Resumable batch state: stop anywhere, resume exactly there.

The endpoint is shared with the user's other work and serves one caller at a
time, so a run cannot be a single 29-hour process. At the measured ~90 s per
entry, 1153 entries is a multi-evening job that will be interrupted, often
ungracefully. This module is the part that makes that safe.

The three rules it exists to enforce:

* **Progress is the filesystem.** Every finished entry is its own JSON file
  under `<run>/items/`, written atomically (temp file then `os.replace`). A
  killed process loses at most the entry in flight.
* **`running` is never persisted.** There is no state from which a resume
  could believe an entry is being worked on: either the item file exists
  (done) or it does not (pending again). Nothing can get stuck.
* **One writer per run.** A lock file holding a pid refuses a second process,
  because two runs against the shared endpoint is exactly the collision the
  user warned about. A lock whose pid is gone is taken over, not honoured.

    ./scripts/tiv.py describe --status
    ./scripts/tiv.py describe --limit 5 --dry-run
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(
    __file__)), "..", ".."))
REVIEWS = os.path.join(REPO_ROOT, "reviews")

DONE = "done"
FAILED = "failed"
MAX_ATTEMPTS = 3


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def atomic_write_json(path: str, payload: dict) -> None:
    """Write JSON so a reader never sees half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


class RunLocked(RuntimeError):
    """Another process is working this run."""


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (OSError, ProcessLookupError):
        return False
    return True


class Run:
    """One batch: a manifest of statuses plus one file per finished entry."""

    def __init__(self, root: str, manifest: dict) -> None:
        self.root = root
        self.manifest = manifest

    # -- creation and loading ------------------------------------------
    @classmethod
    def create(
        cls,
        names: list[str],
        *,
        model: str,
        style_version: str,
        prompt_sha: str,
        parent: str = REVIEWS,
    ) -> "Run":
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        root = os.path.join(parent, run_id)
        suffix = 1
        while os.path.exists(root):
            suffix += 1
            root = os.path.join(parent, f"{run_id}-{suffix}")
        manifest = {
            "schema": 1,
            "run_id": os.path.basename(root),
            "created": now_iso(),
            "model": model,
            "style_version": style_version,
            "prompt_sha": prompt_sha,
            "items": {
                name: {"status": "pending", "attempts": 0}
                for name in sorted(names)
            },
        }
        run = cls(root, manifest)
        os.makedirs(os.path.join(root, "items"), exist_ok=True)
        run.save()
        return run

    @classmethod
    def open(cls, root: str) -> "Run":
        path = os.path.join(root, "manifest.json")
        with open(path, encoding="utf-8") as handle:
            return cls(root, json.load(handle))

    @classmethod
    def latest(cls, parent: str = REVIEWS) -> "Run | None":
        if not os.path.isdir(parent):
            return None
        candidates = sorted(
            (
                os.path.join(parent, name)
                for name in os.listdir(parent)
                if os.path.isfile(os.path.join(parent, name, "manifest.json"))
            ),
            key=os.path.getmtime,
        )
        return cls.open(candidates[-1]) if candidates else None

    # -- persistence ---------------------------------------------------
    def save(self) -> None:
        atomic_write_json(os.path.join(self.root, "manifest.json"),
                          self.manifest)

    def item_path(self, name: str) -> str:
        return os.path.join(self.root, "items", f"{name}.json")

    def record(self, name: str, payload: dict) -> None:
        """Persist one finished entry, then update the manifest.

        The item file is written first on purpose: if the process dies
        between the two writes, the work is not lost -- `pending()` treats a
        file that exists as done even when the manifest disagrees, and the
        next `--status` repairs it.
        """
        atomic_write_json(self.item_path(name), payload)
        entry = self.manifest["items"].setdefault(
            name, {"status": "pending", "attempts": 0}
        )
        entry["status"] = payload.get("status", DONE)
        entry["attempts"] = entry.get("attempts", 0) + 1
        entry["verdict"] = payload.get("verdict")
        entry["gates"] = [
            gate["rule"] for gate in payload.get("problems", [])
        ]
        entry["latency_s"] = payload.get("latency_s")
        entry["updated"] = now_iso()
        self.save()

    def result(self, name: str) -> dict | None:
        path = self.item_path(name)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    # -- queries -------------------------------------------------------
    def is_done(self, name: str) -> bool:
        """Done means a recorded result, not merely a file on disk.

        A failed attempt also writes a file (so the raw response survives),
        which is why the status inside it decides, not its existence. The
        file still wins over the manifest when the two disagree: that is the
        crash window between the two writes, and repeating finished work is
        worse than trusting the file.
        """
        result = self.result(name)
        if result is not None:
            return result.get("status") == DONE
        return self.manifest["items"].get(name, {}).get("status") == DONE

    def pending(self) -> list[str]:
        """Entries still worth an attempt, in manifest order."""
        out = []
        for name in self.manifest["items"]:
            state = self.manifest["items"][name]
            if self.is_done(name) or state.get("status") == DONE:
                continue
            if state.get("attempts", 0) >= MAX_ATTEMPTS:
                continue
            out.append(name)
        return out

    def failed(self) -> list[str]:
        return [
            name for name, state in self.manifest["items"].items()
            if state.get("status") == FAILED
            and not self.is_done(name)
        ]

    def counts(self) -> dict:
        """Partition every entry into exactly one of done/pending/exhausted.

        `failed` used to be counted both as a failure and as still pending,
        which printed a negative `exhausted`. These numbers answer "how much
        work is left", so they have to add up: done + pending + exhausted ==
        total, with `errored` as a clearly-overlapping diagnostic (v2.6.0).
        """
        total = len(self.manifest["items"])
        done = sum(1 for name in self.manifest["items"] if self.is_done(name))
        pending = len(self.pending())
        errored = sum(
            1 for name in self.manifest["items"]
            if not self.is_done(name)
            and (self.result(name) or {}).get("status") == FAILED
        )
        return {
            "run": self.manifest.get("run_id"),
            "model": self.manifest.get("model"),
            "total": total,
            "done": done,
            "pending": pending,
            "exhausted": total - done - pending,
            "errored": errored,
        }

    def eta_seconds(self) -> float | None:
        """Remaining time from the entries this run has actually timed."""
        latencies = [
            item["latency_s"]
            for item in self.manifest["items"].values()
            if isinstance(item.get("latency_s"), (int, float))
        ]
        pending = len(self.pending())
        if not latencies or not pending:
            return None
        return (sum(latencies) / len(latencies)) * pending

    # -- single writer -------------------------------------------------
    def lock(self) -> "RunLock":
        return RunLock(self.root)


class RunLock:
    """A pid file that refuses a second writer, and heals a stale one."""

    def __init__(self, root: str) -> None:
        self.path = os.path.join(root, ".lock")
        self.acquired = False

    def __enter__(self) -> "RunLock":
        self.acquire()
        return self

    def __exit__(self, *exc_info) -> None:
        self.release()

    def acquire(self) -> None:
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as handle:
                try:
                    holder = json.load(handle)
                except json.JSONDecodeError:
                    holder = {}
            pid = holder.get("pid")
            if isinstance(pid, int) and pid != os.getpid() and _alive(pid):
                raise RunLocked(
                    f"{os.path.basename(os.path.dirname(self.path))} is "
                    f"already being written by pid {pid}; the endpoint "
                    "serves one caller at a time"
                )
        atomic_write_json(self.path, {
            "pid": os.getpid(),
            "since": now_iso(),
            "host": os.uname().nodename,
        })
        self.acquired = True

    def release(self) -> None:
        if self.acquired and os.path.exists(self.path):
            os.remove(self.path)
        self.acquired = False


def sleep_between(seconds: float) -> None:
    """Small seam so tests do not wait for real intervals."""
    if seconds > 0:
        time.sleep(seconds)
