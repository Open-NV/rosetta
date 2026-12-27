#!/bin/sh
set -eu
# Boot the same image and use the same isolated resources as the first run.
exec sh "$(dirname -- "$0")/run.sh" extra
