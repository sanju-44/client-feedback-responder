---
name: add-api-endpoint
description: Use when adding or changing an HTTP endpoint, route, request or response in group-support-bot, such as a new /v1 path, a new query parameter, or a changed status code. Covers controller, schema, service, error mapping, tests and the Postman collection.
---

# Add or change an API endpoint

The `implement-change` workflow still applies: plan and approval come first. These are the endpoint-specific steps.

## Plan must answer

- Method and path (lowercase plural nouns, versioned: `/v1/...`).
- Request and response schemas, and every status code with its reason code.
- Which service function it calls. One endpoint calls one service function.
- Whether it changes an existing response: a breaking change needs a new version, not an edit.

## Steps

1. **Schema:** request and response models in `app/schemas.py`. Do not expose internal contracts directly.
2. **Service:** the logic in `modules/<module>/api.py`. It must not import FastAPI.
3. **Controller:** a thin route in `app/routes/<resource>.py`: read the request, work out the client (`tenant_id`) from the chat group, call the service, return the schema. Register the router in `app/main.py`.
4. **Errors:** map new errors in `app/errors.py` only.
5. **Tests:** unit tests for the service with fakes; a route test with FastAPI's `TestClient` for each status code; an integration test if it touches the stack.
6. **Postman:** one request per scenario in `docs/api/group-support-bot.postman_collection.json`, named `<METHOD> <what it tests>`, with tests on status and body. Run `make smoke`.
7. Update the API section of `docs/spec.md`.
