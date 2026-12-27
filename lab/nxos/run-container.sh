#!/bin/sh
set -eu

IMAGE=/inputs/nexus9300v64-lite.10.7.1.qcow2
EXPECTED=7de870ef75957b68a73bf14dffa9343cfb25b3af06878e4983f9bd3a5a870cb8853fcdaef7e4f5c17123479adfb166247ad174f94ab23e531874c0dca7fa7d55
actual=$(sha512sum "$IMAGE" | cut -d ' ' -f 1)
if [ "$actual" != "$EXPECTED" ]; then
  echo "NX-OS image digest mismatch" >&2
  exit 2
fi
chmod a-w "$IMAGE"

CAPTURE=/opt/nxos-lab/nxos-capture.txt
STATUS=/opt/nxos-lab/nxos-status.txt
rm -f "$CAPTURE"
umask 077
: > "$STATUS"
chmod 600 "$STATUS"
if timeout --signal=TERM --kill-after=15s 2700s expect -f /opt/nxos-lab/run-nxos.exp "$IMAGE" "$STATUS" >"$CAPTURE" 2>&1; then
  if [ -s "$CAPTURE" ]; then
    exit 0
  fi
  rm -f "$CAPTURE"
  echo "NX-OS lab stopped: sanitized capture was empty" >&2
  exit 1
else
  status=$?
  rm -f "$CAPTURE"
  echo "NX-OS lab stopped: console trial failed or exceeded its deadline" >&2
  exit "$status"
fi
