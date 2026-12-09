#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "Running integration test for wire-tools.sh..."

FAKE_HOME="$(mktemp -d)"
FAKE_PROJ="$(mktemp -d)"
trap 'rm -rf "$FAKE_HOME" "$FAKE_PROJ"' EXIT

# Initialize a fake global ~/.agents
"$SCRIPT_DIR/init-global.sh" "$FAKE_HOME/.agents" >/dev/null

# Simulate a machine that ALREADY has Claude Code and Codex with custom configs & a custom skill
mkdir -p "$FAKE_HOME/.claude/skills/my-custom-skill" "$FAKE_HOME/.codex"
echo "# My existing Claude instructions" > "$FAKE_HOME/.claude/CLAUDE.md"
echo "# My existing custom skill" > "$FAKE_HOME/.claude/skills/my-custom-skill/SKILL.md"
echo "# My existing Codex instructions" > "$FAKE_HOME/.codex/AGENTS.md"

# 1. Dry-run must not modify files
"$SCRIPT_DIR/wire-tools.sh" --home "$FAKE_HOME" --dry-run >/dev/null
if grep -q "dotagents:start" "$FAKE_HOME/.claude/CLAUDE.md"; then
  echo "FAIL: --dry-run modified CLAUDE.md!" >&2
  exit 1
fi

# 2. Real global wire (and verify idempotency on second run)
"$SCRIPT_DIR/wire-tools.sh" --home "$FAKE_HOME" >/dev/null
"$SCRIPT_DIR/wire-tools.sh" --home "$FAKE_HOME" >/dev/null

# Existing user content must be preserved and block inserted exactly once
if ! grep -q "My existing Claude instructions" "$FAKE_HOME/.claude/CLAUDE.md"; then
  echo "FAIL: existing Claude instructions were lost!" >&2
  exit 1
fi
count="$(grep -c "dotagents:start" "$FAKE_HOME/.claude/CLAUDE.md")"
if [[ "$count" != "1" ]]; then
  echo "FAIL: expected 1 dotagents block in CLAUDE.md, found $count!" >&2
  exit 1
fi

# Custom skill preserved; dotagents skills symlinked; uninstalled Gemini dir NOT created
if ! grep -q "My existing custom skill" "$FAKE_HOME/.claude/skills/my-custom-skill/SKILL.md"; then
  echo "FAIL: existing user skill was overwritten!" >&2
  exit 1
fi
if [[ ! -L "$FAKE_HOME/.claude/skills/code-review" ]]; then
  echo "FAIL: dotagents skill 'code-review' was not symlinked!" >&2
  exit 1
fi
if [[ -d "$FAKE_HOME/.gemini" ]]; then
  echo "FAIL: wire-tools created ~/.gemini even though Gemini was not installed!" >&2
  exit 1
fi

# 3. Uninstall removes only dotagents block and symlinks, preserving user files
"$SCRIPT_DIR/wire-tools.sh" --home "$FAKE_HOME" --uninstall >/dev/null
if grep -q "dotagents:start" "$FAKE_HOME/.claude/CLAUDE.md"; then
  echo "FAIL: --uninstall did not remove dotagents block!" >&2
  exit 1
fi
if ! grep -q "My existing Claude instructions" "$FAKE_HOME/.claude/CLAUDE.md"; then
  echo "FAIL: --uninstall damaged user content in CLAUDE.md!" >&2
  exit 1
fi
if [[ -L "$FAKE_HOME/.claude/skills/code-review" ]]; then
  echo "FAIL: --uninstall did not remove symlinked skill!" >&2
  exit 1
fi
if [[ ! -f "$FAKE_HOME/.claude/skills/my-custom-skill/SKILL.md" ]]; then
  echo "FAIL: --uninstall deleted user's custom skill!" >&2
  exit 1
fi

# 4. Project mode with Cursor + CLAUDE.md
mkdir -p "$FAKE_PROJ/.cursor"
echo "# Project Claude notes" > "$FAKE_PROJ/CLAUDE.md"
"$SCRIPT_DIR/wire-tools.sh" --project "$FAKE_PROJ" >/dev/null
if [[ ! -f "$FAKE_PROJ/.cursor/rules/dotagents.mdc" ]]; then
  echo "FAIL: missing .cursor/rules/dotagents.mdc!" >&2
  exit 1
fi
if ! grep -q "Project Claude notes" "$FAKE_PROJ/CLAUDE.md" || ! grep -q "dotagents:start" "$FAKE_PROJ/CLAUDE.md"; then
  echo "FAIL: project CLAUDE.md wiring failed!" >&2
  exit 1
fi

echo "test_wire_tools: ok"
