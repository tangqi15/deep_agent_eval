#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./.env
port=${1:-4000}
if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "端口 $port 已有服务在运行。请先停止原代理，或指定其他端口。" >&2
    exit 1
fi

export PATH="$PWD/.venv/bin:$PATH"
export PRISMA_BINARY_CACHE_DIR="$PWD/.venv/prisma-cache"
export PRISMA_OFFLINE_MODE=true
export PRISMA_CLI_PATH="$PRISMA_BINARY_CACHE_DIR/node_modules/.bin/prisma"
export LITELLM_MIGRATION_DIR="$PWD/.venv/litellm-migrations"
export NPM_CONFIG_CACHE="$PWD/.venv/npm-cache"

project_setting() {
    .venv/bin/python -m dotenv -f ../.env get "$1"
}

LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY:-$(project_setting ANTHROPIC_API_KEY)}
OPENAI_API_KEY=${OPENAI_API_KEY:-${TEST_OPENAI_KEY:-$(project_setting OPENAI_API_KEY)}}
OPENAI_BASE_URL=${OPENAI_BASE_URL:-$(project_setting OPENAI_BASE_URL)}
export LITELLM_MASTER_KEY OPENAI_API_KEY OPENAI_BASE_URL

exec .venv/bin/python -m litellm.proxy.proxy_cli \
    --host 127.0.0.1 --port "$port" --model openai/gpt-6.1-sol
