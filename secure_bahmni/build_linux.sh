#!/usr/bin/env bash
# Convenience wrapper; works from any folder.
exec "$(cd "$(dirname "$0")" && pwd)/packaging/build_local.sh" "$@"
