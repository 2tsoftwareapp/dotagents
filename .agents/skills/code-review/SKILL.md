---
name: code-review
description: "Review code changes based on the diff and surrounding context, prioritizing bugs, regressions, security, data and maintainability. Use before merge or when asked to assess code quality."
---
# Code review

## When to use
- Before merge/release, after a significant change, or when asked for an independent review.

## When not to use
- The requirement is still being implemented; use `implementation` and review the diff afterwards.

## Process
1. Read the requirements/acceptance criteria and related memory; define the diff scope.
   - **Fresh-reader review:** when the reviewing agent also wrote the change, delegate the review to a subagent that gets only the requirement, the diff or commit range and repository access, never the implementation conversation.
   - The reviewer first paraphrases, from the diff alone, what the change does and why. If it cannot, or the paraphrase does not match the requirement, report that as a finding: a Blocker when behavior differs, otherwise an unclear change.
   - If no subagent is available, state that the review was not independent.
2. **Receipts-first review:** Inspect raw tool receipts (command outputs, test logs, `check-diff-invariants.py` output, runtime recordings/screenshots, state diagrams) independently of the worker's summary to avoid narrative anchoring, then read the diff with surrounding code, callers/callees, tests and contracts.
3. Look for logic errors, state handling, race conditions, validation, access control, data leaks, backward compatibility, regressions, test-weakening shortcuts (`.skip`, deleted assertions) and workaround/justification comments masking root causes.
4. Check whether new tests actually catch the defect or guarantee the required behavior.
5. For recurring or preventable defects, recommend a deterministic guardrail (API constraint, lint rule, `.agents/guardrails.json` rule or test) so the issue does not need manual review again.
6. **Cap review scope:** Separate blocking defects from optional improvements or new feature ideas so review loops do not inflate task scope.
7. Rank findings by impact; each finding needs a specific location, trigger condition, impact and remediation direction.
8. Record findings in `code-review.md` if the review is large or history must be kept. If you find no issues, state the scope you examined and its limits.

## Rules
- Only report what the diff/code/tests support; do not create findings from unverified speculation.
- Prioritize actionable findings; do not focus on formatting preferences when a formatter already exists.
- Distinguish definite bugs from questions that need verification.
- Do not claim a complete review if you only looked at part of the file or could not run tests.
- A review report based on the template must be written to a Markdown file (`.md`); chat only summarizes the conclusion, findings count, main blockers and the file path.
- Review tone follows *Clear but not cold* and *Helpful but not overly-prescriptive*: state the cause with evidence, suggest remediation and analyze trade-offs instead of imposing or issuing orders.

## Completion criteria
- Findings are clearly classified; blockers/high severity issues are addressed or deliberately accepted before merge.

## Related templates
`.agents/template/software/code-review.md`
