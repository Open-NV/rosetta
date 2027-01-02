#!/bin/sh
set -eu
umask 077

image=/inputs/c8000v-universalk9_8G_serial.17.18.05.qcow2
capture=/captures/c8000v-readback-verified.txt
expected=4bada9586fe6caf77e39257bfb12090f01929dcf3102fd6fbfb44f5fd6b640167320c4e355e27015a00920de167330cc742db92a7310c451d1b50ded71edceac

test -r "$image"
chmod 0400 "$image"
actual="$(sha512sum "$image" | awk '{print $1}')"
if [ "$actual" != "$expected" ]; then
    echo "SHA-512 mismatch for read-only C8000V image mount" >&2
    exit 1
fi

# Never let a previous successful capture satisfy this run's checks.
rm -f "$capture"
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = ospfv3 ]; then
    rm -f /captures/c8000v-ospfv3-status.txt /captures/c8000v-ospfv3-status.txt.part
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = nat64 ]; then
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$capture"
    test -s "$capture"
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = urpf ]; then
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$capture"
    test -s "$capture" || { echo 'C8000V uRPF sanitized capture was not produced.' >&2; exit 1; }
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = bgp ]; then
    status=/captures/c8000v-bgp-status.txt
    rm -f "$status" "$status.part"
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$capture" || runner_status=$?
    test -s "$status" || { echo 'C8000V BGP runner did not produce a fixed result category.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$capture" || {
        echo 'C8000V BGP configuration or private readback did not complete.' >&2; exit 1;
    }
    echo 'C8000V direct BGP neighbor readback completed.'
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = track ]; then
    status=/captures/c8000v-track-status.txt
    rm -f "$status" "$status.part" "$capture"
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$capture" || runner_status=$?
    test -s "$status" || { echo 'C8000V tracking runner did not produce a fixed result status.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$capture" || {
        echo 'C8000V tracking configuration or private readback did not complete.' >&2; exit 1;
    }
    echo 'C8000V tracking configuration and bounded readback captured.'
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = policy ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = largecomm ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = tuning ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = limits ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = limitdefaults ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = flex ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = hosting ]; then
    status="/captures/c8000v-$ROSETTA_C8000V_READBACK-status.txt"
    rm -f "$status" "$status.part"
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$capture" || runner_status=$?
    test -s "$status" || { echo 'C8000V fixed candidate runner did not produce its result status.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$capture" || {
        echo 'C8000V fixed candidate trial did not complete.' >&2; exit 1;
    }
    echo 'C8000V fixed candidate command and canonical readback outcomes captured.'
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = aaa ]; then
    status=/captures/c8000v-aaa-status.txt
    export ROSETTA_C8000V_SETTLE=1
    rm -f "$status" "$status.part" "$capture"
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$capture" || runner_status=$?
    test -s "$status" || { echo 'C8000V AAA runner did not produce a fixed result category.' >&2; exit 1; }
    case "$(cat "$status")" in
        complete|groups-rejected|endpoint-readback-partial)
            [ "$runner_status" -eq 0 ] && test -s "$capture" || { echo 'C8000V AAA endpoint evidence is incomplete.' >&2; exit 1; }
            echo 'C8000V AAA endpoint-only projection completed.'
            exit 0
            ;;
        *) echo 'C8000V AAA preflight or endpoint readback failed closed.' >&2; exit 1 ;;
    esac
fi
rm -f /captures/c8000v-fabric-bgp-checkpoint.txt /captures/c8000v-fabric-base.txt

if [ "${ROSETTA_C8000V_READBACK:-}" = survey ] || [ "${ROSETTA_C8000V_READBACK:-}" = levels ] || [ "${ROSETTA_C8000V_READBACK:-}" = epc ]; then
    target="/captures/c8000v-$ROSETTA_C8000V_READBACK.psv"
    test ! -e "$target"
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = management ]; then
    target=/captures/c8000v-management.psv
    test ! -e "$target"
    echo '437d2577adf5cb1cf61074eba83c9e77e08703704d5d44da3e6af0144b98b233  /lab/management.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = security ]; then
    target=/captures/c8000v-security.psv
    test ! -e "$target"
    echo 'ba5b438865403eb416d6805d6a5672eed1b9fd510c536835303f3c16deb5666b  /lab/security.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = links ]; then
    target=/captures/c8000v-links.psv
    test ! -e "$target"
    echo 'b7a8cd1f2f309c5c24c8ec23940de086fbca59f67095e3b828ea2e53e6f3ca86  /lab/links.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = transport ]; then
    target=/captures/c8000v-transport.psv
    test ! -e "$target"
    echo '013b482b39f6fbc2b353a50dff794c74cb5135cadedd4cceb95057da0fb02f12  /lab/transport.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = nat-subnets ]; then
    target=/captures/c8000v-nat-subnets.psv
    test ! -e "$target"
    echo '3c65c7c1ae095c67f602bebb0f24ac77b8fb373bb239572247bf647baf561ac6  /lab/nat-subnets.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = bgp-direct-filters ]; then
    target=/captures/c8000v-bgp-direct-filters.psv
    test ! -e "$target"
    echo 'ffa18766793515ca6fa46d330ed4c8c4d5a90316a85823b2dcb2c61bc450d0ec  /lab/bgp-direct-filters.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = routing ]; then
    target=/captures/c8000v-routing.psv
    test ! -e "$target"
    echo 'fcb741f2c7c1104bdb8dbbd5d7c8ecc4511423ccb731e538264a78c10619b7a1  /lab/routing.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = evc ]; then
    target=/captures/c8000v-evc.psv
    test ! -e "$target"
    echo '75a08deefcc927b89bae560d2c006360091445d78a2ea25da33cd896ab83d9b8  /lab/evc.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi
if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = evc-explicit ]; then
    target=/captures/c8000v-evc-explicit.psv
    test ! -e "$target"
    echo 'b53e0018fd70bf8756ff8e9e708679557546866afd59e8598f03010ad3248f4d  /lab/evc-explicit.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = bfd-static ]; then
    target=/captures/bfd-path.txt
    test ! -e "$target"
    test ! -e /captures/bfd-path.json
    echo '59973ad4c603a05d31b65566459b52346cbe8b47ba440013b68b92160060a75d  /lab/bfd-static.cfg' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    cd /peer
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    test -s /captures/bfd-path.json
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = bfd ]; then
    target=/captures/c8000v-bfd.psv
    test ! -e "$target"
    echo '0a546c71c8c0224cd81e756a004d2dfa435874ab4719dd26ac0043d36d9b70e4  /lab/bfd.cfg' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = audit ]; then
    target=/captures/c8000v-audit.psv
    test ! -e "$target"
    echo 'b604b0cfc70e263cf307c792cb72c2cdf21005a43ea03830dcc17bd4d862069d  /lab/audit.cfg' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = accounting ]; then
    target=/captures/c8000v-accounting.psv
    test ! -e "$target"
    echo 'b58f1e7e9a9d1a645bbadc70f465ef43b8ff7a902d826698a23630aae403bf1e  /lab/accounting.cfg' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-}" = acl-portable ]; then
    target=/captures/c8000v-acl-portable.psv
    test ! -e "$target"
    echo '339a33a6fb7e63c3b5b3f0460cefb02be13f19bf9e8e4d5c081b6e78629cb6b3  /lab/acl-portable.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = acl6 ]; then
    target=/captures/c8000v-acl6.psv
    echo '85d047a80346483034eab9b002052da6c619dc399a857a72207310f87ab1630b  /lab/acl6-messages.psv' | sha256sum -c - >/dev/null
    test ! -e "$target"
    echo '0a9b2f239cc28c328af4d0a4483e2de87404a382816c6ffafe60131cbd4e6dc8  /lab/acl6.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = probe ]; then
    target=/captures/c8000v-probe.psv
    test ! -e "$target"
    echo '432cd7455e9ae2d7f276c6a8e74d8384712669827e17325ab8f09f6077de8917  /lab/probe.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = appnav ]; then
    target=/captures/c8000v-appnav.psv
    status=/captures/c8000v-appnav-status.txt
    test ! -e "$target"
    rm -f "$status" "$status.part"
    echo 'bde7c9ae6edc7717e766a33023ca4002eefc8e1844513e6064bd90e64637bd15  /lab/appnav.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$target" || runner_status=$?
    test -s "$status" || { echo 'C8000V AppNav probe did not produce a fixed result status.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$target" || {
        echo 'C8000V AppNav command probe or selected readback did not complete.' >&2; exit 1;
    }
    exit 0
fi

cdp_trial=$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)
if [ "$cdp_trial" = cdp-filter ] || [ "$cdp_trial" = cdp-filter-active ] || [ "$cdp_trial" = cdp-wire ]; then
    target="/captures/c8000v-$cdp_trial.psv"
    status="/captures/c8000v-$cdp_trial-status.txt"
    test ! -e "$target"
    rm -f "$status" "$status.part"
    echo '5728a5b4631fa40ee1cabef23b6253469475d95e018f418e2e90eb2d3bb06c0d  /lab/cdp-filter.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$target" || runner_status=$?
    test -s "$status" || { echo 'C8000V CDP filter probe did not produce a fixed result status.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$target" || {
        echo 'C8000V CDP filter command probe or selected readback did not complete.' >&2; exit 1;
    }
    exit 0
fi

case "${ROSETTA_C8000V_READBACK:-}" in
  utd|secondary)
    target="/captures/c8000v-$ROSETTA_C8000V_READBACK.psv"
    marker="complete|$ROSETTA_C8000V_READBACK"
    test ! -e "$target"
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    [ -s "$target" ] && [ "$(tail -n 1 "$target")" = "$marker" ] && [ "$(grep -Fxc "$marker" "$target")" = 1 ] || {
        echo "C8000V $ROSETTA_C8000V_READBACK capture did not end with exactly one completion marker." >&2
        exit 1
    }
    exit 0
    ;;
esac

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = dhcpv6-pd ]; then
    target=/captures/c8000v-dhcpv6-pd.psv
    test ! -e "$target"
    echo '7e23df076589f73dd08edfb9e69cb19d73fec35ae083d672b0343fe222fd9767  /lab/dhcpv6-pd.psv' | sha256sum -c - >/dev/null
    echo '13c03b9cff26d347326ce94a131b8395323b33bcb8b7536b3335d60f497f230f  /lab/dhcpv6-iaid.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi
if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = handoff ]; then
    target=/captures/c8000v-handoff.psv
    test ! -e "$target"
    echo '9aa521348ce939f1ae45f3bf7516803b763b2672cb5f9dbc7ac789fa66a0738c  /lab/handoff.psv' | sha256sum -c - >/dev/null
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = eogre ]; then
    target=/captures/c8000v-eogre.psv
    test ! -e "$target"
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = te ]; then
    target=/captures/c8000v-te.psv
    test ! -e "$target"
    export ROSETTA_C8000V_SETTLE=1
    timeout --signal=TERM --kill-after=30s 50m expect -f /lab/run-c8000v.exp "$image" "$target"
    test -s "$target"
    exit 0
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = servers ]; then
    baseline=/captures/c8000v-servers-dhcp-baseline.txt
    final=/captures/c8000v-servers-final.txt
    status=/captures/c8000v-servers-status.txt
    rm -f "$baseline" "$final" "$status"
    rm -f /captures/c8000v-servers-rpki-status.txt /captures/c8000v-servers-rpki-checkpoint.txt
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" /captures || runner_status=$?
    test -s "$status" || { echo 'C8000V server runner did not produce a fixed result category.' >&2; exit 1; }
    case "$(cat "$status")" in
        complete)
            [ "$runner_status" -eq 0 ] && test -s "$baseline" && test -s "$final" || {
                echo 'C8000V server runner reported incomplete success.' >&2; exit 1;
            }
            echo 'C8000V DHCP checkpoint and RPKI readback completed.'
            exit 0
            ;;
        rpki-command-rejected|rpki-command-error)
            test -s "$baseline" || { echo 'RPKI failure has no validated DHCP checkpoint.' >&2; exit 1; }
            [ "$runner_status" -ne 0 ] || { echo 'RPKI failure status disagrees with runner exit.' >&2; exit 1; }
            echo 'C8000V DHCP checkpoint passed; RPKI command was rejected or errored.'
            exit "$runner_status"
            ;;
        *)
            echo 'C8000V server runner stopped before an allowlisted result.' >&2
            [ "$runner_status" -ne 0 ] || exit 1
            exit "$runner_status"
            ;;
    esac
fi

if [ "$(printenv ROSETTA_C8000V_READBACK 2>/dev/null || true)" = ospfv3 ]; then
    status=/captures/c8000v-ospfv3-status.txt
    export ROSETTA_C8000V_SETTLE=1
    runner_status=0
    timeout --signal=TERM --kill-after=30s 50m \
        expect -f /lab/run-c8000v.exp "$image" "$capture" || runner_status=$?
    test -s "$status" || { echo 'C8000V OSPFv3 runner did not produce a fixed result category.' >&2; exit 1; }
    [ "$(cat "$status")" = complete ] && [ "$runner_status" -eq 0 ] && test -s "$capture" || {
        echo 'C8000V OSPFv3 configuration or private readback did not complete.' >&2; exit 1;
    }
    echo 'C8000V classic and process-scoped OSPFv3 readback completed.'
    exit 0
fi

if [ "${ROSETTA_C8000V_READBACK:-scoped}" = ipsec ]; then
    rm -f /captures/c8000v-ipsec-status.txt /captures/c8000v-ipsec-status.txt.part
fi
case "${ROSETTA_C8000V_READBACK:-scoped}" in
    scoped) readback_heading='Matched lines from actual show running-config serial output:' ;;
    rip-peer)
        echo '091daedcbc3db96462286b678a42a05c81ea929c258fe37afeaabdf21ae9306d  /lab/rip.cfg' | sha256sum -c - >/dev/null
        test ! -e /captures/rip-peer.json
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    dual-wan)
        test ! -e /captures/dual-wan.json
        echo 'c79e4eae9c0db5986c0988bdf8424072e4a10b6f91b6083281895d510533492f  /lab/dual-wan.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    subnet-nat)
        test ! -e /captures/subnet-nat.json
        echo '2fef54240db71885f8a4a3cd1c1ef8bf0156f760407bc2957562adb2eadae737  /lab/subnet-nat.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-static)
        test ! -e /captures/vrf-static.json
        echo '84a531da5da9248f69245f41016ffc1dba323ce37fedc1774930eb779a137f90  /lab/vrf-static.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-mixed)
        test ! -e /captures/vrf-mixed.json
        echo 'cf3936bb46ffc286a8ba0363b63f41a15c2f72c2899be62370c0172f569045d9  /lab/vrf-mixed.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-filter)
        test ! -e /captures/vrf-filter.json
        echo '61f562de759c1eb48b02b07fce30d0a9347dd182bf678b146fc548790e3ab9bb  /lab/vrf-filter.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-idle)
        test ! -e /captures/vrf-idle.json
        echo '22022c71b2909ee35013f7b0829a40ba0cc141a7ca556ed2c7410f239ea636eb  /lab/vrf-idle.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-tcp)
        test ! -e /captures/vrf-tcp.json
        echo '1490fc99ee47f30c187179c55beab79a0795e55955a20011a18f16b0a8795133  /lab/vrf-tcp.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    vrf-pat)
        test ! -e /captures/vrf-pat.json
        echo '4bb97f4191b6ec7a4c5612fc6a4c9be72dfcb69fa9f11e8be68a05070e0e84d7  /lab/vrf-pat.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    edge-filter)
        test ! -e /captures/edge-filter.json
        echo 'afed2170066ec021100a9a1db59d0d8d660a091024021665789221f2791f5fba  /lab/edge-filter.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    edge|edge-traffic|link-alerts)
        test ! -e /captures/link-alerts.json
        test ! -e /captures/edge-traffic.json
        echo 'c14db7e44cf2b4cf243908ba90eff1c36862e3c40be678445e283218ad45eb8f  /lab/edge.cfg' | sha256sum -c - >/dev/null
        readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    full|rip|mpls|ethernet|ipsec) readback_heading='Allowlisted lines matched while streaming full show running-config output:' ;;
    fabric) readback_heading='Allowlisted final running-config lines matched:' ;;
    *) echo 'Unsupported C8000V readback mode.' >&2; exit 2 ;;
esac

timeout --signal=TERM --kill-after=30s 50m \
    expect -f /lab/run-c8000v.exp "$image" "$capture"

test -s "$capture" || { echo "C8000V capture was not produced by this run." >&2; exit 1; }

readback=$(awk -v heading="$readback_heading" '$0 == heading { capture=1; next } capture { print }' "$capture")
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = full ]; then
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 8 ] || {
        echo 'Full readback did not contain exactly eight allowlisted lines.' >&2
        exit 1
    }
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = ipsec ]; then
    [ "$(cat /captures/c8000v-ipsec-status.txt)" = complete ] || exit 1
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 6 ] || exit 1
    echo 'C8000V independent IKEv2 proposal and policy readback completed.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = dual-wan ]; then
    test -s /captures/dual-wan.json
    python3 -I /lab/dual_wan_peer.py --verify /captures/dual-wan.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = subnet-nat ]; then
    test -s /captures/subnet-nat.json
    python3 -I /lab/subnet_nat_peer.py --verify /captures/subnet-nat.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-static ]; then
    test -s /captures/vrf-static.json
    python3 -I /lab/vrf_static_peer.py --verify /captures/vrf-static.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-mixed ]; then
    test -s /captures/vrf-mixed.json
    python3 -I /lab/vrf_mixed_peer.py --verify /captures/vrf-mixed.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = edge-filter ]; then
    test -s /captures/edge-filter.json
    python3 -I /lab/edge_filter_peer.py --verify /captures/edge-filter.json "$capture"
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 18 ] || exit 1
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-filter ]; then
    test -s /captures/vrf-filter.json
    python3 -I /lab/vrf_mixed_peer.py --verify /captures/vrf-filter.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-idle ]; then
    test -s /captures/vrf-idle.json
    python3 -I /lab/vrf_idle_peer.py --verify /captures/vrf-idle.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-tcp ]; then
    test -s /captures/vrf-tcp.json
    python3 -I /lab/vrf_tcp_peer.py --verify /captures/vrf-tcp.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = vrf-pat ]; then
    test -s /captures/vrf-pat.json
    python3 -I /lab/vrf_pat_peer.py --verify /captures/vrf-pat.json "$capture"
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = link-alerts ]; then
    test -s /captures/link-alerts.json
    python3 -I /lab/alert_peer.py --verify /captures/link-alerts.json "$capture"
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 24 ] || exit 1
    echo 'C8000V link notifications and collector controls matched.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = edge-traffic ]; then
    test -s /captures/edge-traffic.json
    python3 -I /lab/edge_peer.py --verify /captures/edge-traffic.json "$capture"
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = edge ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = edge-traffic ]; then
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 24 ] || exit 1
    echo 'C8000V NAT, BGP and link notification readback matched.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = rip ] || [ "${ROSETTA_C8000V_READBACK:-scoped}" = rip-peer ]; then
    # Expect validated line identity and parent context before writing the artifact.
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 19 ] || {
        echo 'Unexpected number of selected RIPv2 readback lines.' >&2
        exit 1
    }
    echo 'C8000V Ethernet and RIP configuration projection matched.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = ethernet ]; then
    count=$(printf '%s\n' "$readback" | wc -l | tr -d ' ')
    confirmed=$(grep -Ec '^Probe (urpf|mpls|ldp) confirmed$' "$capture" || true)
    [ "$count" -eq "$((7+confirmed))" ] || { echo "Invalid Ethernet projection size" >&2; exit 1; }
    echo 'C8000V Ethernet projection complete. Check the individual probe results.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = mpls ]; then
    [ "$(printf '%s\n' "$readback" | wc -l | tr -d ' ')" = 10 ] || {
        echo 'Unexpected number of selected MPLS/uRPF readback lines.' >&2
        exit 1
    }
    echo 'C8000V Ethernet /31 uRPF and MPLS/LDP projection matched.'
    exit 0
fi
if [ "${ROSETTA_C8000V_READBACK:-scoped}" = fabric ]; then
    grep -Fqx 'BGP global and interface baseline matched before EVPN entry:' /captures/c8000v-fabric-base.txt || {
        echo 'Fabric capture is missing its pre-EVPN checkpoint.' >&2; exit 1;
    }
    grep -Fqx 'BGP checkpoint matched before optional NVE probes:' "$capture" || {
        echo 'Fabric capture is missing its pre-NVE BGP checkpoint.' >&2; exit 1;
    }
    grep -Fqx 'NVE probe results:' "$capture" || {
        echo 'Fabric capture is missing NVE probe statuses.' >&2; exit 1;
    }
    grep -Fqx 'Allowlisted final running-config lines matched:' "$capture" || {
        echo 'Fabric capture is missing final scoped readback.' >&2; exit 1;
    }
    echo 'C8000V BGP EVPN checkpoint and NVE probe capture completed.'
    exit 0
fi
for expected_line in \
    'hostname ROSETTA-C8000V' \
    'vrf definition LAB-RED' \
    'interface Loopback101' \
    'description LAB-ROSETTA-LOOPBACK' \
    'ip address 192.0.2.101 255.255.255.255' \
    'ip route vrf LAB-RED 198.51.100.0 255.255.255.0 Null0'
do
    if ! printf '%s\n' "$readback" | grep -Fq "$expected_line"; then
        echo "Readback did not contain expected line: $expected_line" >&2
        exit 1
    fi
done

echo "C8000V serial CLI readback matched the synthetic IOS XE fixture set."
