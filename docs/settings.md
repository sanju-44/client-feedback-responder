# Settings

Every setting of the service, as one table. Each environment's configuration is built from it. The code is `src/group_support_bot/shared/settings.py`; `.env.example` holds the local values.

## Rules

- One set of `SUPPORT_` environment variables per environment. There are no profile files.
- An environment variable wins over the same name in `.env`. `.env` is for local development only.
- A `SUPPORT_` variable that matches no setting stops the service at start-up, so a mistyped name is found at deploy. Variables without the prefix are untouched.
- A missing or invalid setting stops the service and logs `service.start_failed` with `setting_name`. The value is never logged.
- An empty value counts as not set.
- Secrets come from a secrets manager as ordinary environment variables, never from a file in the repository.
- Add a setting together with the first code that reads it, here, in `.env.example` and in `tests/conftest.py` if it has no default.

## The bot

| Variable | Type | Default | Set by | What it is |
| --- | --- | --- | --- | --- |
| `SUPPORT_ENVIRONMENT` | `local`, `staging`, `production` | `local` | Every deployed environment | Which environment this is |
| `SUPPORT_LOG_LEVEL` | `INFO`, `WARNING`, `ERROR` | `INFO` | Tuning | Lowest log level written |
| `SUPPORT_DATABASE_URL` | text (secret) | none | Every environment | Postgres connection |
| `SUPPORT_DATABASE_POOL_SIZE` | whole number above 0 | `5` | Tuning | Database connections kept per container |
| `SUPPORT_DATABASE_TIMEOUT_SECONDS` | number above 0 | `5` | Tuning | Longest one connect, one statement or one wait for a free connection may take. Migrations have no limit |
| `SUPPORT_MODEL_URL` | text | none | Every environment | Address of the model server (Ollama), without a closing slash |
| `SUPPORT_MODEL_NAME` | text | `qwen3.5:4b` | Tuning | The model to use. `make model` downloads it |
| `SUPPORT_MODEL_TIMEOUT_SECONDS` | number above 0 | `120` | Tuning | Longest one answer of the model may take, loading the model included |
| `SUPPORT_MODEL_CONTEXT_TOKENS` | whole number above 0 | `8192` | Tuning | How much text the model can take in at once. More needs more memory |
| `SUPPORT_TOOL_SERVER_URL` | text | none | Every environment | Address of the MCP server, without `/mcp` or a closing slash |
| `SUPPORT_READINESS_TIMEOUT_SECONDS` | number above 0 | `2` | Tuning | Longest `/readyz` waits for the model server and for the MCP server |
| `SUPPORT_MESSAGE_MAX_CHARACTERS` | whole number above 0 | `4096` | Tuning | Longest message accepted |
| `SUPPORT_MESSAGE_PAGE_SIZE` | whole number above 0 | `100` | Tuning | How many of the newest messages a group's list shows |
| `SUPPORT_SORTING_MAX_ATTEMPTS` | whole number above 0 | `3` | Tuning | Failed attempts before a message is flagged for a person |
| `SUPPORT_SORTING_RETRY_SECONDS` | number above 0 | `10` | Tuning | Wait after a failed attempt |
| `SUPPORT_WORKER_POLL_SECONDS` | number above 0 | `1` | Tuning | How often the worker looks for new messages when there are none |

## The MCP server

It has its own settings, in `src/support_tools/settings.py`, and is not given `.env`, so it never sees the bot's database password. Locally they are set in the compose file.

| Variable | Type | Default | Set by | What it is |
| --- | --- | --- | --- | --- |
| `TOOLS_ALLOWED_HOSTS` | JSON list of text | `["localhost:*", "127.0.0.1:*"]` | Every environment | Names the MCP server may be called by. A call under any other name is refused |
