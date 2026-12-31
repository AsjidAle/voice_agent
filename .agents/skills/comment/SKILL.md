---
name: comment
description: >
  Improve code comprehension through precise, high-signal comments.
  Explain non-obvious intent, constraints, invariants, trade-offs, and
  failure modes; correct misleading documentation and remove redundant
  comments while preserving behavior. Use for /comment, add comments,
  improve comments, document code, or clean up comments.
---

# Code Commenting

Improve maintainability for an experienced engineer without changing executable behavior.

## Non-negotiable rules

- Modify comments and documentation only.
- Preserve runtime behavior, names, ordering, formatting, and whitespace outside the comment edits.
- Never refactor, optimize, fix implementation code, or add unrelated changes.
- Never invent requirements, history, intent, issue IDs, or unsupported claims.
- Preserve user changes, including staged and unstaged changes.
- Never expose credentials, personal information, or customer data.
- Never stage, commit, or push unless explicitly requested.

If the task needs an implementation change, report that separately instead of making it.

## Before editing

Establish the requested scope and inspect enough surrounding code to understand the behavior. Check callers,
downstream consumers, types, tests, error paths, related implementations, and repository conventions when they
matter. Distinguish verified behavior from inference; if intent cannot be established, document only the observable
constraint or leave the code uncommented.

Review existing comments in scope and classify them as:

- accurate and useful: preserve;
- stale, misleading, or ambiguous: correct;
- redundant narration or obsolete commented-out code: remove when safe;
- legally required notices, attribution, tool directives, or public API documentation: preserve unless inaccurate.

## What deserves a comment

Add a comment only when it explains information the code cannot express clearly and a maintainer could reasonably
miss. Prefer durable explanations of:

- business rules, exceptions, eligibility, and domain constraints;
- invariants, ordering requirements, ownership, and concurrency behavior;
- non-obvious edge cases, units, thresholds, and boundary conditions;
- external API limitations, compatibility workarounds, and failure semantics;
- security or authorization boundaries;
- intentional caching, batching, resource limits, retries, or fallback behavior;
- complex algorithms and their correctness assumptions;
- public API guarantees, side effects, preconditions, and expected errors.

Do not comment obvious assignments, loops, CRUD, types, standard framework behavior, block boundaries, or temporary
implementation details. Every comment should be concise, precise, professional, local to the code it explains, and
supported by evidence.

## Controller and service restrictions

Do not add comments inside controller or service bodies or methods. A controller or service may have at most one
brief comment near the start of the file or class, and only for a genuinely non-obvious trust boundary, ordering
constraint, or external contract. Otherwise leave it uncommented.

If available, run `node .claude/checks/check-architecture.mjs` first and inspect only the flagged lines.

## Documentation and annotations

Add structured documentation for public contracts only when signatures and types do not communicate important
behavior. Include only verified purpose, constraints, return semantics, side effects, ordering, concurrency, limits,
and expected errors. Preserve compiler, formatter, coverage, build, source-map, and code-generation directives.

Use TODO, FIXME, HACK, or NOTE only for a concrete, verified, actionable condition. Include the action and removal
condition when known; never invent an issue number, owner, deadline, or dependency.

## Workflow

1. Establish scope and record the initial Git state.
2. Inspect the implementation, contracts, tests, and existing comments needed to understand the target.
3. Identify only missing, misleading, or redundant documentation.
4. Make the smallest comments-only edit, preserving behavior and surrounding formatting.
5. Review every changed comment for accuracy, necessity, durability, placement, and brevity.
6. Verify with `git status --short`, `git diff`, and `git diff --check`.

Confirm that no executable logic, functional directive, user change, unrelated formatting, or sensitive data was
altered.
