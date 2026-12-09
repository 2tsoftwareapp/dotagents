# Project-specific context

> Fill this file in for each repository. Never treat an unverified section as a working instruction.

## Project
- **Name / goal:** TODO
- **Application type:** TODO
- **Main components:** TODO
- **Architecture documentation sources:** TODO

## Stack and versions
- Runtime/framework: TODO
- Language/toolchain: TODO
- Database/cache/queue: TODO
- Key dependencies and relevant versions: TODO

## Architecture and conventions
- Entry points/main modules: TODO
- Data flow and domain boundaries: TODO
- Naming, directory, API and error-handling conventions: TODO
- Files that are generated or must not be edited directly: TODO

## Commands (cross-check against the package files and CI)
- Install: `TODO`
- Run dev environment: `TODO`
- Unit test: `TODO`
- Integration/e2e test: `TODO`
- Lint/format: `TODO`
- Type check: `TODO`
- Build: `TODO`

## Constraints
- Backward compatibility: TODO
- Security / authorization / sensitive data: TODO
- Performance / reliability: TODO
- Migration / deployment / rollback constraints: TODO

## Deterministic guardrails & banned patterns
- Banned APIs / nuance-heavy footguns (and allowed wrapper paths): TODO
- Directory/layer import boundaries (e.g., renderer vs main, domain vs infra): TODO
- Guardrail config file: `.agents/guardrails.json` (checked by `.agents/scripts/check-guardrails.py` when present)

## Feature map & runtime verification
- User-facing feature map (shared vocabulary for UI/API areas): TODO
- Reusable runtime verification CLI / smoke commands: TODO
- High-risk invariants (property tests, statecharts, formal checks): TODO

## Documentation language
- Default language: English
- Exceptions / scope (if any): TODO

## Business glossary
| Term | Meaning | Source of truth |
|---|---|---|
| TODO | TODO | TODO |
