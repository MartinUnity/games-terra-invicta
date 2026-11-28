# Personal workflow layer — how I want agents to work with me

This is the PERSONAL layer: rules that apply to EVERY project
regardless of subject. A project's own AGENTS.md overrides anything
here when they conflict (the closer file wins). Keep the canonical
copy of this text in ONE place and point every harness at it (see the
install notes at the bottom); never keep divergent copies.

## How work gets done

- Smallest coherent change that satisfies the request, including the
  callers and integration points it implies. No speculative
  abstractions, no optional features nobody asked for.
- Every logical change is committed when it is done and verified --
  small, frequent commits over big batches. If the project declares
  versioning rules, they apply (version = commit = tag = changelog
  entry, in lockstep).
- Never revert or discard work I did not ask you to revert. Never
  delete unstressed scaffolding "for cleanliness".
- Ask before anything with a blast radius: pushes, publishes,
  deploys, migrations, destructive resets, anything on shared or
  production systems. Asking one concrete question is fine when the
  answer changes correctness; do not ask me to choose between
  equivalent implementation details.

## Evidence over recall

- Nothing is a fact about an external system until OUR OWN probe
  answered on the live thing. Docs, tutorials and memory are
  hypotheses. If the project keeps an evidence log, cite rows -- and
  append a row for anything newly probed.
- Read the output of what you ran. "Verified" may only be claimed
  with the corresponding run in the transcript and its output read
  and understood.

## Testing

- Re-run the project's checks after any change; a syntax pass is not
  a behavior pass.
- Every bug fix ships with tests that FAIL against the pre-fix code
  (mutation-test: revert the fix locally and watch them fail). A fix
  whose tests pass both sides of the change protects nothing.
- When unsure of an API's shape, probe it or read real examples in
  the repo -- do not trust old examples from the internet.

## Session bookkeeping

- Before starting: read the project's BACKLOG and the relevant
  design docs. Before ending: write a handover (what was done, what
  was verified and HOW, the exact next step) to the backlog, append
  findings to the evidence log, and finish any version bookkeeping.
- Instruction files (AGENTS.md and kin) never accumulate state,
  findings or history -- that goes to the doc it belongs to.

## Install per harness (user-global, once, not per project)

| Harness | Put this text (or a one-line pointer to it) in |
|---|---|
| Mistral Vibe | `~/.vibe/AGENTS.md` |
| Claude Code | `~/.claude/CLAUDE.md` (or `@`-import this file from there) |
| OpenCode | `~/.config/opencode/AGENTS.md` |
| Codex CLI | `~/.codex/AGENTS.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` |

Global paths drift between versions -- confirm with the harness's
own docs before the first use. Some tools also read per-project
`AGENTS.md` natively, which is where the project layer lives without
needing any adapter.
