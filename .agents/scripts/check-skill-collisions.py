#!/usr/bin/env python3
"""Detect trigger/routing collisions across registered skills in .agents/skills/.

Computes pairwise Jaccard similarity over normalized tokens from each skill's
frontmatter `description` and `## When to use` section. High overlap indicates
ambiguous routing where two skills compete for the same task.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "when", "into", "your",
    "you", "are", "not", "use", "used", "using", "need", "needs", "must", "can",
    "should", "will", "after", "before", "about", "over", "under", "only", "any",
    "all", "one", "new", "has", "have", "been", "being", "than", "then", "them",
    "they", "their", "there", "where", "which", "while", "what", "how", "who",
    "does", "doing", "done", "make", "work", "task", "tasks", "change", "changes",
    "code", "software", "file", "files", "based", "related", "other", "more",
}

DEFAULT_THRESHOLD = 0.45


def extract_skill_trigger_text(skill_file: Path) -> tuple[str, str]:
    content = skill_file.read_text(encoding="utf-8")
    name = skill_file.parent.name
    description = ""

    if content.startswith("---\n"):
        parts = content.split("---\n", 2)
        if len(parts) >= 3:
            fm = parts[1]
            body = parts[2]
            m_name = re.search(r"^name:\s*(.+)$", fm, re.MULTILINE)
            if m_name:
                name = m_name.group(1).strip().strip("\"'")
            m_desc = re.search(r"^description:\s*(.+)$", fm, re.MULTILINE)
            if m_desc:
                description = m_desc.group(1).strip().strip("\"'")
        else:
            body = content
    else:
        body = content

    when_to_use = ""
    m_sec = re.search(
        r"^##\s+When to use\s*$(.*?)(?:^##\s+|\Z)",
        body,
        re.MULTILINE | re.DOTALL,
    )
    if m_sec:
        when_to_use = m_sec.group(1)

    return name, f"{description}\n{when_to_use}"


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z0-9-]{2,}", text.lower())
    tokens: set[str] = set()
    for w in words:
        for part in w.split("-"):
            if len(part) >= 3 and part not in STOPWORDS:
                tokens.add(part)
    return tokens


def parse_registered_skills(skills_dir: Path) -> set[str]:
    readme = skills_dir / "README.md"
    if not readme.is_file():
        return set()
    content = readme.read_text(encoding="utf-8")
    names = set(re.findall(r"`([a-z0-9][a-z0-9-]*)/SKILL\.md`", content))
    for line in content.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2:
            m = re.fullmatch(r"`([a-z0-9][a-z0-9-]*)`", cells[1])
            if m:
                names.add(m.group(1))
    return names


def find_collisions(
    skills_dir: Path, threshold: float, registered_only: bool = False
) -> tuple[int, list[tuple[str, str, float, list[str]]]]:
    allowed = parse_registered_skills(skills_dir) if registered_only else set()
    skill_tokens: list[tuple[str, set[str]]] = []
    for child in sorted(skills_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if registered_only and allowed and child.name not in allowed:
            continue
        skill_file = child / "SKILL.md"
        if not skill_file.is_file():
            continue
        name, text = extract_skill_trigger_text(skill_file)
        skill_tokens.append((name, tokenize(text)))

    collisions: list[tuple[str, str, float, list[str]]] = []
    for i in range(len(skill_tokens)):
        name_a, tok_a = skill_tokens[i]
        for j in range(i + 1, len(skill_tokens)):
            name_b, tok_b = skill_tokens[j]
            union = tok_a | tok_b
            if not union:
                continue
            inter = tok_a & tok_b
            score = len(inter) / len(union)
            if score >= threshold:
                collisions.append((name_a, name_b, score, sorted(inter)))

    collisions.sort(key=lambda item: item[2], reverse=True)
    return len(skill_tokens), collisions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check for trigger/description routing collisions across skills."
    )
    parser.add_argument(
        "skills_dir",
        nargs="?",
        default=".agents/skills",
        help="Directory containing <skill-name>/SKILL.md folders (default: .agents/skills)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help=f"Jaccard similarity threshold for flagging a collision (default: {DEFAULT_THRESHOLD})",
    )
    parser.add_argument(
        "--registered-only",
        action="store_true",
        help="Check collisions only among skills registered in skills/README.md.",
    )
    args = parser.parse_args(argv)

    skills_dir = Path(args.skills_dir).resolve()
    if not skills_dir.is_dir():
        print(f"Error: skills directory not found: {skills_dir}", file=sys.stderr)
        return 1

    count, collisions = find_collisions(
        skills_dir, args.threshold, registered_only=args.registered_only
    )
    if collisions:
        print(
            f"FAIL: detected {len(collisions)} skill trigger collision(s) (threshold >= {args.threshold:.2f}):",
            file=sys.stderr,
        )
        for name_a, name_b, score, overlap in collisions:
            preview = ", ".join(overlap[:10])
            print(
                f"  - '{name_a}' <-> '{name_b}' (similarity={score:.2f}; shared tokens: {preview})\n"
                "    Fix: merge overlapping skills or sharpen each skill's description and 'When to use' / 'When not to use' boundaries.",
                file=sys.stderr,
            )
        return 1

    print(
        f"OK: checked {count} skill(s), 0 trigger collisions above threshold {args.threshold:.2f}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
