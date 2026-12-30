# 0001: Stack and structure

Date: 2026-12-28. Status: accepted.

## Decision

- One Python 3.15 service, a modular monolith: modules that never import each other, run by a plain orchestrator in `pipeline/`. The steps are intake, triage, lookup and reply.
- FastAPI for the API. Pydantic v2 for every data shape and for settings.
- Postgres with SQLAlchemy 2 (async) and Alembic migrations.
- Qwen 3.5 4B as the local model, served by Ollama.
- An MCP server in this repository (`src/support_tools/`), in its own container, for the data tools.
- uv, ruff, mypy (strict), import-linter, pytest and SonarQube for quality.
- Everything runs in Docker locally: bot, MCP server, model server, Postgres, and SonarQube on demand.

## Why

- A monolith is the simplest thing to build, run and debug with a small team; the import rules keep it modular.
- Alembic reads the same SQLAlchemy models the code uses, so the repository stays on one toolchain.
- **Python 3.15** is the latest stable version, as asked. Every package used has a ready-made build for it on Windows and Linux.
- **A simulated group first.** WhatsApp's official Groups API needs an Official Business Account and allows at most 8 participants, who join by invite link. A simulator lets the work start without one. It also keeps the steps free of anything WhatsApp-specific, because the input may change.
- **Official API, not an unofficial WhatsApp Web library:** those break WhatsApp's terms, and the number can be banned.
- **MCP server apart but in the same repository:** one command starts everything, and it can move out later. The bot calls it over the network and may not import it.
- **Replies to issues only.** Suggestions and other messages are saved with their label and get no reply.
- **Several clients, kept apart from the start:** adding `tenant_id` later would mean changing every table and query.
- **Text first, images later.** The model can read images, so the message format must leave room for them.

## Left out

- LocalStack: no AWS service is used.
- Keycloak: nobody outside this laptop calls the service yet, so the ports are open on this laptop only. A login is needed before that changes.
- The ticket ID check on commits: there is no ticket tracker yet.

## Notes

- Ollama runs the model on the processor by default. `make up GPU=1` uses an NVIDIA card.
- `make up GPU=windows` uses Ollama on Windows instead of the container, because Docker on Windows gives containers NVIDIA cards only. It is the one part that then runs outside Docker.
- The model sits in the external volume `group-support-bot-models`, so `make reset` does not delete it.
- SonarQube needs a lot of memory. On a laptop, stop the stack before starting it.

## Dependency log

Add one line per dependency added later: date, package, why.

| Date | Package | Why |
| --- | --- | --- |
| 2026-12-28 | httpx | Calls the model server and the MCP server (was a test tool only) |
| 2026-12-28 | mcp | The official MCP library, for the MCP server and later for the bot's calls to it |
| 2026-12-29 | langgraph | Runs the loop that looks in the client's code, see 0008 |
| 2026-12-29 | langsmith | Comes with langgraph. Named here because our code uses it to switch its reporting off |
| 2026-12-29 | tree-sitter | Splits code into its methods, see 0009 |
| 2026-12-29 | tree-sitter-java | What tree-sitter needs to read Java |
| 2026-12-29 | pgvector | The column type for embeddings, see 0010 |
| 2026-12-30 | tree-sitter-python, tree-sitter-javascript | The same for Python and JavaScript, see 0011 |
