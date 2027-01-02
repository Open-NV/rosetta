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
case "${1:-basic}" in
    bridgepolicy|bridgeaging|bridgeisolation|bridgeproxy|observability|ipfix|rpfpolicy|urpf|ethernet-tunnels|vrrp|rip|rip-horizon|rip-guard|rip-static|rip-export|bfd-static|vxlan|macsec|packet-monitor|vpn-policy|vpn-role|macsec-policy|macsec-recovery|qos|qinq|forwarding|nat44|nat44-exempt|nat44-ports|gre|failover|lacp|dns-probe|relayguard|relayprobe|cdp-wire|ospfpaths|pref64-wire|dhcp-lease|pref64)
        probe=/scratch/probe.py
        # Supply only the probe to the guest. Pad the raw read-only disk to a block boundary.
        n=$(stat -c %s "$probe")
        sum=$(sha256sum "$probe" | cut -d ' ' -f 1)
        dd if="$probe" of=/tmp/probe.disk bs=512 conv=sync status=none
        exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/macsec/run.exp "$iso" /scratch /tmp/probe.disk "$n" "$sum" "$1" ;;
    aflimits|staticpaths|largecomm|webproxy|ipoe|updates|reststrict|restauth|containerlog|containeridle|containerbridge|ntpptp|offload|transit|v3links|rings|evpnbond|bridgevlans|relayedge|relaydual|bgpedge|policy|ospfv3|bgpcontrols|segment|igp|multicast|discovery|wan|links|bond|access|pbr|metric|fabric|edge-services|mgmt|nat64|cgnat|filter|ipsec|bgppolicy|monitoring|conntrack)
        exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos-config.exp "$iso" /scratch "$1" ;;
    aaa|aaa-radius)
        exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/aaa/run.exp "$iso" /scratch "$1" ;;
    dhcp-rpki)
        exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos-config.exp "$iso" /scratch "$1" ;;
    basic) ;;
    *) echo "Unsupported VyOS lab phase" >&2; exit 2 ;;
esac
exec timeout --signal=TERM --kill-after=20s 22m expect -f /lab/run-vyos.exp "$iso" "$capture"
