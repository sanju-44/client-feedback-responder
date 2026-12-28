#!/usr/bin/env bash
# Prepares the local SonarQube: admin password, project, quality gate and an analysis token.
# Safe to run again: it skips whatever is already done. The token is written to .env only.
set -euo pipefail

SONAR_URL="http://localhost:9000"
PROJECT_KEY="group-support-bot"
GATE_NAME="group-support-bot"
ENV_FILE=".env"

# shellcheck disable=SC1090
. "./$ENV_FILE"
: "${SONAR_ADMIN_PASSWORD:?Set SONAR_ADMIN_PASSWORD in .env}"
ADMIN="admin:${SONAR_ADMIN_PASSWORD}"

echo "Waiting for SonarQube (first start takes 1 to 3 minutes)..."
until curl -sf "$SONAR_URL/api/system/status" | grep -q '"status":"UP"'; do sleep 5; done

# 1. Replace the default admin password, once.
if curl -sf -u admin:admin "$SONAR_URL/api/authentication/validate" | grep -q '"valid":true'; then
  curl -sf -u admin:admin -X POST "$SONAR_URL/api/users/change_password" \
    -d "login=admin" -d "previousPassword=admin" -d "password=${SONAR_ADMIN_PASSWORD}"
  echo "Admin password set from .env"
fi

# 2. The project.
if ! curl -sf -u "$ADMIN" "$SONAR_URL/api/projects/search?projects=$PROJECT_KEY" | grep -q "\"key\":\"$PROJECT_KEY\""; then
  curl -sf -u "$ADMIN" -X POST "$SONAR_URL/api/projects/create" \
    -d "project=$PROJECT_KEY" -d "name=$PROJECT_KEY" > /dev/null
  echo "Project created"
fi

# 3. The quality gate: no bugs, vulnerabilities or code smells above A, duplication <= 3%, coverage >= 80%.
if ! curl -sf -u "$ADMIN" "$SONAR_URL/api/qualitygates/show?name=$GATE_NAME" > /dev/null; then
  curl -sf -u "$ADMIN" -X POST "$SONAR_URL/api/qualitygates/create" -d "name=$GATE_NAME" > /dev/null
  add_condition() {
    curl -sf -u "$ADMIN" -X POST "$SONAR_URL/api/qualitygates/create_condition" \
      -d "gateName=$GATE_NAME" -d "metric=$1" -d "op=$2" -d "error=$3" > /dev/null
  }
  add_condition coverage LT 80
  add_condition duplicated_lines_density GT 3
  add_condition reliability_rating GT 1
  add_condition security_rating GT 1
  add_condition sqale_rating GT 1
  echo "Quality gate created"
fi
curl -sf -u "$ADMIN" -X POST "$SONAR_URL/api/qualitygates/select" \
  -d "gateName=$GATE_NAME" -d "projectKey=$PROJECT_KEY" > /dev/null

# 4. An analysis token, unless .env already holds a valid one.
if [ -n "${SONAR_TOKEN:-}" ] && curl -sf -u "${SONAR_TOKEN}:" "$SONAR_URL/api/authentication/validate" | grep -q '"valid":true'; then
  echo "Existing SONAR_TOKEN is valid"
else
  token=$(curl -sf -u "$ADMIN" -X POST "$SONAR_URL/api/user_tokens/generate" \
    -d "name=local-$(date +%s)" -d "type=PROJECT_ANALYSIS_TOKEN" -d "projectKey=$PROJECT_KEY" \
    | sed -E 's/.*"token":"([^"]+)".*/\1/')
  if grep -q '^SONAR_TOKEN=' "$ENV_FILE"; then
    sed -i.bak "s|^SONAR_TOKEN=.*|SONAR_TOKEN=${token}|" "$ENV_FILE" && rm -f "$ENV_FILE.bak"
  else
    echo "SONAR_TOKEN=${token}" >> "$ENV_FILE"
  fi
  echo "New analysis token written to .env"
fi

echo "SonarQube ready at $SONAR_URL (login admin / SONAR_ADMIN_PASSWORD). Run: make sonar"
