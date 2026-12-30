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
| `SUPPORT_MODEL_TIMEOUT_SECONDS` | number above 0 | `300` | Tuning | Longest one answer of the model may take, loading the model included |
| `SUPPORT_MODEL_CONTEXT_TOKENS` | whole number above 0 | `8192` | Tuning | How much text the model can take in at once. More needs more memory |
| `SUPPORT_TOOL_SERVER_URL` | text | none | Every environment | Address of the MCP server, without `/mcp` or a closing slash |
| `SUPPORT_TOOL_TIMEOUT_SECONDS` | number above 0 | `10` | Tuning | Longest one step of a call to the MCP server may take |
| `SUPPORT_READINESS_TIMEOUT_SECONDS` | number above 0 | `2` | Tuning | Longest `/readyz` waits for the model server and for the MCP server |
| `SUPPORT_MESSAGE_MAX_CHARACTERS` | whole number above 0 | `4096` | Tuning | Longest message accepted |
| `SUPPORT_MESSAGE_PAGE_SIZE` | whole number above 0 | `100` | Tuning | How many of the newest messages a group's list shows |
| `SUPPORT_IMAGE_MAX_BYTES` | whole number above 0 | `5242880` | Tuning | Largest image accepted, 5 MB as in WhatsApp |
| `SUPPORT_IMAGE_DESCRIPTION_MAX_TOKENS` | whole number above 0 | `160` | Tuning | How much the model may write about what an image shows. The rest is cut off |
| `SUPPORT_THREAD_MAX_MESSAGES` | whole number above 0 | `5` | Tuning | How many of the messages that a message answers are shown to the model |
| `SUPPORT_THREAD_MESSAGE_MAX_CHARACTERS` | whole number above 0 | `500` | Tuning | How much of each of them is shown. More needs more of `SUPPORT_MODEL_CONTEXT_TOKENS` |
| `SUPPORT_REPEATED_SOLUTION_DAYS` | whole number above 0 | `7` | Tuning | A person who reports the same known issue again within this time gets a person, not the same solution |
| `SUPPORT_CODE_MAX_FILES` | whole number above 0 | `4` | Tuning | How many files of a client's code the model reads together. With 6 instead of 4, it overlooked a rule in the one report tried, see decision 0010 |
| `SUPPORT_CODE_FILE_MAX_CHARACTERS` | whole number above 0 | `5000` | Tuning | How much of a file the model sees. Of a longer one, these are the fields and the methods that fit the report best. All files that it reads together have to fit into `SUPPORT_MODEL_CONTEXT_TOKENS` |
| `SUPPORT_CODE_EXPLANATION_MAX_TOKENS` | whole number above 0 | `200` | Tuning | Longest explanation for our team, and longest search. What the model writes beyond it is cut off |
| `SUPPORT_SORTING_MAX_ATTEMPTS` | whole number above 0 | `3` | Tuning | Failed attempts at sorting a message or sending a reply before a person is told |
| `SUPPORT_SORTING_RETRY_SECONDS` | number above 0 | `10` | Tuning | Wait after a failed attempt |
| `SUPPORT_WORKER_POLL_SECONDS` | number above 0 | `1` | Tuning | How often the worker looks for new messages when there are none |
| `SUPPORT_WHATSAPP_ACCESS_TOKEN` | text (secret) | not set | Every environment with WhatsApp | Lets the worker send replies. Without it, replies wait |
| `SUPPORT_WHATSAPP_APP_SECRET` | text (secret) | not set | Every environment with WhatsApp | Proves that a notification comes from Meta |
| `SUPPORT_WHATSAPP_VERIFY_TOKEN` | text (secret) | not set | Every environment with WhatsApp | A text we make up. Meta repeats it when the callback URL is entered |
| `SUPPORT_WHATSAPP_API_URL` | text | `https://graph.facebook.com/v27.0` | Tuning | Meta's API and its version |
| `SUPPORT_WHATSAPP_TIMEOUT_SECONDS` | number above 0 | `15` | Tuning | Longest that sending one reply may take |

## The MCP server

It has its own settings, in `src/support_tools/settings.py`, and is not given `.env`, so it never sees the bot's database password. Its own login can read the known issues, and read and write the index of the clients' code, nothing else. Locally they are set in the compose file.

| Variable | Type | Default | Set by | What it is |
| --- | --- | --- | --- | --- |
| `TOOLS_ALLOWED_HOSTS` | JSON list of text | `["localhost:*", "127.0.0.1:*"]` | Every environment | Names the MCP server may be called by. A call under any other name is refused |
| `TOOLS_DATABASE_URL` | text (secret) | none | Every environment | Postgres, with the login from `deploy/local/tools-role.sql` |
| `TOOLS_DATABASE_TIMEOUT_SECONDS` | number above 0 | `5` | Tuning | Longest one connect or one query may take |
| `TOOLS_KNOWN_ISSUE_LIMIT` | whole number above 0 | `10` | Tuning | How many known issues the model may choose from. More makes a reply slower |
| `TOOLS_CODE_FOLDER_BY_TENANT` | JSON object | `{}` | Every environment with a client's code | Where the code of each client is, in Java, Python or JavaScript (the endings of the files tell which), such as `{"ten_demo": "/code/java"}`. `make code-index` puts it into the index. The server does not start when a folder is missing. A client that is not listed gets no code check |
| `TOOLS_CODE_CHUNK_MAX_CHARACTERS` | whole number above 0 | `4000` | Tuning | Longest piece of code that gets one embedding. A longer method becomes several. It has to fit into `TOOLS_EMBEDDING_CONTEXT_TOKENS` |
| `TOOLS_EMBEDDING_MODEL_URL` | text | none | Every environment | Address of the server of the embedding model (Ollama), without a closing slash |
| `TOOLS_EMBEDDING_MODEL_NAME` | text | none | Every environment | The model that finds code by its meaning. `make model` downloads the one in the compose file. Another one may need a migration, see decision 0010 |
| `TOOLS_EMBEDDING_CONTEXT_TOKENS` | whole number above 0 | `2048` | Tuning | How much this model reads at once. What is beyond it is left out |
| `TOOLS_EMBEDDING_TIMEOUT_SECONDS` | number above 0 | `60` | Tuning | Longest one call of this model may take. The bot waits for a search at most `SUPPORT_TOOL_TIMEOUT_SECONDS` |
