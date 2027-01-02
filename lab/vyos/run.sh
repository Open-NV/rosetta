#!/bin/sh
set -eu

rosetta_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
launcher_python=python3
cache_dir="$HOME/Library/Caches/opennv-rosetta"
capture_dir="$rosetta_root/fixtures/captures/vyos"
case "${1:-basic}" in
    extra)
        for phase in routing services; do
            "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/$phase/candidate.set"
        done
        capture_dir="$rosetta_root/.lab-cache/vyos-extra/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    policy)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/policy/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-policy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    ospfv3)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/ospfv3/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-ospfv3/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bgpcontrols)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/bgpcontrols/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bgpcontrols/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    aflimits)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/aflimits/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-aflimits/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    staticpaths)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/staticpaths/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-staticpaths/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    largecomm)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/largecomm/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-largecomm/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    segment)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/segment/preflight.py" "$rosetta_root/lab/vyos/segment/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-segment/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    igp)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/igp/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-igp/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    multicast|discovery|wan|links)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/$1/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-$1/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    nat44)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$capture_dir/nat44/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-nat44/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    nat44-ports)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/examples/vyos-partner-nat.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-nat44-ports/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    nat44-exempt)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/nat44_exempt/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-nat44-exempt/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    access)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/access/validate.py" "$rosetta_root/lab/vyos/access/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-access/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    pbr)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/pbr/validate.py" "$rosetta_root/lab/vyos/pbr/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-pbr/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    metric)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/metric/validate.py" "$rosetta_root/lab/vyos/metric/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-metric-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    fabric)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/fabric/validate.py" "$rosetta_root/fixtures/captures/vyos/fabric/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-fabric/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    edge-services)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/edge-services/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-edge-services/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    webproxy)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/webproxy/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-webproxy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    ipoe)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/ipoe/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-ipoe/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    transit|v3links|rings|mgmt|nat64|cgnat|filter|ipsec|bgppolicy)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/$1/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-$1-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    aaa|aaa-radius)
        plan=candidate.set
        if [ "$1" = aaa-radius ]; then plan=radius.set; fi
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/aaa/validate.py" "$rosetta_root/lab/vyos/aaa/$plan" "$1"
        capture_dir="$rosetta_root/.lab-cache/vyos-$1-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    updates|reststrict|restauth|containerlog|containeridle|containerbridge)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-platform.py" "$1" "$rosetta_root/lab/vyos/$1/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-$1-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    ntpptp)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/ntpptp/validate.py" "$rosetta_root/lab/vyos/ntpptp/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-ntpptp-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    offload)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/offload/validate.py" "$rosetta_root/lab/vyos/offload/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-offload-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    monitoring)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/monitoring/validate.py" "$rosetta_root/fixtures/captures/vyos/monitoring/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-monitoring-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    conntrack)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/conntrack/validate.py" "$rosetta_root/fixtures/captures/vyos/conntrack/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-conntrack-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    dhcp-rpki)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/dhcp-rpki/validate.py" "$rosetta_root/lab/vyos/dhcp-rpki/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-dhcp-rpki/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/rip/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip-horizon)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/rip_horizon/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip-horizon/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip-guard)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/rip_guard/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip-guard/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip-tagged)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/rip_tagged/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip-tagged/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bfd-static)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        capture_dir="$rosetta_root/.lab-cache/vyos-bfd-static/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip-export)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip-export-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rip-static)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/rip_static/preflight.py"
        capture_dir="$rosetta_root/.lab-cache/vyos-rip-static-run/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    qos)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/qos/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-qos/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    qos-ethernet)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/qos/ethernet.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-qos-ethernet/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    ethernet-tunnels)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/ethernet_tunnels/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-ethernet-tunnels/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    vrrp)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/vrrp/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-vrrp/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    qinq)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/qinq/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-qinq/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bridgepolicy)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/bridgepolicy/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bridgepolicy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bridgeaging)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/bridgeaging/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bridgeaging/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bridgeisolation)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/bridgeisolation/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bridgeisolation/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bridgeproxy)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/bridgeproxy/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bridgeproxy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    observability)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/observability/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-observability/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    ipfix)
        export PYTHONPATH="$rosetta_root"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/observability/ipfix.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-ipfix/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    rpfpolicy)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        for mode in global override swapped off; do
            "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/rpfpolicy/$mode.set"
        done
        capture_dir="$rosetta_root/.lab-cache/vyos-rpfpolicy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    urpf)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        for mode in strict loose disable; do
            "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/urpf/$mode.set"
        done
        capture_dir="$rosetta_root/.lab-cache/vyos-urpf/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    forwarding)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/forwarding/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-forwarding/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    relayguard)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        for candidate in forward discard; do
            "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/relayguard/$candidate.set"
        done
        capture_dir="$rosetta_root/.lab-cache/vyos-relayguard/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    relayprobe)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/relayprobe/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-relayprobe/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    dhcp-lease)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/dhcp-lease/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-dhcp-lease/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    dns-probe)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/dns_probe/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-dns-probe/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    pref64)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/pref64/validate.py" "$rosetta_root/lab/vyos/pref64/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-pref64/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    pref64-wire)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/pref64/validate.py" "$rosetta_root/lab/vyos/pref64/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-pref64-wire/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    packet-monitor)
        capture_dir="$rosetta_root/.lab-cache/vyos-packet-monitor/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    vpn-role)
        capture_dir="$rosetta_root/.lab-cache/vyos-vpn-role/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    vpn-policy)
        capture_dir="$rosetta_root/.lab-cache/vyos-vpn-policy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    macsec-policy)
        capture_dir="$rosetta_root/.lab-cache/vyos-macsec-policy/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    macsec-recovery)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        capture_dir="$rosetta_root/.lab-cache/vyos-macsec-recovery/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    macsec)
        capture_dir="$rosetta_root/.lab-cache/vyos-macsec/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    lacp)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/lacp/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-lacp/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bond|failover)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/bond/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-$1/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    evpnbond)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/evpnbond/preflight.py" "$rosetta_root/lab/vyos/evpnbond/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-evpnbond/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bridgevlans)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/bridgevlans/preflight.py" "$rosetta_root/lab/vyos/bridgevlans/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bridgevlans/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    relayedge)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/relayedge/preflight.py" "$rosetta_root/lab/vyos/relayedge/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-relayedge/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    relaydual)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/relaydual/preflight.py" "$rosetta_root/lab/vyos/relaydual/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-relaydual/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    bgpedge)
        export PYTHONPATH="$rosetta_root"
        launcher_python="$rosetta_root/.venv/bin/python"
        "$launcher_python" "$rosetta_root/lab/vyos/bgpedge/preflight.py" "$rosetta_root/lab/vyos/bgpedge/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-bgpedge/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    vxlan)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/vxlan/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-vxlan/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    gre)
        "$rosetta_root/.venv/bin/python" "$rosetta_root/lab/vyos/validate-extra.py" "$rosetta_root/lab/vyos/gre/candidate.set"
        capture_dir="$rosetta_root/.lab-cache/vyos-gre/$(date -u +%Y%m%dT%H%M%SZ)-$$"
        umask 077 ;;
    basic) ;;
    *) echo "Usage: run.sh [basic|webproxy|ipoe|extra|policy|ospfv3|bgpcontrols|aflimits|staticpaths|largecomm|updates|reststrict|restauth|containerlog|containeridle|containerbridge|ntpptp|offload|transit|v3links|aaa|aaa-radius|monitoring|conntrack|rings|segment|igp|multicast|discovery|wan|links|bond|evpnbond|bridgevlans|relayedge|relaydual|bgpedge|failover|lacp|qos|qos-ethernet|qinq|ethernet-tunnels|vrrp|urpf|observability|ipfix|rpfpolicy|bridgeaging|bridgepolicy|forwarding|nat44|nat44-exempt|nat44-ports|macsec|packet-monitor|vpn-policy|vpn-role|macsec-policy|macsec-recovery|gre|vxlan|access|pbr|metric|fabric|edge-services|mgmt|nat64|cgnat|filter|ipsec|bgppolicy|dhcp-rpki|relayguard|relayprobe|dhcp-lease|dns-probe|pref64|pref64-wire|rip|rip-horizon|rip-tagged|rip-guard|rip-static|rip-export|bfd-static]" >&2; exit 1 ;;
esac
image_name=opennv-rosetta-vyos-lab:local
container_name=opennv-rosetta-lab
iso_name=vyos-2026.12.24-0014-rolling-generic-amd64.iso
iso_url="https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/$iso_name"
sig_url="$iso_url.minisig"

mkdir -p "$cache_dir" "$capture_dir"
if docker ps -a --format '{{.Names}}' | grep -Fxq "$container_name"; then
    echo "Refusing to replace existing container $container_name" >&2
    exit 1
fi

if [ ! -s "$cache_dir/$iso_name" ]; then
    curl --fail --location --retry 3 --output "$cache_dir/$iso_name.part" "$iso_url"
    mv "$cache_dir/$iso_name.part" "$cache_dir/$iso_name"
fi
if [ ! -s "$cache_dir/$iso_name.minisig" ]; then
    curl --fail --location --retry 3 --output "$cache_dir/$iso_name.minisig.part" "$sig_url"
    mv "$cache_dir/$iso_name.minisig.part" "$cache_dir/$iso_name.minisig"
fi

if [ "${1:-basic}" = lacp ]; then
    docker build --tag "$image_name" --file "$(dirname -- "$0")/lacp/Dockerfile" "$(dirname -- "$0")"
elif [ "${1:-basic}" = rip-export ]; then
    docker build --tag "$image_name" --file "$(dirname -- "$0")/rip_export/Dockerfile" "$(dirname -- "$0")"
else
    docker build --tag "$image_name" "$(dirname -- "$0")"
fi
"$launcher_python" "$(dirname -- "$0")/run-container.py" "$cache_dir" "$capture_dir" "$image_name" "$container_name" "${1:-basic}"
