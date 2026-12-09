#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

registered_only=false
target=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --registered-only)
      registered_only=true
      shift
      ;;
    *)
      target="$1"
      shift
      ;;
  esac
done

if [[ -n "$target" ]]; then
  if [[ -d "$target/.agents" ]]; then
    AGENTS_DIR="$(cd "$target/.agents" && pwd)"
  elif [[ -d "$target" ]]; then
    AGENTS_DIR="$(cd "$target" && pwd)"
  else
    echo "Error: target directory does not exist: $target" >&2
    exit 1
  fi
else
  if [[ -d "$SCRIPT_DIR/../rules" && -d "$SCRIPT_DIR/../skills" ]]; then
    AGENTS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
  elif [[ -d "$ROOT_DIR/.agents" ]]; then
    AGENTS_DIR="$(cd "$ROOT_DIR/.agents" && pwd)"
  else
    AGENTS_DIR="$ROOT_DIR"
  fi
fi

# In a shared global ~/.agents directory, third-party skills often coexist alongside
# dotagents core skills; scope strict skill-contract checks to registered skills automatically.
if [[ -n "${HOME:-}" && "$AGENTS_DIR" == "$(cd "$HOME" && pwd)/.agents" ]]; then
  registered_only=true
fi

skill_scope_args=()
if [[ "$registered_only" == true ]]; then
  skill_scope_args=(--registered-only)
fi

echo "=== dotagents framework health check ==="
echo "Framework directory: $AGENTS_DIR"
echo

failures=0

# 0. Environment preflight (python3 >= 3.9, git, optional rg)
echo "[0/7] Environment preflight:"
if command -v python3 >/dev/null 2>&1 && python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)"; then
  py_ver="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
  echo "  ✓ python3 ($py_ver >= 3.9)"
else
  echo "  ✗ python3 >= 3.9 is required"
  failures=$((failures + 1))
fi
if command -v git >/dev/null 2>&1; then
  echo "  ✓ git"
else
  echo "  ✗ git is required"
  failures=$((failures + 1))
fi
if command -v rg >/dev/null 2>&1; then
  echo "  ✓ rg (ripgrep — fast memory search)"
else
  echo "  ! rg not installed (optional: search-memory.sh will fall back to Python)"
fi
echo

# 1. Check the core directory structure
echo "[1/7] Checking core directories:"
required_dirs=("rules" "skills" "scripts" "template" "memory")
for d in "${required_dirs[@]}"; do
  if [[ -d "$AGENTS_DIR/$d" ]]; then
    echo "  ✓ $d"
  else
    echo "  ✗ Missing directory $d"
    failures=$((failures + 1))
  fi
done

# 2. Check script executable permissions
echo
echo "[2/7] Checking script executable permissions:"
for s in "$AGENTS_DIR/scripts"/*.sh "$AGENTS_DIR/scripts"/*.py; do
  [[ ! -f "$s" ]] && continue
  fname="$(basename "$s")"
  if [[ -x "$s" ]]; then
    echo "  ✓ $fname (executable)"
  else
    echo "  ✗ $fname (missing chmod +x)"
    failures=$((failures + 1))
  fi
done

# 3. Run validate-skills.sh and check-skill-collisions.py
echo
echo "[3/7] Checking skill validity & trigger collisions:"
if "$AGENTS_DIR/scripts/validate-skills.sh" ${skill_scope_args[@]+"${skill_scope_args[@]}"} "$AGENTS_DIR/skills" && \
   python3 "$AGENTS_DIR/scripts/check-skill-collisions.py" ${skill_scope_args[@]+"${skill_scope_args[@]}"} "$AGENTS_DIR/skills"; then
  echo "  ✓ All skills pass format validation and have 0 trigger collisions"
else
  echo "  ✗ Skill format or trigger collision error"
  failures=$((failures + 1))
fi

# 4. Run validate-framework.py (catalog sync, skill budget, script syntax, root hygiene)
echo
echo "[4/7] Checking framework invariants & script syntax:"
if python3 "$AGENTS_DIR/scripts/validate-framework.py" ${skill_scope_args[@]+"${skill_scope_args[@]}"} "$AGENTS_DIR"; then
  echo "  ✓ Framework invariants and script syntax passed"
else
  echo "  ✗ Framework invariant check failed"
  failures=$((failures + 1))
fi

# 5. Run validate-memory.py
echo
echo "[5/7] Checking memory schema validity:"
if python3 "$AGENTS_DIR/scripts/validate-memory.py" "$AGENTS_DIR/memory/entries"; then
  echo "  ✓ All memory entries have the 15 frontmatter fields and valid enums"
else
  echo "  ✗ Memory entry format error"
  failures=$((failures + 1))
fi

# 6. Run project guardrails (if .agents/guardrails.json is configured)
echo
echo "[6/7] Checking project guardrails:"
PROJECT_ROOT="$(cd "$AGENTS_DIR/.." && pwd)"
if python3 "$AGENTS_DIR/scripts/check-guardrails.py" "$PROJECT_ROOT" --config "$AGENTS_DIR/guardrails.json"; then
  echo "  ✓ Project guardrails passed"
else
  echo "  ✗ Project guardrail violation"
  failures=$((failures + 1))
fi

# 7. Run unit tests
echo
echo "[7/7] Running unit tests:"
if python3 "$AGENTS_DIR/scripts/test-validate-memory.py" && \
   python3 "$AGENTS_DIR/scripts/test-search-memory.py" && \
   python3 "$AGENTS_DIR/scripts/test-validate-framework.py" && \
   python3 "$AGENTS_DIR/scripts/test-guardrails.py" && \
   python3 "$AGENTS_DIR/scripts/test-skill-collisions.py" && \
   python3 "$AGENTS_DIR/scripts/test-check-diff-invariants.py" && \
   python3 "$AGENTS_DIR/scripts/test-detect-stack.py" && \
   python3 "$AGENTS_DIR/scripts/test-skill-distiller.py" >/dev/null; then
  echo "  ✓ Unit tests passing (validate-memory, search-memory, validate-framework, guardrails, skill-collisions, diff-invariants, detect-stack, skill-distiller)"
else
  echo "  ✗ Unit tests failed"
  failures=$((failures + 1))
fi

echo
if (( failures == 0 )); then
  echo "===> RESULT: ALL CHECKS PASSED! (0 errors) <==="
  exit 0
else
  echo "===> RESULT: Found $failures error(s) to fix! <==="
  exit 1
fi
