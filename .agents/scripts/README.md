# Helper scripts

Operational and integrity-check tooling for the dotagents framework:

### 1. Health checks & deterministic guardrails
- `doctor.sh` — Full system check: core directories, executable permissions, skill validity, framework invariants & script syntax, memory schema, project guardrails, and unit tests.
- `validate-skills.sh` — Skill format contract: YAML frontmatter, kebab-case `name` matching the directory, and the required sections (`## When to use`, `## When not to use`, a `## <something> process` heading, `## Rules`, `## Completion criteria`). Pass an optional second argument to check a single skill.
- `check-skill-collisions.py` — Trigger/routing collision detector across `.agents/skills/*/SKILL.md` (Jaccard token overlap over `description` + `## When to use`).
- `check-diff-invariants.py` — Anti-shortcutting and policy-tamper verifier on `git diff`: catches newly added test skips/suppressions, unauthorized edits to `.agents/rules/**` / `.agents/guardrails.json` / `.github/workflows/**`, and out-of-scope file touches (`--allow-paths`).
- `validate-framework.py` — Deterministic framework & gardening linter: checks skill catalog sync (`skills/README.md` vs disk), `SKILL.md` line budget, `bash -n` / `py_compile` script syntax, and forbidden loose report files in the repository root.
- `check-guardrails.py` — Reusable project-level deterministic guardrail runner reading `.agents/guardrails.json` (template at `.agents/template/guardrails.json`): enforces `banned_patterns`, `forbidden_imports` (directory/layer boundaries), and `comment_escape_hatches` with actionable root-cause messages.
- `validate-memory.py` — Validate memory entries against the 15 required frontmatter fields, valid enum values (`type`, `scope`, `status`, `confidence`), ISO date format, and anti-rot staleness TTL (`--max-age-days`, `--strict-stale`) per `memory-policy.md`.
- `test-validate-memory.py` — Unit tests for `validate-memory.py`.
- `test-validate-framework.py` — Unit tests for `validate-framework.py`.
- `test-guardrails.py` — Unit tests for `check-guardrails.py`.
- `test-skill-collisions.py` — Unit tests for `check-skill-collisions.py`.
- `test-check-diff-invariants.py` — Unit tests for `check-diff-invariants.py`.
- `test-init-project.sh` — Integration test for `init-project.sh`.
- `test-init-global.sh` — Integration test for `init-global.sh`.

### 2. Memory search
- `search-memory.sh` (or `search-memory.py`) — Search knowledge in project → global order:
  - Supports smart-case and ripgrep (falls back to the Python search when `rg` is not installed).
  - Supports the `--archive` flag to search the legacy archive.
  - Supports metadata filters: `--type`, `--status`, `--confidence`, `--tag`.
  - Supports the `--summary` flag to print quick summary cards.

### 3. Self-learning & skill distillation
- `skill-distiller.py` — Analyze lessons, check for duplicates (Jaccard similarity), and generate a standardized `SKILL.md` draft in the staging directory (`.agents/skills/.staging/`).
- `promote-skill.py` — Check completeness and syntax, then move a skill draft from staging to the official skills directory (project or global).
- `test-skill-distiller.py` — Automated unit tests for extraction, duplicate detection, and skill promotion.

### 4. Init & install
- `init-global.sh [--force] [target-dir]` — Initialize the global dotagents structure (Global Framework) for the user in `~/.agents/` (or the given target directory); safe by default and never overwrites unless `--force` is passed.
- `init-project.sh [--force] [--create] <target-dir>` — Safely initialize the `.agents/` structure and `AGENTS.md` into a target repository (by default it does not overwrite customized files such as `project.md` or `AGENTS.md` unless the `--force` flag is passed).
