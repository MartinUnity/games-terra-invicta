#!/usr/bin/env bash
# check_structure.sh -- the lockstep gate.
#
# Enforces the project constitution's versioning invariants with
# EXECUTABLE checks instead of prose, so they hold no matter which
# model/harness did the work.
#
#   tools/check_structure.sh          default mode: internal consistency
#                                     (version file <-> changelog). Use
#                                     this from the pre-commit hook.
#   tools/check_structure.sh --tag   release mode: ALSO requires the
#                                     newest git tag to agree with both.
#                                     Use this in CI, or manually after
#                                     tagging a version.
#
# Exit codes: 0 = all agreed, 1 = at least one FAIL.

set -u

# ---------- config ----------
VERSION_FILE="VERSION"   # repo-root file holding exactly one version
                         # number. Source of truth; ModInfo.json is
                         # compared against it below.
VERSION_GREP='[0-9]+\.[0-9]+\.[0-9]+'   # first match in the file wins
CHANGELOG="docs/history/CHANGELOG.md"
TAG_PREFIX="v"           # tags are vX.Y.Z
# The mod manager shows ModInfo.json's Version to players, so it must
# agree with the tag -- otherwise a release ships under a name nobody
# can match against the changelog.
MODINFO="Mods/ModInfo.json"
# ------------------------------------------------------

fail=0
ok()   { echo "ok:   $1"; }
bad()  { echo "FAIL: $1"; fail=1; }
has()  { command -v "$1" >/dev/null 2>&1; }

if [ ! -f "$CHANGELOG" ]; then
    bad "changelog missing: $CHANGELOG"
    exit 1
fi

# Topmost changelog version heading.
top_cl=$(grep -m1 -Eo "^## ${TAG_PREFIX}[0-9]+\.[0-9]+\.[0-9]+" "$CHANGELOG" | sed "s/^## //")
if [ -z "$top_cl" ]; then
    bad "no '## ${TAG_PREFIX}X.Y.Z' heading found in $CHANGELOG"
    exit 1
fi
ok "changelog head = $top_cl"

# Duplicate changelog entries catch (copy-paste release mistakes).
dup=$(grep -E "^## ${TAG_PREFIX}[0-9]+\.[0-9]+\.[0-9]+" "$CHANGELOG" \
      | sed -E "s|^## (${TAG_PREFIX}[0-9]+\.[0-9]+\.[0-9]+).*|\1|" \
      | sort | uniq -d)
if [ -n "$dup" ]; then
    bad "duplicate changelog heading(s): $dup"
else
    ok "no duplicate changelog headings"
fi

# Version file, when the project keeps one.
top_vf=""
if [ -n "$VERSION_FILE" ]; then
    if [ ! -f "$VERSION_FILE" ]; then
        bad "VERSION_FILE '$VERSION_FILE' set in check_structure.sh but does not exist"
    else
        top_vf=$(grep -m1 -Eo "$VERSION_GREP" "$VERSION_FILE" || true)
        if [ -z "$top_vf" ]; then
            bad "no version matching /$VERSION_GREP/ in $VERSION_FILE"
        elif [ "$top_cl" != "${TAG_PREFIX}$top_vf" ]; then
            bad "version file says ${top_vf}, changelog says $top_cl (lockstep broken)"
        else
            ok "version file = ${top_vf} (matches changelog)"
        fi
    fi
fi

# ModInfo.json: the version players see in the mod manager.
if [ -n "$MODINFO" ]; then
    if [ ! -f "$MODINFO" ]; then
        bad "MODINFO '$MODINFO' set in check_structure.sh but does not exist"
    else
        mi_ver=$(grep -m1 -Eo '"Version"[[:space:]]*:[[:space:]]*"[0-9]+\.[0-9]+\.[0-9]+"' "$MODINFO" \
                 | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' || true)
        if [ -z "$mi_ver" ]; then
            bad "no \"Version\": \"X.Y.Z\" found in $MODINFO"
        elif [ -n "$top_vf" ] && [ "$mi_ver" != "$top_vf" ]; then
            bad "$MODINFO says ${mi_ver}, VERSION file says ${top_vf} (lockstep broken)"
        else
            ok "$MODINFO version = ${mi_ver} (matches VERSION file)"
        fi
    fi
fi

# Release mode: also require the newest git tag to agree.
if [ "${1:-}" = "--tag" ]; then
    if ! has git; then
        bad "--tag mode needs git, which was not found"
    elif ! git rev-parse --git-dir >/dev/null 2>&1; then
        bad "--tag mode must run inside a git repository"
    else
        tag=$(git describe --tags --match "${TAG_PREFIX}*" --abbrev=0 2>/dev/null || true)
        if [ -z "$tag" ]; then
            bad "no git tag matching '${TAG_PREFIX}X.Y.Z' found (tag your first version)"
        elif [ "$tag" != "$top_cl" ]; then
            bad "newest tag is ${tag}, changelog head is ${top_cl} (lockstep broken)"
        else
            ok "newest tag = ${tag} (matches changelog)"
        fi
    fi
fi

if [ "$fail" -ne 0 ]; then
    echo "check_structure: FAIL"
    exit 1
fi
echo "check_structure: ok"
exit 0
