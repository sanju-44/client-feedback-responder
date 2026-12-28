# One-word commands for everything. Run `make help` to list them.
# GPU=1 runs the model on an NVIDIA card: make up GPU=1
COMPOSE := docker compose -f deploy/local/docker-compose.yml $(if $(GPU),-f deploy/local/docker-compose.gpu.yml) --project-directory . --env-file .env
MODELS_VOLUME := group-support-bot-models
NETWORK := group-support-bot_default

CODE := src tests migrations evaluation

.DEFAULT_GOAL := help
.PHONY: help setup up model demo evaluate down reset logs fmt lint types imports test check it migrate migration db-check smoke sonar-up sonar ci

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-12s %s\n", $$1, $$2}'

setup: ## First-time setup: .env, dependencies, git hooks
	@test -f .env || cp .env.example .env
	uv sync
	uv run pre-commit install

# ---------- local stack ----------
# On Windows a VS Code terminal starts in `c:\...` but Compose names the Dockerfile `C:\...`;
# Buildx compares the two as text and refuses the build, so its file check is off for this build.
up: ## Start the local stack (bot, MCP server, model server, Postgres)
	@docker volume create $(MODELS_VOLUME) > /dev/null
	BUILDX_BAKE_ENTITLEMENTS_FS=0 $(COMPOSE) up -d --build --wait

model: ## Download the model, once (needs `make up`)
	@. ./.env && $(COMPOSE) exec ollama ollama pull "$$SUPPORT_MODEL_NAME"

demo: ## Create or update the simulated group (needs `make up`)
	uv run python -m group_support_bot.app.load_group deploy/local/demo-group.json
	@echo "Open http://localhost:8000/simulator"

down: ## Stop the local stack, keep data
	$(COMPOSE) --profile quality down

reset: ## Stop the local stack and delete all local data, except the model
	$(COMPOSE) --profile quality down -v

logs: ## Follow the logs of the API and the worker
	$(COMPOSE) logs -f api worker

# ---------- code checks (no Docker needed) ----------
fmt: ## Format and auto-fix
	uv run ruff format $(CODE)
	uv run ruff check --fix $(CODE)

lint: ## Lint and format check
	uv run ruff check $(CODE)
	uv run ruff format --check $(CODE)

types: ## Type check
	uv run mypy

imports: ## Architecture rules
	uv run lint-imports

test: ## Unit and architecture tests with coverage
	uv run pytest --cov --cov-report=term-missing --cov-report=xml

check: lint types imports test ## Everything that must pass before "done"

# ---------- checks that need the local stack ----------
it: ## Integration tests (needs `make up`)
	uv run pytest -m integration

migrate: ## Apply migrations to the local database
	uv run alembic upgrade head

migration: ## New migration draft: make migration name=create_orders
	@test -n "$(name)" || (echo "usage: make migration name=<what_changes>" && exit 1)
	uv run alembic revision --autogenerate -m "$(name)"

db-check: ## Fail if models and migrations disagree (needs `make up`)
	uv run alembic check

smoke: ## Run the Postman collection against the local API (needs `make up`)
	uv run python -m group_support_bot.app.load_group docs/api/smoke-group.json
	docker run --rm --network $(NETWORK) -v "$(CURDIR)/docs/api:/etc/newman" postman/newman:alpine \
		run group-support-bot.postman_collection.json -e local.postman_environment.json \
		--env-var baseUrl=http://api:8000

evaluate: ## Score the model on made-up messages, about 4 minutes on a processor (needs `make up` and `make model`)
	uv run python evaluation/score_triage.py

# ---------- code quality ----------
sonar-up: ## Start SonarQube and create the project, gate and token
	$(COMPOSE) --profile quality up -d sonarqube sonar-db
	bash ./deploy/local/sonar-init.sh

sonar: test ## Analyse the code in SonarQube and wait for the quality gate
	@. ./.env && test -n "$$SONAR_TOKEN" || (echo "No SONAR_TOKEN in .env: run make sonar-up first" && exit 1)
	@. ./.env && docker run --rm --network $(NETWORK) \
		-e SONAR_HOST_URL=http://sonarqube:9000 -e SONAR_TOKEN="$$SONAR_TOKEN" \
		-v "$(CURDIR):/usr/src" sonarsource/sonar-scanner-cli

# ---------- the one command CI runs ----------
ci: check up model migrate db-check it smoke ## Full pipeline, see docs/ci.md
