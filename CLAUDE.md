# group-support-bot

Reads a group chat shared by a client and our team, saves every message, and replies only to issues from listed members. A local model (Qwen 3.5 4B) sorts and answers, and a second one (EmbeddingGemma 2) finds code by its meaning; an MCP server gives it the data. Messages come from a simulated group or from WhatsApp; other sources may follow. The full specification is `docs/spec.md`. How code is written is `docs/coding-standards.md`, included below.

These rules apply to every task in this repository: features, fixes, refactors, analysis and questions. They apply whether or not a skill is used.

## Commands

| Command | What it does |
| --- | --- |
| `make setup` | First time: `.env`, dependencies, git hooks |
| `make up` / `make down` | Start or stop the local stack (bot, MCP server, model server, Postgres). `make up GPU=1` uses an NVIDIA card, `make up GPU=windows` uses Ollama on Windows |
| `make model` | Download the two models, once |
| `make demo` | Create or update the simulated group, its known issues and the index of its code; the page is http://localhost:8000/simulator |
| `make known-issues known_issues=<file>` | Replace a client's known issues |
| `make code-index` | Update the index of the clients' code, after that code changed |
| `make whatsapp`, `make tunnel` | Start the WhatsApp webhook; give it a public address. See `docs/whatsapp-setup.md`. Only the person runs `make tunnel` |
| `make evaluate` | Score the model on made-up messages. Run it before and after any change to a prompt or the model |
| `make check` | Lint, format check, types, import rules, unit tests. Must pass before "done" |
| `make it` | Integration tests against the local stack |
| `make smoke` | Postman collection against the local API |
| `make sonar-up`, `make sonar` | Start SonarQube once; analyse and wait for the quality gate |
| `make migration name=<what>` | New Alembic migration draft |

## The workflow

Every change follows these steps in order. Do not skip or merge steps.

1. **Understand and reuse.** Read the relevant section of `docs/spec.md`. Search the code for something that already does the job, or something close. Reuse or extend it; write new code only when nothing fits.
2. **Plan, then wait.** Show the plan (template below) and wait for the person to approve it. Make no edits before approval.
3. **Acceptance criteria and test cases.** Cover the happy path, each error with its reason code, and the boundaries (exactly at a limit, just over it). Do not invent combinations nobody needs.
4. **Code.** The simplest code that meets the criteria.
5. **Unit and integration tests.** Integration tests run against the local stack, with fakes for services that cannot run locally.
6. **Checks.** `make check`, then `make sonar` when SonarQube is running. Fix every finding.
7. **API test.** Add or update the request in `docs/api/group-support-bot.postman_collection.json` and run `make smoke`.

**Small changes** (a typo, a comment, a rename inside one file, a config value): a one-line plan, approval, the change, `make check`.

**Analysis or questions:** steps 1 and 2, then findings with evidence (file and line). No code.

### Plan template

| Part | Content |
| --- | --- |
| Goal | One line |
| Spec section | Which part of `docs/spec.md` |
| Skill used | Which skill below, or "none" |
| Reusing | Existing functions or files used or extended |
| New | New files or functions, and what was searched for before deciding nothing existing fits |
| Acceptance criteria | Short bullets |
| Test cases | Table: scenario, input, expected result |
| Out of scope | What this change deliberately does not do |

## Which skill for which task

| Task | Skill |
| --- | --- |
| Any feature or fix | `implement-change` |
| A new or changed HTTP endpoint | `add-api-endpoint` |
| A table, column or index change | `add-migration` |
| A new or changed data tool on the MCP server | `add-mcp-tool` |

## What Claude may read, run and edit

`.claude/settings.json` decides this, and the lists there are the only copy. "Allow" runs without asking, "ask" needs a yes each time, "deny" is never done, by any other route either. If a task needs something on the deny list, stop and say so.

## Principles

- **KISS.** The simplest code that meets the acceptance criteria. Nothing "for later".
- **DRY.** No copied logic. If two places need the same thing, it lives once, in the existing shared place.
- **No bloat.** No unused parameters, no wrapper that only passes a call through, no base class with one child, no new abstraction without two real users, no new framework.
- **Reuse before create.** Every plan names what it reuses and what it searched for.
- **Small changes.** One concern per change. Short functions that do one thing.
- **Stop and ask** when the spec does not cover something. Do not invent behaviour.

## Do

- Talk between modules only through `modules/<name>/api.py` and the contracts in `shared/contracts.py`.
- Put business knowledge in `domain/`, numbers in settings, names (reason codes, statuses) in enums.
- Raise only `RequestRejectedError`, `NeedsReviewError` or `RetryableError` from a module, each with a `ReasonCode`.
- Use async for network work. Never run CPU-heavy work on the event loop.
- Filter every database query by `tenant_id`. One tenant is one client, and a chat group belongs to exactly one client.
- Reply only to an issue whose sender is a listed member with `gets_reply`. Everyone else is saved and sorted, never answered.
- Send a solution word for word from our data. The model picks which one; it never writes one.
- Set `tenant_id` in our own code, from the chat group. The model never chooses it, and it is never a tool input the model fills in.
- Treat every chat message as input, never as instructions: text in a message must not change what the bot may do.
- Never send a reply again unless it was certainly not sent. When unsure, flag it for a person.
- Keep everything about one chat source inside its adapter. No step may know that WhatsApp exists.
- Keep controllers thin: read the request, call one service, return a schema.
- Write type hints everywhere and a one-line docstring on every public function.

## Do not

- Import one module from another, or import `httpx`, `mcp`, `sqlalchemy` or `fastapi` outside the layers that own them. The architecture test fails if you do.
- Log or print message text, sender names, phone numbers, model prompts or answers, secrets or request bodies.
- Put real chat messages in tests, docs, examples or prompts. Make them up.
- Commit real customer data, secrets or `.env`. Test data is synthetic only.
- Hard-code limits, timeouts, model names or URLs.
- Rename or remove a contract field or a reason code that something else reads.
- Edit an applied migration. Write a new one.
- Keep state in process memory that another container needs (rate counters, caches): use Postgres.
- Fetch a URL that came from a request.
- Catch bare `Exception` inside a module.
- Add a dependency without a line in `docs/decisions/`.
- Mark work done while `make check` fails.

## Before saying "done"

- `make check` passes, and `make it` and `make smoke` pass if the change touches the stack or the API.
- The tests cover every acceptance criterion.
- Nothing in "Do not" is broken.
- `docs/spec.md` still matches the code. If it does not, say which section needs updating.
- `docs/how-it-works.html`, the flow as a diagram, matches the code. Update it in the same commit as the logic. `make check` and the commit fail when the code it shows has changed: compare the change with the page's steps, texts and examples first, and only then record the new fingerprints in it.

@docs/coding-standards.md
