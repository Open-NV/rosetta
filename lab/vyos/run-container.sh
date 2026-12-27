#!/bin/sh
set -eu
umask 077

iso=/inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso
sig=/inputs/vyos-2026.12.24-0014-rolling-generic-amd64.iso.minisig
capture=/scratch/vyos-live-session.raw.txt

test -r "$iso"
test -r "$sig"
minisign -Vm "$iso" -x "$sig" -P 'RWSIhkR/dkM2DSaBRniv/bbbAf8hmDqdbOEmgXkf1RxRoxzodgKcDyGq' >/dev/null
expected=ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7
printf '%s  %s\n' "$expected" "$iso" | sha256sum --check -
if [ "${1:-basic}" = extra ]; then
    exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos-extra.exp "$iso" /scratch
fi
if [ "${1:-basic}" = policy ]; then
    exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos-policy.exp "$iso" /scratch
fi
exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos.exp "$iso" "$capture"
