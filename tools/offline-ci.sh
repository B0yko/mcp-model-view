#!/usr/bin/env bash
# Run inside the new network namespace as root, then permanently drop to the runner uid.
set -euo pipefail
ip link set lo up
user=$1
path=$2
home=$3
shift 3
exec sudo -u "$user" env PATH="$PWD/.venv/bin:$path" HOME="$home" CI=true MODEL_VIEW_DISPOSABLE=1 bash -ceu '
  .venv/bin/pytest -q
  exec .venv/bin/python tools/ci_clients.py measure "$@"
' _ "$@"
