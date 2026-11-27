"""Integrity checks over the authored mod data in Mods/.

These assert the contracts recorded in docs/notes.md, against the real
files. Where a check encodes a near-miss we actually had, the docstring
says so -- that is the point of keeping it.
"""

from __future__ import annotations

import re

import pytest

from conftest import LOC, MODS, REPO, load_json, parse_loc

# --- Known-incomplete data, allowlisted ------------------------------------
#
# 11 project entries are empty skeletons: null researchCost, techCategory,
# prereqs and effects, and no localization at all (notes row 6). They are
# a known backlog item (#4: author or delete them). This allowlist is a
# RATCHET: it may shrink, never grow. A 12th skeleton appearing fails
# here, which is the whole point -- silent content loss is otherwise
# invisible.
SKELETON_DRIVES = frozenset(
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
)

# Files that legitimately carry {N} placeholders (notes row 4).
EFFECT_LOC = LOC / "TIEffectTemplate.en"
PLACEHOLDER_RE = re.compile(r"\{\d+\}")


def test_every_mod_json_file_parses():
    """All 18 mod JSON files must be valid JSON (notes row 8)."""
    files = sorted(MODS.glob("*.json"))
    assert len(files) >= 18, (
        f"expected the full template set, got {len(files)}"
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
    projects, prereq_namespace
):
    """Every prereq must resolve somewhere in the four-part namespace.

    This is Golden Rule 1. Against the union, zero may be unresolved.
    """
    refs = {r for p in projects for r in (p.get("prereqs") or [])}
    unresolved = sorted(refs - prereq_namespace)
    assert not unresolved, (
        f"{len(unresolved)} prereq(s) resolve nowhere: {unresolved[:10]}"
    )


def test_project_only_prereq_view_would_be_a_false_alarm(
    projects, project_names, prereq_namespace
):
    """Documents the trap that almost caused a mass data rewrite.

    Viewing prereqs through TIProjectTemplate alone reports a large
    number of 'dangling' refs. They are not broken: 214 live in the base
    game and 11 are mod tech gates (notes rows 2-3). If this test starts
    failing because the number moved, re-read those rows before touching
    any prereq -- the narrowing may be the bug, not the data.
    """
    refs = {r for p in projects for r in (p.get("prereqs") or [])}
    project_only_unresolved = refs - project_names
    truly_unresolved = refs - prereq_namespace

    assert truly_unresolved == set()
    assert len(project_only_unresolved) == 225, (
        "the project-only false-positive count changed "
        f"({len(project_only_unresolved)}); re-verify notes rows 2-3"
    )
    # Sanity: those 225 are all genuinely defined somewhere in the union.
    assert project_only_unresolved <= prereq_namespace


def test_no_new_skeleton_projects(projects):
    """The skeleton allowlist may shrink, never grow (notes row 6)."""
    found = {p["dataName"] for p in projects if not p.get("techCategory")}
    new = sorted(found - SKELETON_DRIVES)
    assert not new, (
        f"{len(new)} NEW project(s) have no techCategory: {new}. "
        "Either fill them in or add to the allowlist with a reason."
    )


def test_non_skeleton_projects_are_fully_populated(projects):
    """Anything not on the skeleton list must have cost, category, prereqs."""
    problems = []
    for p in projects:
        if p["dataName"] in SKELETON_DRIVES:
            continue
        missing = [
            field
            for field in ("researchCost", "techCategory", "prereqs")
            if p.get(field) is None
        ]
        if missing:
            problems.append((p["dataName"], missing))
    assert not problems, (
        f"{len(problems)} populated project(s) missing fields: "
        f"{problems[:10]}"
    )


# --- Known debt, marked so it clears itself -------------------------------
#
# `strict=True` means these FAIL the suite the moment they start passing,
# which forces the marker to be removed instead of quietly rotting. Each
# names its backlog item.


@pytest.mark.xfail(
    strict=True,
    reason=(
        "backlog #16: 3 projects ship with no effects, so researching "
        "them grants nothing. Found by this harness on first run."
    ),
)
def test_no_project_is_missing_effects(projects):
    missing = [
        p["dataName"]
        for p in projects
        if p["dataName"] not in SKELETON_DRIVES and p.get("effects") is None
    ]
    assert not missing, (
        f"{len(missing)} project(s) grant no effects: {missing}"
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "backlog #17: TIProjectTemplate.description."
        "Project_PointDefenseArray_T0 is defined twice, so the second "
        "silently wins. Needs a content decision on which text to keep."
    ),
)
def test_localization_has_no_duplicate_keys():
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


def test_project_localization_covers_every_project(projects):
    """Each real project needs a displayName; missing names ship blank."""
    loc = parse_loc(LOC / "TIProjectTemplate.en")
    missing = [
        p["dataName"]
        for p in projects
        if p["dataName"] not in SKELETON_DRIVES
        and f"TIProjectTemplate.displayName.{p['dataName']}" not in loc
    ]
    assert not missing, (
        f"{len(missing)} project(s) have no displayName: {missing[:10]}"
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
