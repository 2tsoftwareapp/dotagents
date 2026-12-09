#!/usr/bin/env bash
set -euo pipefail

# Skill format contract. Single source of truth for every tool that checks skills.
# Documented in .agents/skills/README.md; promote-skill.py calls this script instead
# of duplicating the rules.
#
# A process section may carry a domain prefix ("## Handoff process",
# "## Search-first process"), so it is matched by suffix rather than an exact heading.
REQUIRED_EXACT=("## When to use" "## When not to use" "## Rules" "## Completion criteria")
PROCESS_PATTERN='^## .*[Pp]rocess[[:space:]]*$'

registered_only=false
pos_args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --registered-only)
      registered_only=true
      shift
      ;;
    *)
      pos_args+=("$1")
      shift
      ;;
  esac
done

skills_dir="${pos_args[0]:-.agents/skills}"
name_filter="${pos_args[1]:-}"

if [[ ! -d "$skills_dir" ]]; then
  echo "Error: skills directory not found: $skills_dir" >&2
  exit 1
fi

registered_list=""
if [[ "$registered_only" == true && -f "$skills_dir/README.md" ]]; then
  registered_list="$(python3 - "$skills_dir/README.md" <<'PY'
import re, sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8")
names = set(re.findall(r"`([a-z0-9][a-z0-9-]*)/SKILL\.md`", text))
for line in text.splitlines():
    if line.strip().startswith("|"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2:
            m = re.fullmatch(r"`([a-z0-9][a-z0-9-]*)`", cells[1])
            if m:
                names.add(m.group(1))
print("\n".join(sorted(names)))
PY
)"
fi

errors=0
count=0
skipped_third_party=0
matched_filter=0

while IFS= read -r -d '' file; do
  [[ "$(basename "$file")" == "README.md" ]] && continue
  dir="$(basename "$(dirname "$file")")"
  if [[ -n "$name_filter" && "$dir" != "$name_filter" ]]; then
    continue
  fi
  if [[ "$registered_only" == true && -n "$registered_list" ]]; then
    if ! printf '%s\n' "$registered_list" | grep -qxF "$dir"; then
      skipped_third_party=$((skipped_third_party + 1))
      continue
    fi
  fi
  matched_filter=1
  count=$((count + 1))

  first_line="$(head -n 1 "$file")"
  if [[ "$first_line" != "---" ]]; then
    echo "FAIL $file: missing YAML frontmatter opening with ---"
    errors=$((errors + 1)); continue
  fi

  name="$(awk 'NR>1 && $0=="---" {exit} NR>1 && /^name:/ {sub(/^name:[[:space:]]*/, ""); print; exit}' "$file")"
  description="$(awk 'NR>1 && $0=="---" {exit} NR>1 && /^description:/ {sub(/^description:[[:space:]]*/, ""); print; exit}' "$file")"

  if [[ -z "$name" || "$name" != "$dir" ]]; then
    echo "FAIL $file: name='$name' must match directory name '$dir'"
    errors=$((errors + 1))
  fi
  if [[ -z "$description" ]]; then
    echo "FAIL $file: missing description"
    errors=$((errors + 1))
  fi
  if [[ "$name" =~ [^a-z0-9-] || "$name" == -* || "$name" == *- || "$name" == *--* ]]; then
    echo "FAIL $file: name is not valid kebab-case: '$name'"
    errors=$((errors + 1))
  fi

  # Required section structure
  for heading in "${REQUIRED_EXACT[@]}"; do
    if ! grep -qE "^${heading}[[:space:]]*$" "$file"; then
      echo "FAIL $file: missing required section '$heading'"
      errors=$((errors + 1))
    fi
  done
  if ! grep -qE "$PROCESS_PATTERN" "$file"; then
    echo "FAIL $file: missing a process section (expected a '## <something> process' heading)"
    errors=$((errors + 1))
  fi
done < <(find "$skills_dir" -mindepth 2 -maxdepth 2 -name SKILL.md -print0 | sort -z)

if (( count == 0 )) && [[ -n "$name_filter" ]] && (( matched_filter == 0 )); then
  echo "Error: no SKILL.md found for skill '$name_filter' in $skills_dir" >&2
  exit 1
fi
if (( count == 0 )); then
  echo "Error: no SKILL.md found in $skills_dir" >&2
  exit 1
fi
if (( errors > 0 )); then
  echo "Validation failed: $errors error(s) across $count skill(s)."
  exit 1
fi
if (( skipped_third_party > 0 )); then
  echo "OK: checked $count registered skill(s), frontmatter and required sections are valid (skipped $skipped_third_party third-party skill(s))."
else
  echo "OK: checked $count skill(s), frontmatter and required sections are valid."
fi
