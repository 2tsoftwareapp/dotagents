#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  init-global.sh [--force | --upgrade] [target-dir]

Initialize or upgrade the global dotagents structure (Global Framework) for the user.
Installs into: ~/.agents by default (or the given target directory).

Modes:
  (default)       Safe install: does NOT overwrite any existing files.
  --upgrade, -u   Refresh framework files (scripts, skills, template, core rules, AGENTS.md)
                  while preserving user data (memory/, outputs/, guardrails.json, custom files).
  --force, -f     Overwrite every copied file.

Examples:
  ./init-global.sh
  ./init-global.sh --upgrade
  ./init-global.sh --force
  ./init-global.sh /path/to/custom-global-agents
USAGE
}

force=false
upgrade=false
target_arg=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --force|-f)
      force=true
      shift
      ;;
    --upgrade|-u)
      upgrade=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      if [[ -z "$target_arg" ]]; then
        target_arg="$1"
      else
        echo "Error: too many positional arguments: $1" >&2
        usage >&2
        exit 1
      fi
      shift
      ;;
  esac
done

if [[ -z "$target_arg" ]]; then
  target_arg="${HOME:?HOME is not set; pass an explicit target directory}/.agents"
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

mkdir -p "$target_arg"
TARGET="$(cd "$target_arg" && pwd)"

is_upgrade_protected() {
  local rel="$1"
  case "$rel" in
    memory/*|outputs/*|guardrails.json)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

copy_file_safe() {
  local src="$1"
  local dest="$2"
  local rel="$3"

  mkdir -p "$(dirname "$dest")"
  # A skill symlinked from the target back into this repo resolves to the same file;
  # cp would fail and, under set -e, abort the rest of the install.
  if [[ "$src" -ef "$dest" ]]; then
    echo "  = Same file (symlinked): $rel"
    return 0
  fi
  if [[ -f "$dest" ]]; then
    if [[ "$force" == true ]]; then
      cp "$src" "$dest"
      echo "  + Overwritten: $rel"
    elif [[ "$upgrade" == true ]] && ! is_upgrade_protected "$rel"; then
      cp "$src" "$dest"
      echo "  ^ Upgraded: $rel"
    else
      echo "  - Kept (already exists): $rel"
    fi
  else
    cp "$src" "$dest"
    echo "  + Copied: $rel"
  fi
}

# 1. Global AGENTS.md (taken from .agents/AGENTS.md - the standard dotagents workflow)
if [[ -f "$ROOT_DIR/.agents/AGENTS.md" ]]; then
  copy_file_safe "$ROOT_DIR/.agents/AGENTS.md" "$TARGET/AGENTS.md" "AGENTS.md"
fi

# 2. All files under .agents/ (skip AGENTS.md, project.md, and cache)
cd "$ROOT_DIR/.agents"
find . -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name '.DS_Store' | while IFS= read -r rel_file; do
  rel_file="${rel_file#./}"
  [[ "$rel_file" == "AGENTS.md" ]] && continue
  [[ "$rel_file" == "rules/project.md" ]] && continue
  copy_file_safe "$ROOT_DIR/.agents/$rel_file" "$TARGET/$rel_file" "$rel_file"
done

# Ensure scripts are executable
chmod +x "$TARGET/scripts/"*.sh "$TARGET/scripts/"*.py 2>/dev/null || true

# Standard out-of-tree storage: <project>/ subdirectories are created on demand
mkdir -p "$TARGET/outputs"

echo "==> Global dotagents initialized successfully at: $TARGET"
echo "Next steps:"
echo "  1. Wire installed coding tools safely: $TARGET/scripts/wire-tools.sh --dry-run (then re-run without --dry-run)."
echo "  2. Run: $TARGET/scripts/doctor.sh to check integrity."
