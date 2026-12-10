# `dotagents` — Workflow and memory framework for AI coding agents

The goal is to turn memory into a **knowledge base that can be searched, verified, updated and version-controlled**, instead of dumping everything automatically.

> ### ⚡ One-Prompt Setup
>
> Pick the prompt that fits your need and send it to your AI coding agent (Claude Code, Cursor, Windsurf, Roo-Code, Antigravity, Codex...):
>
> #### 🌐 Prompt 1: Global setup (brand-new machine or existing tools — run once per machine)
> Set up `~/.agents/` as the shared baseline, skill set and global memory, then safely wire any already-installed tools (Claude Code, Codex, Gemini/Antigravity) without overwriting existing configs or skills:
>
> ````markdown
> Install the global `dotagents` framework on this machine and wire my installed coding tools safely:
>
> 1. Run the following bash snippet to download and install safely into ~/.agents (never overwrites existing files):
> ```bash
> bash -euo pipefail -c '
>   TMP_DIR="$(mktemp -d)"
>   trap "rm -rf \"$TMP_DIR\"" EXIT
>   git clone --depth 1 https://github.com/2tsoftwareapp/dotagents.git "$TMP_DIR"
>   "$TMP_DIR/.agents/scripts/init-global.sh"
>   chmod +x ~/.agents/scripts/*.sh ~/.agents/scripts/*.py
>   ~/.agents/scripts/wire-tools.sh --dry-run
> '
> ```
> 2. Review the `--dry-run` output from `wire-tools.sh`, then run `~/.agents/scripts/wire-tools.sh` to wire installed tools (`~/.claude`, `~/.codex`, `~/.gemini`) using non-destructive marked blocks and symlinks for missing skills only.
> 3. Run `~/.agents/scripts/doctor.sh` and summarize the preflight, wired tools and health check results.
> ````
>
> #### 📁 Prompt 2: Project setup (run inside each repository)
> Initialize `.agents/` and `AGENTS.md`, auto-detect the stack and commands into `.agents/rules/project.md`, and optionally wire project adapters (`.cursor/rules/dotagents.mdc`, `CLAUDE.md`):
>
> ````markdown
> Integrate the `dotagents` framework into the current repository:
>
> 1. Run the following bash snippet to install and auto-detect the project stack:
> ```bash
> bash -euo pipefail -c '
>   TMP_DIR="$(mktemp -d)"
>   trap "rm -rf \"$TMP_DIR\"" EXIT
>   git clone --depth 1 https://github.com/2tsoftwareapp/dotagents.git "$TMP_DIR"
>   "$TMP_DIR/.agents/scripts/init-project.sh" --detect .
>   chmod +x .agents/scripts/*.sh .agents/scripts/*.py
>   ./.agents/scripts/wire-tools.sh --project . --dry-run
> '
> ```
> 2. Review `.agents/rules/project.md` and complete any remaining `TODO` fields (architecture boundaries, banned patterns, feature map and runtime verification commands).
> 3. If `.cursor/` or `CLAUDE.md` exists in this repo, run `./.agents/scripts/wire-tools.sh --project .` to wire project adapters safely.
> 4. Optional: copy `.agents/template/guardrails.json` to `.agents/guardrails.json` and tailor banned patterns / import boundaries to this codebase.
> 5. Run `./.agents/scripts/doctor.sh` and summarize which files were integrated and verified.
> ````
>
> #### 🔄 Prompt 3: Safe upgrade (already using `dotagents`)
> Refresh framework scripts, core rules, skills and templates while preserving your `memory/`, `outputs/` and `guardrails.json` (a project upgrade also keeps its root `AGENTS.md` and `rules/project.md`).
>
> A global upgrade overwrites every file the repository ships, including `~/.agents/AGENTS.md`, `rules/*` and each shipped `SKILL.md`. Keep machine-local additions in files the repository does not ship, such as `~/.agents/skills/<skill>/references/local-notes.md` or `~/.agents/TOOLS.md`, or back up `~/.agents` first.
>
> ````markdown
> Safely upgrade `dotagents` to the latest version without overwriting my custom project rules or memory:
>
> 1. Run the upgrade snippet (choose global, project, or both):
> ```bash
> bash -euo pipefail -c '
>   TMP_DIR="$(mktemp -d)"
>   trap "rm -rf \"$TMP_DIR\"" EXIT
>   git clone --depth 1 https://github.com/2tsoftwareapp/dotagents.git "$TMP_DIR"
>   # Global upgrade (preserves ~/.agents/memory, outputs, guardrails.json):
>   if [[ -d ~/.agents ]]; then
>     "$TMP_DIR/.agents/scripts/init-global.sh" --upgrade
>     ~/.agents/scripts/doctor.sh
>   fi
>   # Project upgrade (if inside a repo with .agents/; preserves AGENTS.md, project.md, guardrails.json, memory):
>   if [[ -d .agents ]]; then
>     "$TMP_DIR/.agents/scripts/init-project.sh" --upgrade .
>     ./.agents/scripts/doctor.sh
>   fi
> '
> ```
> 2. Summarize what was upgraded and confirm `doctor.sh` passed with 0 errors.
> ````

**Before you run the setup prompts:** these commands clone `main` and execute the installer without pinning a revision. Read `.agents/scripts/init-global.sh`, `.agents/scripts/init-project.sh` and `.agents/scripts/wire-tools.sh` first, or pin a commit (`git -C "$TMP_DIR" checkout <sha>`) when you need a repeatable, auditable install.

## 1. Design principles
1. **Single source of truth:** keep rules, skills, MCP config, tools, scripts, templates and memory in `.agents/`.
2. **Search before you work:** for any significant technical task, search project memory first and global memory second; read the matching entry and verify it still holds for the current code and dependencies.
3. **Store only knowledge with long-term value:** favor hard-to-spot root causes, resolved failures, architecture decisions, conditional workarounds, recurring errors and proven procedures.
4. **Evidence beats narrative:** memory states how to verify the claim, the applicable scope/version and the related sources.
5. **Start with Markdown + Git:** use `rg`/`grep` first. Add vector search, a database or a memory service only when a benchmark shows the current search is not enough.
6. **Never store secrets:** no tokens, passwords, private keys, personal data or logs containing sensitive information in memory.
7. **Consistent language:** prose defaults to English; technical identifiers and structured metadata stay in English. Detailed rules live in `.agents/rules/language.md`.
8. **Clear output boundary:** chat carries only a short summary (Executive Summary); every detailed report that follows a template must be written to a Markdown file (`.md`) under `~/.agents/outputs/<project>/reports/` per `rules/deliverables-and-reporting.md`, never dumped into the repository.
9. **Canonical engineering philosophy (The Zen of GitHub + High-Trust Agent Environment):** shape behavior and code quality on 14 Zen principles plus the **Inverted Pyramid** (architecture & deterministic checks first, runtime/formal verification second, prose rules last), codebase gardening and banning comment escape hatches. Details in `.agents/rules/engineering-philosophy.md`.

## 2. Structure

```text
~/.agents/                         # Global: how to work, reusable knowledge
├── AGENTS.md
├── skills/
├── rules/
├── mcp/
├── tools/
├── scripts/
├── template/
├── outputs/                       # Standard report storage outside the worktree
│   └── <project>/
│       ├── reports/               # Review, audit, bug investigation, postmortem reports
│       ├── artifacts/             # Screenshots, PDF, Excel test matrix
│       ├── testresults/           # Test logs, benchmarks, traces
│       └── notes/                 # Temporary technical notes for a session
└── memory/
    ├── INDEX.md
    ├── entries/{bugfixes,decisions,patterns,workflows,environment}/
    └── archive/YYYY/

<repo>/
├── AGENTS.md                      # Entry point where the agent reads the standards
└── .agents/                       # Project-specific rules, templates, memory, tools
    ├── AGENTS.md
    ├── rules/project.md
    └── memory/...
```

In this template set, custom configuration lives under `.agents/`; the root `AGENTS.md` is the **entry point/adapter** that lets the agent discover and read those instructions.

### Global vs project split

- **Global:** shared ways of working, patterns reused across repositories, universal pitfalls.
- **Project:** repository architecture, business conventions, local decisions, bugfixes tied to specific code or dependencies, project-specific test/build/deploy commands.
- Never promote project memory to global automatically. Promote only after removing internal details and confirming the knowledge is reusable.
- Project-specific rules take precedence inside the project, but never override security requirements or higher-priority instructions.

## 3. Installation

### Global

1. Run the global installer: `./.agents/scripts/init-global.sh` (installs into `~/.agents/` by default; use `--upgrade` to refresh framework files while preserving `memory/` and `outputs/`, or `--force` to overwrite everything).
2. Wire installed coding tools (Claude Code, Codex, Gemini/Antigravity) safely without clobbering existing configs/skills:
   ```bash
   ~/.agents/scripts/wire-tools.sh --dry-run
   ~/.agents/scripts/wire-tools.sh
   ```
3. Run `~/.agents/scripts/doctor.sh` to check environment preflight and system health.

### Per project

1. Run the initializer with stack auto-detection: `./.agents/scripts/init-project.sh --detect <repository-directory>` (use `--upgrade` later to update framework scripts/skills while keeping `AGENTS.md`, `rules/project.md`, `guardrails.json`, and `memory/`).
2. Review `.agents/rules/project.md` and optionally copy `.agents/template/guardrails.json` to `.agents/guardrails.json`.
3. Optional: wire project-level tool adapters (`.cursor/rules/dotagents.mdc`, `CLAUDE.md`): `./.agents/scripts/wire-tools.sh --project <repository-directory>`.
4. Run `./.agents/scripts/doctor.sh` to check.
5. Run `git status` to confirm you only commit the right files. Never put credentials or sensitive data in the repository.

### Integrating other tools

If your tool does not read `AGENTS.md`, use that tool's own instruction/config file as a short adapter pointing at the same `.agents/` source. Avoid maintaining several independent rule sets. Use symlinks only when the tool and operating system support them reliably.

## 4. How skills and templates work together

The framework ships lifecycle skills: project join (enter or resume a large repo from the right worktree), requirements discovery, solution design, implementation, bug investigation, testing, code review, security review, release/deployment, incident response, refactoring, memory curation, self-learning skill distillation (`self-learning-loop`) and handoff/retrospective. See `.agents/skills/README.md` to pick a skill per task.

- **Skill** describes the process, triggers and completion criteria.
- **Template** defines the document/output format for when you actually need one.
- **Rule** states constraints that apply across the board.
- **Fresh-reader review:** `solution-design` and `code-review` hand the review to a subagent that sees only the document or diff and the cited source, never the authoring conversation. It paraphrases the proposal or change first; a section it cannot paraphrase, or a paraphrase that misses the intent, is a Blocker. Idea adapted from Google's [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model).
- **Self-learning loop:** after each round that fixes a mistake or solves a new problem, the agent extracts the lesson, checks for duplicates and creates a skill draft via `skill-distiller.py` and `promote-skill.py`.

Never load every skill at once. Pick the relevant one; small tasks use the short path, large or high-risk tasks go through the full verification gates. Skills are auto-discovered only when the agent supports them and the directory is configured correctly; dropping files into `.agents/skills/` does not guarantee that every tool has loaded them.

## 5. Standard workflow

```text
Classify the task
  → Search memory (project → global)
  → Read the matching entry and verify it is still current
  → Investigate / design / implement
  → Run the relevant verification
  → Update memory or distill a new skill via self-learning-loop
  → Review the diff, check memory state and hand off
```

Details live in `.agents/AGENTS.md`, `.agents/rules/memory-policy.md` and `.agents/rules/software-development.md`.

## 6. Measure effectiveness, do not judge by feel

Build a small benchmark of 10–20 questions/tasks you have actually faced, and decide up front which entry should have been found. Measure:

- **Recall@5:** share of cases where the right memory appears in the first 5 results.
- **Precision@5:** share of results in the top 5 that were genuinely useful.
- **Adoption rate:** share of relevant tasks where the agent applied the right memory.
- **Stale-memory rate:** share of retrieved memories that are outdated or contradicted by current evidence.
- **Outcomes:** investigation time, success rate and recurrence of the same failure.

Record results with `.agents/template/software/memory-evaluation.md`. Upgrade the search engine only when the data shows `rg` + taxonomy + metadata is not enough.
