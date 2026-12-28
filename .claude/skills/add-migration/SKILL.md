---
name: add-migration
description: Use for any database change in group-support-bot, such as a new table, column, index, constraint, Alembic migration, or a change to SQLAlchemy models or a repository's storage.
---

# Add a migration

The `implement-change` workflow still applies: plan and approval come first. These are the database-specific steps.

## Plan must answer

- The table and columns, named by the database rules in `docs/coding-standards.md`.
- Whether it is backward compatible with the code already running (add first, remove later).
- The downgrade.

## Steps

1. Change the model in `src/group_support_bot/adapters/db/models.py`. Every tenant-owned table has `tenant_id`.
2. With the stack up (`make up`), generate the draft: `make migration name=<what_changes>`.
3. Read the generated file and fix it. Autogenerate misses renames, data moves and some type changes.
4. Make `downgrade()` undo exactly what `upgrade()` does.
5. Apply and test the round trip: `make migrate`, then `uv run alembic downgrade -1`, then `make migrate` again.
6. `make db-check` must pass: models and migrations agree.
7. Update or add the repository in `adapters/` (it returns Pydantic models, filters by `tenant_id`) and its integration test.
8. Never edit a migration that has been applied anywhere else. Write a new one.
