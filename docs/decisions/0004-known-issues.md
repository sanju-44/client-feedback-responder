# 0004: Answers from known issues

Date: 2026-12-28. Status: accepted.

## Decision

- **The first data source is a list of known issues in our own database**, one list per client, each issue with its solution. It needs no outside system. Jira or another source can be added later as another tool.
- **The model picks, it does not write.** It gets the report and the numbered problems, and answers with one number or `none`. The bot sends the stored solution word for word.
- **The bot's code calls the tool, not the model.** With one tool there is nothing to choose, and it saves a model call. This changes when there are several tools.
- **The client is sent beside the tool's inputs**, in the call's `_meta`, so it is not in the description that a model would see and cannot be set by one.
- **The MCP server has a database login of its own** that can read `known_issues` and nothing else.
- **A person never gets the same solution twice within `SUPPORT_REPEATED_SOLUTION_DAYS`.** The second report goes to a person.
- **When the lookup fails, the message is noted and flagged at once.** It is not tried again: the sender should not wait, and a person looks anyway.
- **The model stays in memory** (`OLLAMA_KEEP_ALIVE`). It uses about 6 GB, but loading it again took 95 seconds on a laptop that was short of memory. Since 2026-12-29, earlier prompts may take 1 GB on top instead of 8, and all of it together about 5 GB. The model still reuses its instructions for every message, so this costs no time.

## Why

- A 4-billion-parameter model that writes free text would invent solutions. A picked number can be wrong, but the text behind it is always one of ours.
- A wrong solution is worse than none, so the model is told to prefer `none`, and half of the scored examples only look like a known issue.

## Consequences

- The model sees at most `TOOLS_KNOWN_ISSUE_LIMIT` problems, those that share the most words with the report first. With a much longer list, a problem told in other words may be missed. Search by meaning is the next step then.
- Solutions go to the client as they are, so whoever writes them must keep internal details out.
