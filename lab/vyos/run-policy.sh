#!/bin/sh
set -eu
# Run only the isolated dual-stack routing-policy campaign.
exec sh "$(dirname -- "$0")/run.sh" policy
