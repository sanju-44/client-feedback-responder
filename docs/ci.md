# CI

Whoever owns the CI pipeline, this repository gives it one command:

```
make ci
```

## What `make ci` runs, in order

| Step | Command | Needs |
| --- | --- | --- |
| Lint, format check, types, import rules, unit tests with coverage | `make check` | Python 3.15, uv |
| Start the local stack | `make up` | Docker |
| Download the two models (3.6 GB, unless they are already there) | `make model` | The stack |
| Create the simulated group, and the index of its code | `make demo` | The stack |
| Apply migrations | `make migrate` | The stack |
| Models and migrations agree | `make db-check` | The stack |
| Integration tests | `make it` | The stack |
| API smoke tests (Postman collection) | `make smoke` | The stack |

`make evaluate` is not part of it: it takes minutes without a graphics card. Run it by hand when a prompt or the model changes.

Before `make ci`, the pipeline needs a `.env`: `cp .env.example .env` is enough. No secrets are needed for these steps.

No pipeline exists yet: who owns CI is still open, see `docs/spec.md`.

## Outputs the pipeline can publish

- `coverage.xml`: test coverage (Cobertura format), also read by SonarQube.
- The exit code: anything other than 0 means the build failed.

## SonarQube

If CI has its own SonarQube, it reads `sonar-project.properties` and `coverage.xml` from the repository root. The local quality gate (coverage at least 80%, duplication at most 3%, reliability, security and maintainability rating A) is created by `deploy/local/sonar-init.sh` and should be matched on the shared server.
