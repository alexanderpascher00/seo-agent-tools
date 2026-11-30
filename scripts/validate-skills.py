#!/usr/bin/env python3
"""Validate the structure of every skill in skills/*/SKILL.md.

Every expanded skill follows the same format:

- a title (``# ...``),
- a ``Preconditions`` section,
- an evidence rule (a dedicated ``Evidence rule`` / ``Fetching rule``
  section, or an ``Evidence:`` line at the end of every numbered step),
- numbered workflow steps (``## Step 1 ...``, ``## Step 2 ...``, ...),
- an ``Output format`` section (a step titled ``Output`` followed by the
  report template counts, as in technical-audit).

The check fails (exit 1) when a skill is missing any of these, so a PR
that adds a skill in the wrong shape cannot merge silently.

Known stubs are listed in EXPECTED_INCOMPLETE. They are reported as
warnings, not failures, while they are being expanded (see #15, #16,
#17). When a listed skill becomes complete, remove it from the list.

Usage:
    python3 scripts/validate-skills.py [--root <repo-root>]

No third-party dependencies; standard library only.
"""

import argparse
import re
import sys
from pathlib import Path

# Skills that are known stubs, still being expanded into the full format.
# Maps skill directory name -> tracking issue. Reported as warnings, and
# they do not fail the check. Remove an entry once the skill is complete.
EXPECTED_INCOMPLETE = {
    "content-clusters": "#15",
    "local-seo": "#16",
    "schema-gaps": "#17",
}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
STEP_RE = re.compile(r"^step\s+\d+\b", re.IGNORECASE)
EVIDENCE_RULE_RE = re.compile(r"(evidence rule|fetching rule)", re.IGNORECASE)
PRECONDITIONS_RE = re.compile(r"precondition", re.IGNORECASE)
OUTPUT_FORMAT_RE = re.compile(r"output format|output\s*$", re.IGNORECASE)


def parse_skill(path: Path) -> dict:
    """Return the structural facts of one SKILL.md file."""
    lines = path.read_text(encoding="utf-8").splitlines()

    headings = []  # (level, text)
    steps = []  # (heading index, step heading text)
    evidence_lines = set()  # heading indexes after which an Evidence: line appears
    current = -1
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            text = match.group(2)
            headings.append((level, text))
            current = len(headings) - 1
            if level == 2 and STEP_RE.match(text):
                steps.append(current)
            continue
        if line.strip().lower().startswith("evidence:"):
            evidence_lines.add(current)

    h1 = any(level == 1 for level, _ in headings)
    h2s = [text for level, text in headings if level == 2]
    has_preconditions = any(PRECONDITIONS_RE.search(t) for t in h2s)
    has_output_format = any(OUTPUT_FORMAT_RE.search(t) for t in h2s)
    has_evidence_rule_heading = any(EVIDENCE_RULE_RE.search(t) for t in h2s)
    # A skill states its evidence discipline either in one rule section
    # or, step by step, with an "Evidence:" line closing every step.
    steps_have_evidence = bool(steps) and all(
        any(
            idx in evidence_lines
            for idx in range(step_idx, next_step_idx)
        )
        for step_idx, next_step_idx in zip(
            steps, steps[1:] + [len(headings)]
        )
    )
    has_evidence_rule = has_evidence_rule_heading or steps_have_evidence

    missing = []
    if not h1:
        missing.append("title (# heading)")
    if not has_preconditions:
        missing.append("Preconditions section")
    if not has_evidence_rule:
        missing.append("evidence rule (Evidence/Fetching rule section, "
                       "or an Evidence: line in every step)")
    if not steps:
        missing.append("numbered workflow steps (## Step 1, ## Step 2, ...)")
    if not has_output_format:
        missing.append("Output format section")
    return {"missing": missing, "steps": len(steps)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent,
        help="repository root (default: parent of the scripts/ directory)",
    )
    args = parser.parse_args()

    skills_dir = args.root / "skills"
    skill_files = sorted(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
    if not skill_files:
        print(f"error: no skills found under {skills_dir}", file=sys.stderr)
        return 1

    failures = []
    warnings = []
    notices = []
    for path in skill_files:
        name = path.parent.name
        result = parse_skill(path)
        if not result["missing"]:
            print(f"PASS {name} ({result['steps']} steps)")
            if name in EXPECTED_INCOMPLETE:
                notices.append(
                    f"{name} is complete now — remove it from "
                    f"EXPECTED_INCOMPLETE in scripts/validate-skills.py"
                )
            continue
        detail = f"{name}: missing " + "; ".join(result["missing"])
        if name in EXPECTED_INCOMPLETE:
            warnings.append(
                f"{detail} (known stub, {EXPECTED_INCOMPLETE[name]})"
            )
        else:
            failures.append(detail)

    for warning in warnings:
        print(f"WARNING {warning}")
    for notice in notices:
        print(f"NOTE {notice}")
    for failure in failures:
        print(f"FAIL {failure}", file=sys.stderr)

    if failures:
        print(
            f"skills check failed: {len(failures)} skill(s) incomplete "
            f"— see CONTRIBUTING.md for the required skill format",
            file=sys.stderr,
        )
        return 1
    if warnings:
        print(
            f"skills check passed with {len(warnings)} known incomplete "
            f"skill(s) (expected-incomplete list)"
        )
    else:
        print("skills check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
