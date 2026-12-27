#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
    echo "Usage: lab/eos/peer/run.sh OWNED_CONTAINER_ID" >&2
    exit 2
fi
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$script_dir/invoke.py" "$1"
