#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

DOMAIN_API="${DOMAIN_API:-api.example.com}"
DOMAIN_ADMIN="${DOMAIN_ADMIN:-admin.example.com}"
DOMAIN_H5="${DOMAIN_H5:-m.example.com}"

SERVER_BACKEND_DIR="${SERVER_BACKEND_DIR:-/srv/youzan-backend}"
SERVER_ADMIN_DIR="${SERVER_ADMIN_DIR:-/var/www/youzan-admin}"
SERVER_H5_DIR="${SERVER_H5_DIR:-/var/www/youzan-storefront}"

PYTHON_BIN="${PYTHON_BIN:-python3}"
PIP_BIN="${PIP_BIN:-pip3}"
NPM_BIN="${NPM_BIN:-npm}"

BACKEND_ENV_FILE="${BACKEND_ENV_FILE:-${SERVER_BACKEND_DIR}/.env}"
ADMIN_ENV_FILE="${ADMIN_ENV_FILE:-${PROJECT_ROOT}/frontend/admin/.env.production}"

usage() {
  cat <<EOF
Usage:
  bash deploy.sh <command>

Commands:
  backend-env      Generate backend .env from template
  admin-env        Generate admin .env.production from template
  backend          Deploy backend code and dependencies
  admin            Build and deploy admin static files
  h5               Build and deploy exported storefront H5
  all              Run backend + admin

Optional environment variables:
  DOMAIN_API, DOMAIN_ADMIN, DOMAIN_H5
  SERVER_BACKEND_DIR, SERVER_ADMIN_DIR, SERVER_H5_DIR
  BACKEND_ENV_FILE, ADMIN_ENV_FILE
  STOREFRONT_EXPORT_DIR  Default: ${PROJECT_ROOT}/frontend/storefront

Examples:
  DOMAIN_API=api.shop.com DOMAIN_ADMIN=admin.shop.com bash deploy.sh backend-env
  DOMAIN_API=api.shop.com bash deploy.sh admin
  STOREFRONT_EXPORT_DIR=/tmp/youzan-client bash deploy.sh h5
EOF
}

replace_domains() {
  local input_file="$1"
  local output_file="$2"
  sed \
    -e "s/api\.example\.com/${DOMAIN_API//\//\\/}/g" \
    -e "s/admin\.example\.com/${DOMAIN_ADMIN//\//\\/}/g" \
    -e "s/m\.example\.com/${DOMAIN_H5//\//\\/}/g" \
    "$input_file" > "$output_file"
}

ensure_dir() {
  mkdir -p "$1"
}

generate_backend_env() {
  ensure_dir "$(dirname "$BACKEND_ENV_FILE")"
  replace_domains "${SCRIPT_DIR}/backend.env.example" "$BACKEND_ENV_FILE"
  echo "Generated backend env: $BACKEND_ENV_FILE"
}

generate_admin_env() {
  ensure_dir "$(dirname "$ADMIN_ENV_FILE")"
  replace_domains "${SCRIPT_DIR}/admin.env.example" "$ADMIN_ENV_FILE"
  echo "Generated admin env: $ADMIN_ENV_FILE"
}

deploy_backend() {
  ensure_dir "$SERVER_BACKEND_DIR"
  rsync -av --delete \
    --exclude ".git" \
    --exclude "node_modules" \
    --exclude "dist" \
    --exclude ".venv" \
    "${PROJECT_ROOT}/" "${SERVER_BACKEND_DIR}/"

  cd "$SERVER_BACKEND_DIR"

  if [[ ! -d ".venv" ]]; then
    "$PYTHON_BIN" -m venv .venv
  fi

  . ".venv/bin/activate"
  "$PIP_BIN" install --upgrade pip
  if [[ -f "requirements.txt" ]]; then
    "$PIP_BIN" install -r requirements.txt
  fi

  python -m alembic upgrade head
  sudo systemctl daemon-reload
  sudo systemctl enable youzan-api.service
  sudo systemctl restart youzan-api.service
  echo "Backend deployed to ${SERVER_BACKEND_DIR}"
}

deploy_admin() {
  generate_admin_env
  cd "${PROJECT_ROOT}/frontend/admin"
  "$NPM_BIN" install
  "$NPM_BIN" run build
  ensure_dir "$SERVER_ADMIN_DIR"
  rsync -av --delete "./dist/" "${SERVER_ADMIN_DIR}/"
  echo "Admin deployed to ${SERVER_ADMIN_DIR}"
}

deploy_h5() {
  local storefront_dir="${STOREFRONT_EXPORT_DIR:-${PROJECT_ROOT}/frontend/storefront}"
  cd "$storefront_dir"
  "$NPM_BIN" install
  "$NPM_BIN" run build:h5
  ensure_dir "$SERVER_H5_DIR"
  rsync -av --delete "./dist/build/h5/" "${SERVER_H5_DIR}/"
  echo "Storefront H5 deployed to ${SERVER_H5_DIR}"
}

command="${1:-}"

case "$command" in
  backend-env)
    generate_backend_env
    ;;
  admin-env)
    generate_admin_env
    ;;
  backend)
    deploy_backend
    ;;
  admin)
    deploy_admin
    ;;
  h5)
    deploy_h5
    ;;
  all)
    deploy_backend
    deploy_admin
    ;;
  *)
    usage
    exit 1
    ;;
esac
