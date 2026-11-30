"""Integrity checks over the authored mod data in Mods/.

These assert the contracts recorded in docs/notes.md, against the real
files. Where a check encodes a near-miss we actually had, the docstring
says so -- that is the point of keeping it.
"""

from __future__ import annotations

import re
import subprocess
import sys

import pytest

from conftest import BASE, LOC, MODS, REPO, load_json, parse_loc

# --- Projects that intentionally override a base-game project --------------
#
# These 11 are the ONLY place the mod touches existing core content. Each
# exists fully in the base game; the mod re-declares it to force the
# unlock chances to 100/100/100 so the drives behind it are always
# reachable (a playthrough showed they were otherwise missable). All other
# fields are copied verbatim from the base definition.
#
# This list is a RATCHET and a guardrail: a 12th override appearing fails
# the suite, because overriding core techs is a thing we have decided we
# do not want to keep doing (backlog #25). Shrink it, never grow it.
#
# Overrides are a deliberate exception, allowlisted file by file. The
# inventory started at 17 across four files (notes row 20) and is now 14
# across two: the two region overrides turned out to be forgotten test
# values and were removed, and the single effect "override" was identical
# to the base entry, so it changed nothing. Guardrail against a NEW
# accidental one appearing: nothing not listed here may override base
# data.
ALLOWED_OVERRIDES: dict[str, frozenset] = {
    "TIHabModuleTemplate.json": frozenset(
        {"Battlestations", "LayeredDefenseArray", "PointDefenseArray"}
    ),
    "TIProjectTemplate.json": frozenset(
        {
            "Project_CavityDrive",
            "Project_AdvancedCavityDrive",
            "Project_PebbleDrive",
            "Project_AntimatterSpiker",
            "Project_AntimatterMicrofissionDrive",
            "Project_AntimatterPlasmaCoreTorch",
            "Project_SuperconductingMassDriver",
            "Project_NeutronFluxTorch",
            "Project_TritonPolywellDrive",
            "Project_PegasusDrive",
            "Project_FirestarFissionLantern",
        }
    ),
}

BASE_OVERRIDES = ALLOWED_OVERRIDES["TIProjectTemplate.json"]

# An override may carry ONLY the fields it intends to change; everything
# else is inherited from the base entry at load time (notes row 24,
# docs/MODULES.md). Restating inherited fields pins them, and the pin goes
# stale whenever the game patches that project.
PERMITTED_OVERRIDE_FIELDS: dict[str, frozenset] = {
    "TIProjectTemplate.json": frozenset(
        {"initialUnlockChance", "maxUnlockChance", "factionAvailableChance"}
    ),
    "TIHabModuleTemplate.json": frozenset(
        {"specialRulesValue", "upgradesFromName"}
    ),
}

EFFECT_LOC = LOC / "TIEffectTemplate.en"
PLACEHOLDER_RE = re.compile(r"\{\d+\}")


def test_every_mod_json_file_parses():
    """All 18 mod JSON files must be valid JSON (notes row 8)."""
    files = sorted(MODS.glob("*.json"))
    # 17 of the game's 18 templates ship in the mod. TIRegionTemplate.json
    # was deleted in v1.3.0: its only entries were two forgotten test
    # overrides for Denmark/Greenland.
    assert len(files) >= 17, (
        f"expected the mod's template set, got {len(files)}"
    )
    broken = {}
    for f in files:
        try:
            load_json(f)
        except Exception as exc:  # noqa: BLE001 - report every failure
            broken[f.name] = str(exc)
    assert not broken, f"unparseable mod JSON: {broken}"


def test_project_datanames_are_unique(projects):
    names = [p["dataName"] for p in projects]
    dupes = {n for n in names if names.count(n) > 1}
    assert not dupes, f"duplicate project dataName(s): {sorted(dupes)}"


def test_prereqs_resolve_against_four_part_namespace(
    merged_projects, prereq_namespace
):
    """Every prereq must resolve somewhere in the four-part namespace.

    This is Golden Rule 1. Run against the merged table, because a partial
    override contributes no prereqs of its own and the inherited ones are
    just as capable of being wrong.
    """
    refs = {
        r for p in merged_projects.values() for r in (p.get("prereqs") or [])
    }
    unresolved = sorted(refs - prereq_namespace)
    assert not unresolved, (
        f"{len(unresolved)} prereq(s) resolve nowhere: {unresolved[:10]}"
    )


@pytest.mark.requires_game
def test_mod_prereqs_do_not_depend_on_dlc_content(
    projects, dlc_names, dlc_template_dirs
):
    """The mod must resolve on a vanilla install: no DLC-only prereqs.

    The four-part namespace (notes row 3) is the base game. Each DLC ships
    its own overlay -- DarkSkies carries 46 projects and 4 techs that exist
    nowhere else (notes row 18), under
    `DLC_Content/<dlc>/<scenario>_Scenario/Templates`. A prereq pointing at
    one of those is invisible to every player without the DLC: the project
    simply never unlocks, with no error anywhere.

    Scoped to the entries the MOD authors, because base-game content makes
    no DLC claims on its own. Skips cleanly when no DLC is installed.
    """
    if not dlc_template_dirs:
        pytest.skip("no DLC installed: nothing to depend on")
    if not dlc_names:
        pytest.skip("DLC present but contributes no new dataNames")

    refs = {r for p in projects for r in (p.get("prereqs") or [])}
    offenders = sorted(refs & dlc_names)
    assert not offenders, (
        "prereq(s) resolve only in DLC content, so the mod is unplayable "
        f"without it: {offenders}"
    )


def test_project_only_prereq_view_would_be_a_false_alarm(
    merged_projects, project_names, prereq_namespace
):
    """Documents the trap that almost caused a mass data rewrite.

    Viewing prereqs through TIProjectTemplate alone reports a large
    number of 'dangling' refs. They are not broken: they live in the base
    game or in the mod's tech gates (notes rows 2-3). If this test starts
    failing because the number moved, re-read those rows before touching
    any prereq -- the narrowing may be the bug, not the data.
    """
    refs = {
        r for p in merged_projects.values() for r in (p.get("prereqs") or [])
    }
    project_only_unresolved = refs - project_names
    truly_unresolved = refs - prereq_namespace

    assert truly_unresolved == set()
    # 532 until v3.2.0, then 530: the 73 re-pointed gates dropped four part
    # projects from the referenced set, and two of those were counted here
    # (`Project_IonBatteries`, `Project_SocialScienceResearchCenter`). The
    # number may move with the data; what must not move is the assertion above.
    assert len(project_only_unresolved) == 530, (
        "the project-only false-positive count changed "
        f"({len(project_only_unresolved)}); re-verify notes rows 2-3"
    )
    # Sanity: those 233 are all genuinely defined somewhere in the union.
    assert project_only_unresolved <= prereq_namespace


def test_every_project_has_a_tech_category(merged_projects):
    """No project may be uncategorized, in the view the game actually sees.

    This must run against the merged table: the 11 drive overrides are
    deliberately partial and inherit their category from the base entry
    (notes rows 24-25). Checking raw mod entries would report all 11 as
    uncategorized, which is exactly the false alarm this replaces.
    """
    missing = sorted(
        name
        for name, p in merged_projects.items()
        if not p.get("techCategory")
    )
    assert not missing, (
        f"{len(missing)} project(s) have no techCategory: {missing}"
    )


def test_mod_authored_projects_are_fully_populated(
    merged_projects, base_projects
):
    """Cost, category and prereqs are mandatory on every authored project.

    Scoped to mod-authored entries. Base-game roots such as
    Project_AlienMasterProject carry no `prereqs` at all -- 14 of them --
    and that is the game's data, not ours to fill in.
    """
    base_names = {p["dataName"] for p in base_projects}
    problems = []
    for name, p in merged_projects.items():
        if name in base_names:
            continue
        missing = [
            field
            for field in ("researchCost", "techCategory", "prereqs")
            if p.get(field) is None
        ]
        if missing:
            problems.append((name, missing))
    assert not problems, (
        f"{len(problems)} project(s) missing mandatory fields: "
        f"{problems[:10]}"
    )


def test_mod_authored_projects_declare_effects(merged_projects, base_projects):
    """Every project the MOD authors must carry an `effects` key.

    Equipment unlocks happen through `requiredProjectName` on the
    equipment template, so an unlock project legitimately has no effects
    -- but it must say so with `effects: []` (notes row 19).

    Base-game entries are exempt: 480 of them omit the key entirely, and
    that is the game's data, not ours to normalise. Base-derived projects
    inherit whatever base has.
    """
    base_names = {p["dataName"] for p in base_projects}
    missing = sorted(
        name
        for name, p in merged_projects.items()
        if name not in base_names and p.get("effects") is None
    )
    assert not missing, (
        f"{len(missing)} project(s) omit the effects key entirely: {missing}"
    )


def test_equipment_unlock_projects_grant_no_effects(merged_projects):
    """Projects that exist only to unlock gear should not also buff stats.

    120 projects are referenced by some template's `requiredProjectName`
    and none of them carries effects -- the unlock is the effect. This
    guards against drifting both mechanisms into the same project.
    """
    unlockers = set()
    for f in MODS.glob("*.json"):
        if f.name == "TIProjectTemplate.json":
            continue
        try:
            data = load_json(f)
        except Exception:
            continue
        if not isinstance(data, list):
            continue
        for e in data:
            if isinstance(e, dict) and e.get("requiredProjectName"):
                unlockers.add(e["requiredProjectName"])

    by_name = merged_projects
    offenders = sorted(
        n
        for n in unlockers & set(by_name)
        if by_name[n].get("effects")
    )
    assert not offenders, (
        f"{len(offenders)} unlock-by-reference project(s) also grant "
        f"effects: {offenders[:10]}"
    )


def test_no_new_overrides_of_base_data(base_projects):
    """No mod template may re-declare base-game data beyond the allowlist.

    Overriding core content is how you break someone else's game silently,
    and it is the pattern we want to stop using (backlog #25). This covers
    every template file, not just projects.
    """
    offenders: dict[str, list[str]] = {}
    inspected = 0
    for mod_file in sorted(MODS.glob("TI*.json")):
        base_file = BASE / mod_file.name
        if not base_file.exists():
            continue
        mod_data = load_json(mod_file)
        base_data = load_json(base_file)
        if not isinstance(mod_data, list) or not isinstance(base_data, list):
            continue
        inspected += 1
        base_names = {
            e["dataName"]
            for e in base_data
            if isinstance(e, dict) and e.get("dataName")
        }
        mod_names = {
            e["dataName"]
            for e in mod_data
            if isinstance(e, dict) and e.get("dataName")
        }
        new = sorted(
            (mod_names & base_names)
            - ALLOWED_OVERRIDES.get(mod_file.name, frozenset())
        )
        if new:
            offenders[mod_file.name] = new

    assert inspected >= 10, f"only inspected {inspected} templates"
    assert not offenders, (
        f"NEW override(s) of base-game data: {offenders}. Either stop "
        "overriding core content or extend ALLOWED_OVERRIDES with a reason."
    )


def test_no_new_base_project_overrides(projects, base_projects):
    """The mod must not re-declare base-game projects beyond the known 11.

    Golden Rule territory: overriding core content is how you break someone
    else's game silently. See BASE_OVERRIDES and backlog #25.
    """
    base_names = {p["dataName"] for p in base_projects}
    overrides = {p["dataName"] for p in projects} & base_names
    new = sorted(overrides - BASE_OVERRIDES)
    assert not new, (
        f"{len(new)} NEW override(s) of base-game projects: {new}. "
        "Either stop overriding core content or extend BASE_OVERRIDES "
        "with a reason in docs/notes.md."
    )


def test_overrides_carry_only_the_fields_they_change():
    """A partial override must not restate inherited fields.

    Merge semantics means anything omitted comes from the base entry. A
    full copy would pin those values, so a future game patch to the entry
    would be silently ignored by the mod.
    """
    problems = []
    for fname, allowed in PERMITTED_OVERRIDE_FIELDS.items():
        mf = MODS / fname
        if not mf.exists():
            continue
        for e in load_json(mf):
            name = e.get("dataName")
            if name not in ALLOWED_OVERRIDES.get(fname, frozenset()):
                continue
            extra = sorted(set(e) - {"dataName"} - allowed)
            if extra:
                problems.append((fname, name, extra))
    assert not problems, (
        f"{len(problems)} override(s) restate inherited fields: "
        f"{problems[:6]}"
    )


def test_overrides_actually_change_something():
    """An override identical to its base entry is dead weight.

    This is not hypothetical: `Effect_ImprovedSpaceCombatDamageControl5`
    was overridden for months while being byte-identical to the base
    entry, so it changed nothing and was removed (v1.3.0).
    """
    dead = []
    for fname, names in ALLOWED_OVERRIDES.items():
        base_file = BASE / fname
        if not base_file.exists():
            continue
        base_by_name = {
            e["dataName"]: e
            for e in load_json(base_file)
            if isinstance(e, dict) and e.get("dataName")
        }
        for e in load_json(MODS / fname):
            name = e.get("dataName")
            if name not in names or name not in base_by_name:
                continue
            merged = dict(base_by_name[name])
            merged.update(e)
            if merged == base_by_name[name]:
                dead.append(f"{fname}:{name}")
    assert not dead, f"override(s) identical to base: {dead}"


def test_project_localization_covers_every_mod_project(
    projects, base_projects
):
    """Each mod-authored project needs a displayName in the mod's loc file.

    Projects that override a base-game project are exempt: their name and
    summary come from the base-game localization, which we do not ship.
    """
    base_names = {p["dataName"] for p in base_projects}
    loc = parse_loc(LOC / "TIProjectTemplate.en")
    missing = [
        p["dataName"]
        for p in projects
        if p["dataName"] not in base_names
        and f"TIProjectTemplate.displayName.{p['dataName']}" not in loc
    ]
    assert not missing, (
        f"{len(missing)} mod project(s) have no displayName: {missing[:10]}"
    )


def test_project_localization_has_no_orphans(projects, project_names):
    """A loc key for a project that no longer exists is dead weight."""
    loc = parse_loc(LOC / "TIProjectTemplate.en")
    prefix = "TIProjectTemplate.displayName."
    orphans = sorted(
        key[len(prefix) :]
        for key in loc
        if key.startswith(prefix) and key[len(prefix) :] not in project_names
    )
    assert not orphans, f"{len(orphans)} orphan loc key(s): {orphans[:10]}"


def test_localization_has_no_duplicate_keys():
    """A repeated key silently overrides the earlier value at load time."""
    path = LOC / "TIProjectTemplate.en"
    seen: dict[str, int] = {}
    dupes: dict[str, int] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key = raw.partition("=")[0].strip()
        seen[key] = seen.get(key, 0) + 1
        if seen[key] == 2:
            dupes[key] = seen[key]
    assert not dupes, f"{len(dupes)} duplicate loc key(s): {list(dupes)[:10]}"


def test_placeholders_appear_only_in_effect_descriptions():
    """Golden Rule 2: {N} specifiers are effect-only (notes row 4)."""
    offenders = {}
    for path in sorted(LOC.glob("*.en")):
        if path.name == EFFECT_LOC.name:
            continue
        hits = PLACEHOLDER_RE.findall(path.read_text(encoding="utf-8-sig"))
        if hits:
            offenders[path.name] = hits[:5]
    assert not offenders, (
        f"placeholders outside effect descriptions: {offenders}"
    )


def test_effect_localization_still_uses_placeholders():
    """Guard the other direction: the effect file must keep its specifiers."""
    text = EFFECT_LOC.read_text(encoding="utf-8-sig")
    found = {spec for spec in PLACEHOLDER_RE.findall(text)}
    assert found, "TIEffectTemplate.en lost all placeholders (notes row 4)"
    # {8} is the multiplicative form; {18} the inverse. Both are in use.
    assert "{8}" in found, (
        "no {8} specifier found; multiplicative effects broken?"
    )
    assert "{18}" in found, "no {18} specifier found; inverse effects broken?"


# --- the dispatcher must not drift from the scripts it points at --------


def test_tiv_dispatches_only_to_files_that_exist():
    """Every `tiv` command must point at something real.

    Catches the ordinary decay where a script is moved or deleted and the
    entry point keeps advertising it. Module targets (`-m pkg.mod`) are
    resolved through the command's own PYTHONPATH entry.
    """
    from scripts import tiv

    missing: list[str] = []
    for name, cmd in tiv.COMMANDS.items():
        target = list(cmd.target)
        for i, part in enumerate(target):
            if part == sys.executable or part.startswith("-"):
                continue
            if target[i - 1] == "-m":
                base = REPO / (cmd.syspath or "")
                mod_file = (base / part.replace(".", "/")).with_suffix(
                    ".py"
                )
                top = base / part.split(".")[0]
                if mod_file.exists():
                    continue
                if top.is_dir():
                    # ours, but the module file is gone
                    missing.append(f"{name}: module {part}")
                # otherwise it is an external tool (e.g. pytest)
                continue
            if "/" in part or part.endswith(".py"):
                if not (REPO / part.lstrip("./")).exists():
                    missing.append(f"{name}: {part}")
    assert not missing, f"tiv points at missing targets: {missing}"


def test_tiv_refuses_a_mutating_command_without_a_dry_run_flag():
    """The safety net must actually fire, and change nothing.

    `generate` rewrites Mods/ when applied, so the dispatcher must refuse
    to run it bare.
    """
    before = (REPO / "Mods" / "TIProjectTemplate.json").read_bytes()
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "tiv.py"), "generate"],
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    assert proc.returncode == 2, (
        f"expected refusal (exit 2), got {proc.returncode}: {proc.stdout}"
    )
    assert "can write Mods/" in proc.stderr, proc.stderr
    assert "backup_data.sh" in proc.stderr, (
        "a Mods/-writing refusal must tell the maintainer to take a backup"
    )
    after = (REPO / "Mods" / "TIProjectTemplate.json").read_bytes()
    assert before == after, "a refused command still modified the data"


def test_version_file_matches_modinfo():
    """AGENTS.md: VERSION, ModInfo.json and the changelog head agree."""
    version = (REPO / "VERSION").read_text().strip()
    info = load_json(MODS / "ModInfo.json")
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), (
        f"VERSION must be X.Y.Z semver, got {version!r}"
    )
    assert info["Version"] == version, (
        f"ModInfo.json says {info['Version']!r}, VERSION says {version!r}"
    )


def test_friendly_name_matches_the_shipped_display_name():
    """The same string lives twice; they must not disagree.

    `apply` writes a draft into `.en` (what the game shows) and into the
    template JSON's `friendlyName` (what a maintainer greps). Blocks that put
    `friendlyName` above `dataName` made the write land one entry up, so 217
    entries carried their neighbour's name and searching the data for a name
    the game displays found nothing (notes row 86, backlog #28).

    Entries with no `friendlyName` are not checked: the 11 overrides inherit
    theirs, and pinning an inherited name is the thing #33 is about.
    """
    import json

    loc = {}
    for path in sorted(LOC.glob("*.en")):
        loc.update(parse_loc(path))

    mismatched = []
    checked = 0
    for path in sorted(MODS.glob("TI*Template.json")):
        template = path.name[: -len(".json")]
        for entry in json.loads(path.read_text(encoding="utf-8-sig")):
            name = entry.get("dataName")
            if not name:
                continue
            shown = loc.get(f"{template}.displayName.{name}")
            friendly = (entry.get("friendlyName") or "").strip()
            if not shown or not friendly:
                continue
            checked += 1
            if friendly != shown.strip():
                mismatched.append((name, friendly, shown.strip()))

    assert checked > 1000, f"only checked {checked} entries"
    assert not mismatched, (
        "friendlyName disagrees with the displayed name: "
        + "; ".join(f"{n}: {json.dumps(f)} vs {json.dumps(s)}"
                    for n, f, s in mismatched[:5])
    )


def test_no_description_opens_with_a_measured_filler_phrase():
    """The eight openings are measured, so none of them may survive in data.

    They accounted for 312 of the 1,139 descriptions at v2.39.0, against 0 of
    the base game's 60. The 300-entry deslop pass plus its repairs cleared
    them; a new draft that reintroduces one fails here rather than waiting for
    a reader to notice the tree reads like one author on one afternoon.
    """
    phrases = (
        "we refine", "we have spent", "the work is", "we have tuned",
        "we are not", "this effort", "it is not", "the work builds",
    )
    offenders = []
    for path in sorted(LOC.glob("*.en")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" not in line or ".description." not in line:
                continue
            key, text = line.split("=", 1)
            folded = text.strip().lower()
            for phrase in phrases:
                if folded.startswith(phrase):
                    offenders.append((key.rsplit(".", 1)[-1], phrase))
                    break
    assert not offenders, (
        f"{len(offenders)} description(s) still open with a filler phrase: "
        f"{offenders[:5]}"
    )
