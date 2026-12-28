# group-support-bot

Reads a group chat shared by a client and our team, and replies to issues from the people it is told to serve. A local AI model sorts and answers the messages, and an MCP server gives it our data. Messages come from a simulated group on your laptop, or from WhatsApp.

**State:** a simulated group works: messages are saved, sorted into issue, suggestion or other, and issues from listed people get the solution of a known issue, or a “noted, a person will look” reply.

## Start here

| Read | For |
| --- | --- |
| `docs/spec.md` | What the service does, every design decision, and what is still open |
| `CLAUDE.md` | The workflow and rules for every change (for people and for Claude) |
| `docs/coding-standards.md` | How code is written and named |
| `docs/whatsapp-setup.md` | Connecting a real WhatsApp number, step by step |
| `docs/settings.md` | Every setting, its default and who sets it |
| `docs/ci.md` | What the CI pipeline runs |

## Local setup

Needs Docker Desktop, [uv](https://docs.astral.sh/uv/) and `make`. On Windows, use Git Bash. Python 3.15 is installed by uv if you don't have it.

```bash
make setup     # once: .env, virtual environment and dependencies, git hooks
make up        # bot, MCP server, model server, Postgres
make model     # once: downloads the model (3.3 GB)
make demo      # once: creates the simulated group and its known issues
make check     # lint, types, import rules, unit tests
make it        # integration tests against the stack
make smoke     # Postman collection against the API
make evaluate  # scores the model on made-up messages
make down      # stop everything, keep the data
```

The first `make up` downloads several GB of images. With an NVIDIA card, use `make up GPU=1`; otherwise the model runs on the processor, which is slower.

## Try the bot

Open http://localhost:8000/simulator, choose who you are and write a message. The label appears when the model has sorted it. As in WhatsApp, you can answer a message (its “Reply” button, or a double-click) and send a photo (the “Photo” button, paste, or drag and drop).

Who gets replies is set in `deploy/local/demo-group.json` with `gets_reply`. Change it, then run `make demo` again. Use made-up names only: the file is in git.

The bot answers from the known issues in `deploy/local/demo-known-issues.json`. Change them and run `make demo` again. For a real client, keep the list in `data/` and run `make known-issues known_issues=data/known-issues.json`; its `tenant_id` must be the one in the group's file. The client reads the solutions as they are, so keep internal details out.

The model stays in memory and uses about 6 GB while the stack runs. `make down` frees it.

For real WhatsApp messages, follow `docs/whatsapp-setup.md`.

Is everything running? Open http://localhost:8000/readyz. It names each part and says whether it is up.

Code quality, when you want it. SonarQube needs a lot of memory, so stop the stack first:

```bash
make down
make sonar-up  # starts SonarQube, creates the project, gate and token
make sonar     # analyse and wait for the quality gate
```

`make help` lists every command.

| Local service | Address | Login |
| --- | --- | --- |
| Bot | http://localhost:8000 | None yet |
| MCP server | http://localhost:8100/mcp | None yet |
| Model server (Ollama) | http://localhost:11434 | None |
| WhatsApp webhook, after `make whatsapp` | http://localhost:8200/webhooks/whatsapp | Only calls signed by Meta |
| SonarQube | http://localhost:9000 | `admin` / `SONAR_ADMIN_PASSWORD` from `.env` |
| Postgres | localhost:5432 | `group_support_bot` / `group-support-bot-local` |

These addresses work on your own machine only. If the bot stops at start-up with `service.start_failed`, the `setting_name` in that log line is the variable to fix in `.env` (compare with `.env.example`).

## Dependencies

- **Add one:** `uv add <package>` (or `uv add --dev <package>` for tools), then note it in `docs/decisions/`. Never edit `uv.lock` by hand.
- **Run anything in the environment:** `uv run <command>`.

## Working with Claude Code

Sessions start in plan mode: Claude reads and plans, and edits nothing until you approve the plan. The rules in `CLAUDE.md` load in every session, a hook adds the workflow and the matching skill to every message, and Claude cannot finish while `make check` fails on changed code. What Claude may read, run and edit is in `.claude/settings.json`. Skills live in `.claude/skills/`.
