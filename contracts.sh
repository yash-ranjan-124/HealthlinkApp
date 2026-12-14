#!/usr/bin/env bash
set -eo pipefail
PYTHONPATH=apps/api uv run python -m healthlink.main | apps/web/node_modules/.bin/openapi-typescript -o packages/contracts/api.d.ts
