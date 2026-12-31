#!/bin/sh
set -eu
umask 077
minisign -Vm /inputs/live.iso -x /inputs/live.iso.minisig \
    -P 'RWSIhkR/dkM2DSaBRniv/bbbAf8hmDqdbOEmgXkf1RxRoxzodgKcDyGq' >/dev/null
sha256sum -c - <<'CHECK'
ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7  /inputs/live.iso
CHECK
exec timeout --signal=TERM --kill-after=20s 22m expect -f /review/run.exp \
    /inputs/live.iso /scratch /scratch/probe.zip "$(wc -c < /scratch/probe.zip | tr -d ' ')" \
    "$(sha256sum /scratch/probe.zip | awk '{print $1}')" bgp-transit
