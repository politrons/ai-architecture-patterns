#!/bin/sh
set -eu
cd "$(dirname "$0")"

# Keep a separate local key for this example. Git ignores .env.
if [ ! -e .env ]; then
    umask 077
    key=$(openssl rand -hex 32)
    printf 'LITELLM_MASTER_KEY=sk-%s\n' "$key" > .env
fi

# Run the HTTP gateway as a standalone CLI, outside the shared Python environment.
export DISABLE_ADMIN_UI=true LITELLM_LOCAL_MODEL_COST_MAP=True
exec uvx --with 'redisvl==0.35.0' --env-file .env --from 'litellm[proxy]==1.114.1' --python 3.14 \
    litellm --config config.yaml --host 127.0.0.1 --port 4106
