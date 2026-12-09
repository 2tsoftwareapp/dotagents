#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  wire-tools.sh [--dry-run] [--uninstall] [--home <dir>] [--agents-dir <dir>] [--tools <list>]
  wire-tools.sh --project <repo-dir> [--dry-run] [--uninstall]

Safely wire installed AI coding tools (Claude Code, Codex, Gemini/Antigravity, Cursor)
to the dotagents source of truth WITHOUT overwriting existing user instructions or skills.

How it stays safe:
  - Only touches tools already present on the machine (unless --tools is passed explicitly).
  - Appends an idempotent marked block (<!-- dotagents:start --> ... <!-- dotagents:end -->)
    instead of replacing existing CLAUDE.md / AGENTS.md / GEMINI.md files.
  - Symlinks individual missing skills into tool skill directories; never clobbers existing skills.
  - Supports --dry-run to preview and --uninstall to remove only dotagents-managed blocks/links.

Options:
  --dry-run             Preview actions without modifying any files
  --uninstall           Remove dotagents-managed blocks and symlinks cleanly
  --home <dir>          Override $HOME (useful for testing)
  --agents-dir <dir>    Override global dotagents dir (default: <home>/.agents)
  --tools <csv>         Explicit comma-separated tools to wire (claude,codex,gemini)
  --project <repo-dir>  Wire project-level adapters (.cursor/rules/dotagents.mdc, CLAUDE.md)
  -h, --help            Show this help message
USAGE
}

dry_run=false
uninstall=false
home_dir="${HOME:-}"
agents_dir=""
explicit_tools=""
project_dir=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      dry_run=true
      shift
      ;;
    --uninstall)
      uninstall=true
      shift
      ;;
    --home)
      home_dir="$2"
      shift 2
      ;;
    --agents-dir)
      agents_dir="$2"
      shift 2
      ;;
    --tools)
      explicit_tools="$2"
      shift 2
      ;;
    --project)
      project_dir="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

START_MARKER="<!-- dotagents:start -->"
END_MARKER="<!-- dotagents:end -->"

upsert_marked_block() {
  local target_file="$1"
  local block_body="$2"

  if [[ "$dry_run" == true ]]; then
    if [[ -f "$target_file" ]] && grep -qF "$START_MARKER" "$target_file"; then
      echo "  [dry-run] Would refresh dotagents block in: $target_file"
    else
      echo "  [dry-run] Would append dotagents block to: $target_file"
    fi
    return 0
  fi

  mkdir -p "$(dirname "$target_file")"
  python3 - "$target_file" "$START_MARKER" "$END_MARKER" "$block_body" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
start_m, end_m, body = sys.argv[2], sys.argv[3], sys.argv[4]
block = f"{start_m}\n{body.rstrip()}\n{end_m}\n"

existing = path.read_text(encoding="utf-8") if path.is_file() else ""
if start_m in existing and end_m in existing:
    pre, rest = existing.split(start_m, 1)
    _, post = rest.split(end_m, 1)
    post = post.lstrip("\n")
    updated = pre.rstrip("\n")
    if updated:
        updated += "\n\n"
    updated += block
    if post:
        updated += "\n" + post
else:
    updated = existing.rstrip("\n")
    if updated:
        updated += "\n\n"
    updated += block

path.write_text(updated, encoding="utf-8")
PY
  echo "  + Wired instructions: $target_file"
}

remove_marked_block() {
  local target_file="$1"
  [[ ! -f "$target_file" ]] && return 0
  if ! grep -qF "$START_MARKER" "$target_file"; then
    return 0
  fi

  if [[ "$dry_run" == true ]]; then
    echo "  [dry-run] Would remove dotagents block from: $target_file"
    return 0
  fi

  python3 - "$target_file" "$START_MARKER" "$END_MARKER" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
start_m, end_m = sys.argv[2], sys.argv[3]
text = path.read_text(encoding="utf-8")
if start_m in text and end_m in text:
    pre, rest = text.split(start_m, 1)
    _, post = rest.split(end_m, 1)
    cleaned = (pre.rstrip("\n") + "\n\n" + post.lstrip("\n")).strip()
    path.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
PY
  echo "  - Removed dotagents block: $target_file"
}

link_missing_skills() {
  local src_skills="$1"
  local dest_skills="$2"
  [[ ! -d "$src_skills" ]] && return 0

  if [[ "$uninstall" == true ]]; then
    [[ ! -d "$dest_skills" ]] && return 0
    for entry in "$dest_skills"/*; do
      [[ ! -L "$entry" ]] && continue
      local target
      target="$(readlink "$entry")"
      if [[ "$target" == "$src_skills/"* ]]; then
        if [[ "$dry_run" == true ]]; then
          echo "  [dry-run] Would unlink skill: $entry"
        else
          rm "$entry"
          echo "  - Unlinked skill: $entry"
        fi
      fi
    done
    return 0
  fi

  if [[ "$dry_run" != true ]]; then
    mkdir -p "$dest_skills"
  fi
  for skill_dir in "$src_skills"/*; do
    [[ ! -d "$skill_dir" ]] && continue
    local name
    name="$(basename "$skill_dir")"
    [[ "$name" == .* ]] && continue
    [[ ! -f "$skill_dir/SKILL.md" ]] && continue
    local dest="$dest_skills/$name"
    if [[ -e "$dest" || -L "$dest" ]]; then
      echo "  - Kept existing skill: $dest"
    else
      if [[ "$dry_run" == true ]]; then
        echo "  [dry-run] Would symlink skill: $dest -> $skill_dir"
      else
        ln -s "$skill_dir" "$dest"
        echo "  + Linked skill: $name"
      fi
    fi
  done
}

# --- Project mode ---
if [[ -n "$project_dir" ]]; then
  if [[ ! -d "$project_dir" ]]; then
    echo "Error: project directory does not exist: $project_dir" >&2
    exit 1
  fi
  PROJ="$(cd "$project_dir" && pwd)"
  echo "=== dotagents project tool wiring: $PROJ ==="

  proj_block="Follow repository instructions in \`AGENTS.md\` and \`.agents/AGENTS.md\` (canonical workflow, rules, skills, and memory)."

  # Cursor project adapter (.cursor/rules/dotagents.mdc) if .cursor exists
  if [[ -d "$PROJ/.cursor" ]]; then
    mdc_file="$PROJ/.cursor/rules/dotagents.mdc"
    if [[ "$uninstall" == true ]]; then
      if [[ -f "$mdc_file" ]]; then
        if [[ "$dry_run" == true ]]; then
          echo "  [dry-run] Would remove: $mdc_file"
        else
          rm "$mdc_file"
          echo "  - Removed: $mdc_file"
        fi
      fi
    else
      mdc_content="---
description: Load canonical dotagents workflow and project rules
alwaysApply: true
---
${proj_block}"
      upsert_marked_block "$mdc_file" "$mdc_content"
    fi
  else
    echo "  . Cursor (.cursor/): skipped (not present in project)"
  fi

  # Project CLAUDE.md adapter if CLAUDE.md exists
  if [[ -f "$PROJ/CLAUDE.md" ]]; then
    if [[ "$uninstall" == true ]]; then
      remove_marked_block "$PROJ/CLAUDE.md"
    else
      upsert_marked_block "$PROJ/CLAUDE.md" "$proj_block"
    fi
  else
    echo "  . Project CLAUDE.md: skipped (not present in project)"
  fi

  echo "==> Project wiring complete."
  exit 0
fi

# --- Global mode ---
if [[ -z "$home_dir" ]]; then
  echo "Error: HOME is not set; pass --home <dir>." >&2
  exit 1
fi
HOME_ABS="$(cd "$home_dir" && pwd)"
AGENTS_ABS="${agents_dir:-$HOME_ABS/.agents}"
if [[ ! -d "$AGENTS_ABS" ]]; then
  echo "Error: global dotagents directory not found: $AGENTS_ABS" >&2
  echo "  Fix: run init-global.sh first." >&2
  exit 1
fi
AGENTS_ABS="$(cd "$AGENTS_ABS" && pwd)"

echo "=== dotagents global tool wiring ==="
echo "Source of truth: $AGENTS_ABS"

global_block="Follow global engineering workflow and standards in \`$AGENTS_ABS/AGENTS.md\` (rules in \`$AGENTS_ABS/rules/\`, task skills in \`$AGENTS_ABS/skills/README.md\`)."

should_wire_tool() {
  local tool_name="$1"
  local detect_dir="$2"
  if [[ -n "$explicit_tools" ]]; then
    [[ ",$explicit_tools," == *",$tool_name,"* ]]
    return $?
  fi
  [[ -d "$detect_dir" ]]
}

# 1. Claude Code (~/.claude)
if should_wire_tool "claude" "$HOME_ABS/.claude"; then
  echo "[Claude Code]"
  if [[ "$uninstall" == true ]]; then
    remove_marked_block "$HOME_ABS/.claude/CLAUDE.md"
  else
    upsert_marked_block "$HOME_ABS/.claude/CLAUDE.md" "$global_block"
  fi
  link_missing_skills "$AGENTS_ABS/skills" "$HOME_ABS/.claude/skills"
else
  echo "[Claude Code] skipped ($HOME_ABS/.claude not found)"
fi

# 2. Codex CLI (~/.codex)
if should_wire_tool "codex" "$HOME_ABS/.codex"; then
  echo "[Codex]"
  if [[ "$uninstall" == true ]]; then
    remove_marked_block "$HOME_ABS/.codex/AGENTS.md"
  else
    upsert_marked_block "$HOME_ABS/.codex/AGENTS.md" "$global_block"
  fi
else
  echo "[Codex] skipped ($HOME_ABS/.codex not found)"
fi

# 3. Gemini / Antigravity (~/.gemini)
if should_wire_tool "gemini" "$HOME_ABS/.gemini"; then
  echo "[Gemini / Antigravity]"
  if [[ "$uninstall" == true ]]; then
    remove_marked_block "$HOME_ABS/.gemini/GEMINI.md"
  else
    upsert_marked_block "$HOME_ABS/.gemini/GEMINI.md" "$global_block"
  fi
else
  echo "[Gemini / Antigravity] skipped ($HOME_ABS/.gemini not found)"
fi

echo "==> Global tool wiring complete."
