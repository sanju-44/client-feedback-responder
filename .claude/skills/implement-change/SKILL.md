---
name: implement-change
description: Use for any feature, fix, refactor or behaviour change in group-support-bot, including when the person says build, implement, add, change, fix, bug, support, handle, or improve. Walks the repository's required workflow from finding reusable code to the API test.
---

# Implement a change

Follow every step in order. The rules in `CLAUDE.md` apply throughout.

## 1. Understand and reuse

1. Find the section of `docs/spec.md` this change belongs to. Quote the lines that define the behaviour.
2. Search before writing. At least:
   - `grep -rn "<key word>" src/` for each main noun and verb of the change
   - `shared/` and `domain/` for an existing type, check or function
   - the module's own `api.py` for a function to extend
3. Write down what exists and could be reused or extended.

## 2. Plan and wait

Show the plan using the template in `CLAUDE.md` (goal, spec section, skill used, reusing, new, acceptance criteria, test cases, out of scope). Then stop and wait for approval. Do not edit any file before the person approves.

If the spec does not cover something the change needs, list it as a question in the plan instead of choosing.

## 3. Acceptance criteria and test cases

- One criterion per behaviour the person will check.
- Test cases: the happy path, one case per error and reason code, and each boundary (exactly at a limit and just over).
- Nothing more: no combinations nobody asked for.

## 4. Code

- The simplest code that meets the criteria. Extend before you add.
- Follow the layer rules and naming in `docs/coding-standards.md`.
- New numbers go in settings (with a line in `.env.example` and `docs/settings.md`), new names in enums, new log events in `shared/log_events.py`, business knowledge in `domain/`.

## 5. Tests

- Unit tests in `tests/unit/` for logic, with small fakes for ports.
- Integration tests in `tests/integration/` (marked `integration`) for anything touching Postgres, storage or login.
- Test names: `test_<what>_<when>_<expected>`.

## 6. Checks

1. `make check` must pass.
2. If SonarQube is running, `make sonar` must pass its gate. Fix duplication and complexity findings by simplifying, not by suppressing.

## 7. API test

If an endpoint's behaviour changed, add or update its requests in `docs/api/group-support-bot.postman_collection.json` (one request per scenario, with tests on status and body) and run `make smoke`.

## 8. Report

Summarise: what changed (files), which criteria are covered by which tests, check results, and any section of `docs/spec.md` that no longer matches.
