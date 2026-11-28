#!/bin/bash
# Sync Mods/ to Terra Invicta's enabled mod directory.
# Usage:
#   ./sync_mods.sh           # sync files
#   ./sync_mods.sh --dry-run # show what would be synced without making changes
#
# Paths derive from this script's own location, not from $HOME: a hardcoded
# "$HOME/src/games/terra-invicta" is the bug class that broke ai/runner.py
# (notes row 13) -- it silently resolves somewhere else the moment the repo
# moves or a worktree is used. SYNC_SRC / SYNC_DEST override either side,
# which is what the harness uses to exercise a real sync without touching
# the game installation.

set -u

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

MODS_DIR="${SYNC_SRC:-$SCRIPT_DIR/Mods}"
DEST_DIR="${SYNC_DEST:-$HOME/.local/share/Steam/steamapps/common/Terra Invicta/Mods/Enabled/LongWar}"

# Never touch files that exist only in the installed copy. `--delete`
# would otherwise remove Steam Workshop metadata and the game's own
# ItemData.txt on every sync (notes row 22). One list, used by both the
# dry-run and the real sync, so they cannot drift.
EXCLUDES=(--exclude='*.bak*' --exclude='WorkshopItemInfo.xml' --exclude='ItemData.txt')

if [[ ! -d "$MODS_DIR" ]]; then
  echo "ERROR: Mods directory not found: $MODS_DIR" >&2
  exit 1
fi

if [[ ! -d "$DEST_DIR" ]]; then
  echo "Creating destination directory: $DEST_DIR"
  mkdir -p "$DEST_DIR"
fi

# The backup/ directory is gitignored, so nothing else will ever notice a file
# left in there. Warn (never block): a stray snapshot is housekeeping debt, not
# a reason to refuse a sync. See backup/README.md.
if [[ -f "$SCRIPT_DIR/scripts/tools/backup_audit.py" ]]; then
  python3 "$SCRIPT_DIR/scripts/tools/backup_audit.py" --quiet || true
fi

if [[ "${1:-}" == "--dry-run" ]]; then
  echo "Dry run - would sync:"
  echo "  $MODS_DIR/  ->  $DEST_DIR"
  echo
  rsync --dry-run -a --delete -v "${EXCLUDES[@]}" "$MODS_DIR/" "$DEST_DIR"
  echo
  echo "Run without --dry-run to apply."
else
  echo "Syncing:"
  echo "  $MODS_DIR/  ->  $DEST_DIR"
  echo
  rsync -a --delete "${EXCLUDES[@]}" "$MODS_DIR/" "$DEST_DIR"
  echo "Done."
fi
