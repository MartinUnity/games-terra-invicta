#!/usr/bin/env bash
# backup_data.sh -- snapshot scaffold for live/stateful data.
#
# Ritual (the constitution references this): BEFORE any destructive
# change (schema migration that discards data, a reset, a wipe), run
# `--archive <label>`. Versioned snapshots (`snapshot` mode) rotate;
# archives NEVER rotate -- they are the long-term copy that survives
# the wipe.
#
#   tools/backup_data.sh snapshot            rotate-kept copy (KEEP newest)
#   tools/backup_data.sh --archive LABEL     never-pruned copy (wipes)
#   tools/backup_data.sh --check           verify newest backups parse
#   tools/backup_data.sh --list             list snapshots + archives
#
# Fill in DATA_FILES below during bootstrap. Projects with no stateful
# data can delete this file (and its rows from AGENTS.md/README.md).
#
# Exit codes: 0 ok, 1 bad usage/state, 2 backup failed,
# 3 refused sanity check (see --force).

set -u

# ---------- config (fill in during bootstrap) ----------
DATA_FILES=( )            # live data to snapshot, e.g. ( "WTF/Account/.../SavedVars.lua" )
BACKUP_DIR="backups/data"  # MUST be gitignored -- it can carry private data
ARCHIVE_DIR="backups/archive"
KEEP=20                    # newest snapshots kept in rotation
# ------------------------------------------------------

# WATCHES: keep a small set of KNOWN data anomalies (duplicate rows,
# impossible values) with per-watch baselines here, or -- better --
# add them in an external per-project script that this one calls.
# A count ABOVE its accepted baseline exits 3 with the offending rows
# printed: that is a tripwire, not a failure -- investigate before
# tagging, then re-run with --no-watch. When an anomaly is FIXED, lower
# its baseline in the same commit. Adding data sanity checks here is
# what makes snapshots trustworthy enough to restore from.

MODE="snapshot"; LABEL=""; FORCE=0; WATCH=1
for arg in "$@"; do
    case "$arg" in
        snapshot) MODE="snapshot" ;;
        --archive) MODE="archive" ;;
        --check) MODE="check" ;;
        --list) MODE="list" ;;
        --force) FORCE=1 ;;
        --no-watch) WATCH=0 ;;
        -*) echo "backup_data: unknown option '$arg'"; exit 1 ;;
        *) if [ "$MODE" = "archive" ]; then LABEL="$arg"; else
               echo "backup_data: '$arg' only valid right after --archive"; exit 1; fi ;;
    esac
done

# sanity_check <file> -- project-specific: parse the copy, require key
# markers, refuse a copy that is empty or absurdly smaller than the
# previous backup unless --force.
sanity_check() {
    # sanity_check <copy> <its own dir> -- compares against the newest
    # PREVIOUS snapshot of the same file, never the copy itself.
    # Returns 2 = bad copy, 3 = suspicious shrink (tripwire, --force overrides).
    local f="$1" me="$2" prev p c
    if [ ! -s "$f" ]; then
        echo "backup_data: refusal: copy is empty: $f"
        return 2
    fi
    prev=$(find "$BACKUP_DIR" -name "$(basename "$f")" ! -path "$me/*" \
           -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)
    if [ -n "$prev" ]; then
        # refuse a copy < 10% of the previous backup of the same file
        p=$(wc -c <"$prev"); c=$(wc -c <"$f")
        if [ "$c" -lt $((p / 10)) ]; then
            echo "backup_data: refusal: $f is ${c} bytes, previous was ${p} (<10%)"
            return 3
        fi
    fi
    return 0
}

mkdir -p "$BACKUP_DIR" "$ARCHIVE_DIR"

case "$MODE" in
list)
    echo "== snapshots (newest first, rotation keeps $KEEP) =="
    ls -t "$BACKUP_DIR" 2>/dev/null || true
    echo "== archives (never pruned) =="
    ls -t "$ARCHIVE_DIR" 2>/dev/null || true
    ;;
check)
    for f in "$BACKUP_DIR"/*/*; do
        [ -f "$f" ] || continue
        if [ ! -s "$f" ]; then echo "backup_data: SUSPECT empty: $f"; fi
    done
    echo "backup_data: check done"
    ;;
archive)
    if [ -z "$LABEL" ]; then
        echo "backup_data: --archive needs a label: --archive <label>"; exit 1
    fi
    dest="$ARCHIVE_DIR/${LABEL}-$(date +%Y%m%d-%H%M%S)"
    if [ -e "$dest" ]; then dest="$dest-$RANDOM"; fi
    mkdir -p "$dest" || exit 2
    for src in "${DATA_FILES[@]}"; do
        [ -f "$src" ] || { echo "backup_data: missing data file: $src"; exit 2; }
        cp -p "$src" "$dest/" || exit 2
    done
    echo "backup_data: archived to $dest (never pruned)"
    ;;
snapshot)
    if [ ${#DATA_FILES[@]} -eq 0 ]; then
        echo "backup_data: DATA_FILES is empty -- fill in the config block"; exit 1
    fi
    ver=$(tools/check_structure.sh >/dev/null 2>&1 && \
          grep -m1 -Eo 'v?[0-9]+\.[0-9]+\.[0-9]+' docs/history/CHANGELOG.md || echo "unversioned")
    dest="$BACKUP_DIR/$(date +%Y%m%d-%H%M%S)-${ver}"
    if [ -e "$dest" ]; then dest="$dest-$RANDOM"; fi
    mkdir -p "$dest" || exit 2
    for src in "${DATA_FILES[@]}"; do
        [ -f "$src" ] || { echo "backup_data: missing data file: $src"; exit 2; }
        cp -p "$src" "$dest/" || exit 2
        msg=$(sanity_check "$dest/$(basename "$src")" "$dest")
        rc=$?
        if [ "$rc" -ne 0 ]; then
            echo "$msg"
            if [ "$rc" -eq 3 ] && [ $FORCE -eq 1 ]; then
                echo "backup_data: --force overriding refusal"
                continue
            fi
            echo "backup_data: snapshot already written; investigate before tagging, then --force"
            exit "$rc"
        fi
    done
    # rotate: keep newest KEEP snapshot dirs
    ls -dt "$BACKUP_DIR"/*/ 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -rf
    echo "backup_data: snapshot at $dest"
    ;;
esac
exit 0
