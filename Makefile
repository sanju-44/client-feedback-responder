# One-word commands for everything. Run `make help` to list them.

# From PowerShell or the Command Prompt, make would use cmd.exe, which cannot run these commands.
# Git for Windows brings the right shell. The short path avoids the space in its folder's name.
GIT_SHELL := C:/PROGRA~1/Git/bin/sh.exe
ifeq ($(OS),Windows_NT)
ifneq ($(wildcard $(GIT_SHELL)),)
SHELL := $(GIT_SHELL)
endif
endif

# GPU=1 runs the model on an NVIDIA card: make up GPU=1
# GPU=windows runs it in Ollama on Windows, for a graphics chip that Docker cannot use.
MODEL_ON_WINDOWS := $(filter windows,$(GPU))
GPU_FILE := deploy/local/docker-compose.gpu$(if $(MODEL_ON_WINDOWS),-windows).yml
COMPOSE := docker compose -f deploy/local/docker-compose.yml $(if $(GPU),-f $(GPU_FILE)) --project-directory . --env-file .env
OLLAMA := $(if $(MODEL_ON_WINDOWS),ollama,$(COMPOSE) exec ollama ollama)
MODELS_VOLUME := group-support-bot-models
NETWORK := group-support-bot_default
# After the migrations, which `up` runs: the MCP server's own database login.
TOOLS_ROLE := $(COMPOSE) exec -T postgres psql -q -v ON_ERROR_STOP=1 -U group_support_bot -d group_support_bot < deploy/local/tools-role.sql
known_issues ?= deploy/local/demo-known-issues.json

CODE := src tests migrations evaluation

.DEFAULT_GOAL := help
.PHONY: help setup up model demo known-issues code-index whatsapp-group whatsapp tunnel tunnel-address tunnel-down evaluate down reset logs fmt lint types imports test check it migrate migration db-check smoke sonar-up sonar ci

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
	@$(TOOLS_ROLE)

model: ## Download the two models, once (needs `make up`)
	@. ./.env && $(OLLAMA) pull "$$SUPPORT_MODEL_NAME"
	@$(OLLAMA) pull "$$($(COMPOSE) exec -T mcp printenv TOOLS_EMBEDDING_MODEL_NAME)"

demo: ## Create or update the simulated group (needs `make up`)
	uv run python -m group_support_bot.app.load_group deploy/local/demo-group.json
	@$(MAKE) --no-print-directory known-issues
	@$(MAKE) --no-print-directory code-index
	@echo "Open http://localhost:8000/simulator"

known-issues: ## Replace a client's known issues: make known-issues known_issues=data/known-issues.json
	uv run python -m group_support_bot.app.load_known_issues $(known_issues)

code-index: ## Update the index of the clients' code, each time that code changed (needs `make demo`)
	$(COMPOSE) exec -T mcp python -m support_tools.index_code

# ---------- WhatsApp, see docs/whatsapp-setup.md ----------
whatsapp-group: ## Create or update the WhatsApp chat from data/whatsapp-group.json
	uv run python -m group_support_bot.app.load_group data/whatsapp-group.json

whatsapp: ## Start the stack with the WhatsApp webhook (needs the SUPPORT_WHATSAPP_ secrets in .env)
	@docker volume create $(MODELS_VOLUME) > /dev/null
	BUILDX_BAKE_ENTITLEMENTS_FS=0 $(COMPOSE) --profile whatsapp up -d --build --wait
	@$(TOOLS_ROLE)

tunnel: ## Open the webhook to the internet and show its address (needs `make whatsapp`)
	$(COMPOSE) --profile whatsapp --profile tunnel up -d --no-deps --force-recreate tunnel
	@$(MAKE) --no-print-directory tunnel-address

tunnel-address: ## Show the webhook's public address, once the tunnel is connected
	@for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do \
		if docker logs group-support-bot-tunnel-1 2>&1 | grep -q 'Registered tunnel connection'; then \
			address=$$(docker logs group-support-bot-tunnel-1 2>&1 | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1); \
			echo "Callback URL for Meta: $$address/webhooks/whatsapp"; \
			exit 0; \
		fi; \
		sleep 2; \
	done; \
	echo "The tunnel is not connected. This network may block port 7844, see docs/whatsapp-setup.md."; \
	exit 1

tunnel-down: ## Close the address again
	$(COMPOSE) --profile whatsapp --profile tunnel rm --stop --force tunnel

down: ## Stop the local stack, keep data
	$(COMPOSE) --profile '*' down

reset: ## Stop the local stack and delete all local data, except the model
	$(COMPOSE) --profile '*' down -v

logs: ## Follow the logs of the API and the worker
	$(COMPOSE) --profile whatsapp logs -f api worker whatsapp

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
it: ## Integration tests (needs `make up` and `make demo`)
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

evaluate: ## Score the model on made-up messages, about 40 minutes on a processor (needs `make up` and `make model`)
	uv run python evaluation/score_triage.py
	uv run python evaluation/score_lookup.py
	uv run python evaluation/score_code.py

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
ci: check up model demo migrate db-check it smoke ## Full pipeline, see docs/ci.md
