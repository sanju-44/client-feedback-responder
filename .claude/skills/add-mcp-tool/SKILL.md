---
name: add-mcp-tool
description: Use when adding or changing a data tool on the MCP server of group-support-bot, such as a new lookup the model can call, a new outside service behind a tool, or a changed tool name, description, input or output.
---

# Add or change an MCP tool

The `implement-change` workflow still applies: plan and approval come first. These are the tool-specific steps.

## Plan must answer

- Which question from the chat the tool answers, with two or three example messages.
- The tool's name (verb first, snake_case), its description, its inputs and its output.
- Which outside service it calls, how it logs in there, and what it does when that service is down or has no data.
- What the client may see. The chat includes people from the client, so internal details must not be in the output.

## Rules

- **The model never chooses the client.** `tenant_id` is not an input the model can fill in. The bot's own code sends it with the call, and the tool limits every lookup to it.
- **Tools only read.** A tool that changes something needs its own decision in `docs/decisions/` first.
- **Small and plain.** The model is small: few inputs, short names, a one-line description, a short output. Do not add a tool that overlaps with an existing one.
- "No data found" is a normal answer, not an error. The bot then says that a person will look.

## Steps

1. **Tool:** a typed function in `src/support_tools/tools/<name>.py`, registered in `src/support_tools/server.py`.
2. **Outside service:** one client file per service in `src/support_tools/clients/`, with a time limit, and a fake that is the local default.
3. **Settings:** `TOOLS_` variables in `src/support_tools/settings.py`, `docs/settings.md` and the `mcp` service of the compose file. Secrets never go in the compose file.
4. **Tests:** the tool with a fake client: data found, no data, service down, and a lookup for another `tenant_id` that must find nothing.
5. Update the tool table in `docs/spec.md`.
