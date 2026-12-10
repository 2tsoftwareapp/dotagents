#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  init-project.sh [--force | --upgrade] [--create] [--detect] <target-project-dir>

Initialize or upgrade the .agents/ structure and AGENTS.md for a repository from dotagents.
The target directory must already exist; pass --create (-c) to create it when missing.

Modes & options:
  (default)       Safe install: does NOT overwrite existing files.
  --upgrade, -u   Refresh framework files (.agents/scripts, skills, template, tools, core rules)
                  while preserving user files (root AGENTS.md, .agents/rules/project.md,
                  .agents/guardrails.json, .agents/memory/*).
  --force, -f     Overwrite every copied file.
  --create, -c    Create the target directory if it does not exist.
  --detect, -d    Auto-detect repository stack and pre-fill TODO sections in .agents/rules/project.md.

Examples:
  ./init-project.sh ~/tx/GitHub/my-new-app
  ./init-project.sh --detect ~/tx/GitHub/my-existing-app
  ./init-project.sh --upgrade ~/tx/GitHub/my-existing-app
  ./init-project.sh --create ~/tx/GitHub/my-new-app
  ./init-project.sh --force ~/tx/GitHub/my-new-app
USAGE
}

force=false
upgrade=false
create=false
detect=false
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
    --create|-c)
      create=true
      shift
      ;;
    --detect|-d)
      detect=true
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
  usage >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Ensure target directory exists first so cd/pwd resolves absolute path cleanly
if [[ ! -d "$target_arg" ]]; then
  if [[ "$create" == true ]]; then
    mkdir -p "$target_arg"
  else
    echo "Error: target directory does not exist: $target_arg" >&2
    echo "Create it first, or pass --create to let this script create it." >&2
    exit 1
  fi
fi
TARGET="$(cd "$target_arg" && pwd)"


is_upgrade_protected() {
  local rel="$1"
  case "$rel" in
    AGENTS.md|.agents/rules/project.md|.agents/guardrails.json|.agents/memory/*)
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

# 1. Root AGENTS.md
copy_file_safe "$ROOT_DIR/AGENTS.md" "$TARGET/AGENTS.md" "AGENTS.md"

# 2. .agents/AGENTS.md
if [[ -f "$ROOT_DIR/.agents/AGENTS.md" ]]; then
  copy_file_safe "$ROOT_DIR/.agents/AGENTS.md" "$TARGET/.agents/AGENTS.md" ".agents/AGENTS.md"
fi

# 3. All files under .agents/ (skip __pycache__, *.pyc, .DS_Store, temp artifacts)
cd "$ROOT_DIR"
find .agents -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name '.DS_Store' | while IFS= read -r rel_file; do
  [[ "$rel_file" == ".agents/AGENTS.md" ]] && continue
  copy_file_safe "$ROOT_DIR/$rel_file" "$TARGET/$rel_file" "$rel_file"
done

# Ensure scripts are executable
chmod +x "$TARGET/.agents/scripts/"*.sh "$TARGET/.agents/scripts/"*.py 2>/dev/null || true

# Optional stack auto-detection to pre-fill project.md TODOs
if [[ "$detect" == true ]] && [[ -f "$TARGET/.agents/scripts/detect-stack.py" ]]; then
  echo
  echo "==> Detecting repository stack..."
  python3 "$TARGET/.agents/scripts/detect-stack.py" "$TARGET" --write
fi

echo "==> Initialized successfully!"
echo "Next steps:"
echo "  1. Review $TARGET/.agents/rules/project.md (or run: python3 $TARGET/.agents/scripts/detect-stack.py $TARGET --write)."
echo "  2. Optional: copy $TARGET/.agents/template/guardrails.json to $TARGET/.agents/guardrails.json."
echo "  3. Run: $TARGET/.agents/scripts/doctor.sh to check integrity."
