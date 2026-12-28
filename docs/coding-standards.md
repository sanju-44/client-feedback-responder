# Coding standards

How code is written in group-support-bot. The tools enforce what they can (`make check`, SonarQube); the reviewer checks the rest.

## Tools

| Tool | Role | Run by |
| --- | --- | --- |
| Python 3.15, uv | Language, dependencies | `make setup` |
| ruff | Lint (including naming and complexity) and format | `make check`, pre-commit |
| mypy, strict | Types on `src/` | `make check`, pre-commit |
| import-linter | Architecture rules in `pyproject.toml` | `make check`, pre-commit |
| pytest | Tests | `make check`, `make it` |
| SonarQube | Duplication, complexity, coverage, bugs | `make sonar` |
| gitleaks | Secrets in commits | pre-commit |

## Layers

| Layer | Spring Boot equivalent | Here | Must not |
| --- | --- | --- | --- |
| Controller | `@RestController` | `app/routes/*.py` | Hold business logic, touch the database or storage |
| Error mapping | `@ControllerAdvice` | `app/errors.py` | Do anything except map domain errors to HTTP |
| Wiring | `@Configuration` | `app/wiring.py`, FastAPI `Depends` | Hold logic |
| API schemas | DTOs | `app/schemas.py` | Expose internal contracts directly |
| Service | `@Service` | `modules/*/api.py` | Import FastAPI or SQLAlchemy |
| Repository | `JpaRepository` | `adapters/*_repository.py` | Decide business rules; return ORM objects |
| Entity | `@Entity` | `adapters/db/models.py` | Be used outside `adapters/` |

A request flows controller → service → port → adapter, and the response flows back as a Pydantic schema.

## Writing a module or service

- `api.py` exposes one function per use: contract in, contract out. Dependencies (ports) are passed in, never imported or created inside.
- Raise only the three errors from `shared/errors.py`, with a `ReasonCode`. Never swallow an error.
- Contracts are Pydantic v2 models with `frozen=True`, in `shared/contracts.py`.

## Concurrency

- The API serves many requests at once with `asyncio`. Only adapters are async-aware about I/O; module logic stays plain.
- CPU-heavy work never runs on the event loop: it goes to a process pool.
- Shared things (HTTP client, engine) are created once in `app/wiring.py`.
- No module-level mutable state. Per-request data lives in the request's own context.

## Settings and constants

- Tunables live in `shared/settings.py` and load from `SUPPORT_*` variables. Units in the name: `DATABASE_TIMEOUT_SECONDS`.
- Business facts (patterns, codes, rates) are constants in `domain/`, with tests.
- Names are enums. No bare numbers or strings in logic.

## Database

- SQLAlchemy 2.0 async. ORM models stay in `adapters/`; repositories return Pydantic models.
- Every query takes and filters by `tenant_id`.
- Alembic: one change per revision, never edit an applied revision, every revision has a working `downgrade()`. Autogenerate is a draft: read and fix it.

## Logging

- Only through structlog. No `print` (ruff blocks it).
- Event names come from `LogEvent` in `shared/log_events.py`, never a bare string. Describe an error with `scrub_error()`, never its message.
- Name extra fields; never log customer values.

## Naming

### Code

| Thing | Rule | Good | Bad |
| --- | --- | --- | --- |
| Variables | snake_case, full words, says what it holds | `order_count`, `customer_id` | `oc`, `data`, `temp`, `x` |
| Functions | snake_case, verb first | `create_order`, `check_stock` | `process`, `handle`, `do_it` |
| Classes | PascalCase noun | `OrderRepository`, `PostalCode` | `OrderRepo`, `Helper` |
| Exceptions | PascalCase ending in `Error` | `RequestRejectedError` | `Rejected` |
| Constants | UPPER_SNAKE with units | `MAX_ITEMS`, `DATABASE_TIMEOUT_SECONDS` | `TIMEOUT` |
| Booleans | `is_`, `has_`, `should_` | `is_paid`, `has_discount` | `paid`, `flag` |
| Lists and maps | Plural; maps as `x_by_y` | `orders`, `prices_by_product` | `order_list`, `dict1` |
| Private | Leading underscore, used only in its file | `_round_total` | |
| Enum values | UPPER_SNAKE | `ReasonCode.INVALID_REQUEST` | `ReasonCode.invalid` |
| Files | snake_case noun for what they hold | `order_repository.py` | `utils.py`, `helpers.py` |

- **Banned names:** `data`, `info`, `obj`, `temp`, `result2`, `utils`, `helpers`, `common`, `manager`, `misc`, and single letters outside short loops.
- **Abbreviations:** only the domain's own, written as one word: `id`, `url`, `mcp`.
- **One word per idea:**

| Word | Means | Not |
| --- | --- | --- |
| `message` | One message from a chat | chat, text, post |
| `group` | One group chat | room, channel |
| `channel` | Where messages come from, such as WhatsApp or the simulator | source, provider |
| `tenant` | One client; the column is `tenant_id` | customer, account |
| `issue`, `solved`, `suggestion`, `other` | What triage decides a message is | ticket, bug, complaint, fixed, closed |
| `reply` | What the bot sends back | response, answer |
| `known issue`, `solution` | A problem of one client that we know, and what to tell them | FAQ, article |
| `tool` | One lookup on the MCP server | function, action |

### Module structure names

| Thing | Rule | Example |
| --- | --- | --- |
| Module folders | The step's noun | `intake`, `triage` |
| Public door | Always `api.py` | `modules/triage/api.py` |
| Ports | Named by role, never by tool | `ChatChannel`, `LanguageModel` |
| Adapters | Tool, then role | `ollama_model.py`, `whatsapp_channel.py` |
| Reason codes | UPPER_SNAKE, never renamed | `INVALID_REQUEST` |
| Log events | `thing.outcome` | `service.started` |
| IDs | Prefix and unique ID | `req_…`, `ord_…` |
| Settings | `SUPPORT_` prefix for the bot, `TOOLS_` for the MCP server | `SUPPORT_DATABASE_POOL_SIZE` |

### Tests

- Files: `test_<module>.py`. Functions: `test_<what>_<when>_<expected>`, for example `test_order_with_no_items_is_rejected`.
- Fixtures describe the data: `order_with_two_items`, `expired_token`.

### Database

| Thing | Rule | Example |
| --- | --- | --- |
| Tables | snake_case, plural | `orders`, `order_items` |
| Columns | snake_case; times end `_at`; foreign keys end `_id` | `created_at`, `tenant_id` |
| Indexes | `ix_<table>_<columns>` | `ix_orders_tenant_id_status` |
| Unique constraints | `uq_<table>_<columns>` | `uq_orders_idempotency_key` |
| Migrations | `YYYYMMDD_HHMM_<what>` (automatic) | `20270104_1030_create_orders` |

### API

- Paths: lowercase plural nouns, kebab-case for several words, versioned: `/v1/orders`, `/v1/orders/{order_id}`.
- JSON fields: snake_case, the same names as in Python.
- Postman requests: `<METHOD> <what it tests>`, for example `POST create order`.

## Tests

| Layer | Folder | Rule |
| --- | --- | --- |
| Unit | `tests/unit/` | No network, no Docker. Ports replaced by small fakes |
| Integration | `tests/integration/` | Marked `@pytest.mark.integration`; real Postgres, model server and MCP server; fakes for what cannot run locally |
| Architecture | `tests/architecture/` | Import rules |
| API | `docs/api/` | One Postman request per scenario, with tests on status and body |

Every acceptance criterion has a test. Test data is synthetic. Coverage on new code stays at 80% or more.

## Git and review

- Branches: `main` and `dev`, no others. All work is committed to `dev` and pushed right away. `main` changes only when the person asks for it.
- Commits: Conventional Commits, with the part it touches as the scope: `feat(triage): sort messages`. Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`.
- One concern per commit.
- Reviewer checklist: tests cover the criteria, `make check` green, names follow this file, nothing from the "Do not" list in `CLAUDE.md`, `docs/spec.md` still true.
