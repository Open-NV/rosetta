#!/usr/bin/env bash
set -euo pipefail

LAB_NAME='opennv-rosetta-lab'
if [[ "${ROSETTA_BATCH_PROFILE:-}" == 'eos' ]]; then LAB_NAME='opennv-rosetta-lab-eos'; fi
IMAGE_TAG='opennv-rosetta-eos:4.35.8M'
EXPECTED_SHA512='175c78f91ee59a659bd8d23edbd99fc5d804e5bed195d2f5aecb3c73ee205f997e458687874fed6ac8e9fc8bda4d6402ab0cbe13cb4d13fb0340d689dff94d47'
IMAGE_PATH="${EOS_ARCHIVE_PATH:-${HOME}/Downloads/cEOSarm-lab-4.35.8M.tar.xz}"
CHECKSUM_PATH="${IMAGE_PATH}.sha512sum"
CACHE_ROOT="${ROSETTA_CACHE_DIR:-${HOME}/Library/Caches/opennv-rosetta/eos}"
CAPTURE_DIR="${CACHE_ROOT}/captures"
CONTAINER_PATH="${CACHE_ROOT}/container.id"
OWNED_CID=''
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"

usage() {
  cat <<'EOF'
Usage: lab/eos/run.sh COMMAND

Commands:
  verify   verify the local archive against its adjacent and expected SHA-512
  load     import the verified archive into the local Docker image store
  start    create/start the isolated cEOS container and capture CLI readback
  telemetry  subscribe to a synthetic loopback description across change and rollback
  netconf-read  read one OpenConfig Ethernet1 description over loopback NETCONF
  apis     check isolated management transports, port changes and restoration
  vlan-restart  verify learned unicast and saved VLANs after restarting the guest
  vlan-path   check VLAN tagging and isolation during trunk changes
  ethernet-security  test port limits and unkeyed MACsec settings on separate ports
  pvlan-forwarding  measure isolated-host and primary-uplink Private VLAN forwarding
  source-guard  compare DHCP snooping, bindings, source guard and ARP inspection
  secondary  check IPv4 address roles on routed and tagged Ethernet ports
  static-paths verify IPv4 and IPv6 paths in two private routing tables
  static-traffic check delivery and isolation for overlapping routes in both tables
  client-lease validate a translated DHCP request and withdrawal on Ethernet2
  smart-relay  observe DHCP relay gateway addresses on two isolated Ethernet ports
  l2-forwarding  check selected L2 Ethernet protocol profiles and port bindings
  macsec   check SCI and fallback settings on a detached keyless profile
  views    compare isolated SNMP view rules without credentials or clients
  management  compare a detached role, local methods and a crash file declaration
  environment  check simulated cooling settings and their reset forms
  macsec-portable  read back translated OpenConfig policies in one boot
  macsec-attachment  test a keyless profile on an isolated Ethernet port
  macsec-status  compare switch status with a detached MACsec profile
  dns-order      check resolver suffix order, source, host overrides and removal
  stp-filter     check explicit BPDU filter and guard overrides and removal
  stp-precedence compare BPDU Guard on and off with the same filter
  stp-recovery   check guard recovery timers and BPDU filtering on a private link
  stp-live       check an OpenConfig edge port against an isolated Linux bridge
  stp-guard      read back Ethernet1 PortFast, BPDU guard, root guard and loop guard
  license-help   check licensing command help and keyless hardware entropy selection
  ospf-paths     verify OSPF equal-cost path limits across two routing contexts
  link-alerts    observe SNMP and syslog as four Ethernet links go down and up
  acl-icmp       test ICMPv6 filters and first contact with new IPv6 neighbors
  acl-traffic    test translated IPv4 and IPv6 rules across two isolated Ethernet links
  acl-portable   read back dual-stack filters and Ethernet1 bindings
  pause-priority check whether priority rules survive PFC mode changes on Ethernet1
  pause-link     compare flow control settings and operational state on Ethernet1
  ospf-portable  replay a fixed isolated OSPFv2 interface CLI sequence
  timed-session  verify expiry and confirmation of temporary changes on isolated ports
  transactions  stage and compare private interface descriptions across abort and commit
  bfd-help     review fixed help keywords for IPv4 static BFD
  bfd-auto     repeat static route tracking without a manually declared peer
  bfd-distance use distance 25 on both BFD-tracked primary routes
  bfd-static   measure direct static BFD withdrawal and floating route recovery
  dcbx      compare storage priority settings with advertisements on an isolated link
  lldp      check discovery advertisements and directional controls
  vmtracer  observe discovery announcements before, during and after a VM Tracer probe
  learning  check port and VLAN MAC learning with private Ethernet frames
  fdb-openconfig  translate Cisco static MAC entries and measure access and trunk forwarding
  fdb-context  measure static unicast access and trunk transitions
  fdb  measure static MAC destinations and link status settings on private ports
  repo-update  compare a nested repository before and after changing its URL
  hierarchy  check file targets and nested package declarations offline
  repositories  compare package repository spellings without package operations
  declarations  check a fixed link handler and local repository declarations
  banners  exercise isolated login and message banner edits and removal
  bindings check API access lists, secondary transports and SSL profile references
  routing  run an isolated cEOS routing/BGP configuration readback variant
  campaign run additional VLAN, routing, ACL and gateway readbacks on a fresh guest
  campaign-routing run the separate BFD, passive IS-IS and NAT profile definition cases
  nat-traffic compare isolated UDP traffic with and without static NAT rules
  campaign-nat-static run synthetic static NAT44 address and port CLI readbacks
  campaign-routed-vrf run isolated routed-VRF and VPNv4 configuration readbacks
  campaign-wired-auth check 802.1X host modes, timers and MAC authentication
  campaign-interface-events read back interface SNMP trap and link-status logging overrides
  campaign-dhcp-client run isolated Ethernet1 DHCP client configuration readback
  vrrp check isolated virtual gateway disable and restoration
  rip-partner-a check global RIPv2 filters in both directions
  rip-window-b, rip-window-c sample competing or interface-only RIP policies
  rip-partner-c check interface-only RIPv2 filters
  rip-partner-d check reversed global-only RIPv2 filters (order-bias control)
  rip-partner-b check Ethernet1 RIPv2 filter precedence in both directions
  lacp-minimum check two required members and a zero review interval
  lacp-peer check a two-member routed aggregate with an isolated Linux bond
  isis-passive check both passive forms and recovery on an Ethernet adjacency
  isis-passive-interface-reset clear router-mode passive under the interface
  isis-peer check a Level 2 Ethernet adjacency and hold time expiry
  rip-tagged-transition move two live ports into PARTNER and verify restoration
  rip-tagged-staged enable global routing and wait for the VRF before binding ports
  rip-tagged-global check the same RIPv2 link in the default routing table
  rip-tagged check VLAN separation, RIPv2 import and forwarding through withdrawal and recovery
  isis-exchange exchange translated IS-IS routes with the SONiC VS routing stack
  extranet-offset compare unmatched timers on the two RIPv2 peers
  extranet exchange filtered RIPv2 routes with the SONiC VS routing stack
  rip-peer check isolated RIPv2 advertisement, learning and withdrawal
  rip-export verify isolated static RIPv2 reachability and withdrawal on a private peer
  rip-static serial-only static RIP redistribution policy readbacks without a peer
  campaign-stp test spanning-tree controls and Ethernet interface naming
  campaign-gateway-3 compare object declarations and references by spelling
  campaign-gateway-2 check declared tracking objects and timer boundaries
  campaign-gateway check explicit VRRP and BGP process settings on a fresh guest
  campaign-gtsm check BGP TTL settings on an isolated guest
  campaign-copp check control-plane class settings on one isolated guest
  campaign-counters check routed IP counter syntax on one isolated guest
  campaign-mlag test isolated MLAG configuration readbacks without a peer
  campaign-link-storm test tracking readback and broadcast / unknown unicast limits
  campaign-pbr-numbered test explicit class and match sequences on routed Ethernet
  campaign-pbr    test IPv4 and IPv6 PBR on separate routed ports and ICMP redirects
  campaign-fabric-canonical replay with coalesced VLANs and canonical VARP MAC
  campaign-management-retry test separate SSH limits and scoped eAPI settings
  campaign-management test SSH controls and eAPI VRF settings
  campaign-pvlan test isolated and community VLANs and Ethernet bindings
  qinq test customer tags in both directions on two isolated Ethernet ports
  campaign-rip-filters check RIP import and export route-map bindings
  campaign-aaa check server port selection and group order without changing login methods
  campaign-ospfv3 check IPv6 routing and OSPFv3 interface settings on Ethernet
  campaign-flowspec check isolated FlowSpec families, counters and BMP settings
  campaign-queues check ECN transmit-queue delay threshold commands
  campaign-segment check IS-IS SR, TI-LFA, RSVP, SRv6, BGP and traffic engineering
  campaign-carrier check service VLAN tunneling, LDP pseudowire, patch and VPLS AF readbacks
  campaign-dhcpv6 test global and per-subnet IPv6 DNS options
  campaign-servers test DHCP server scopes and BGP cache settings
  campaign-esi-replay verify the LACP prompt and forwarder preference boundaries
  campaign-esi check EVPN segment IDs, LACP identity and forwarder preferences
  campaign-fabric test VXLAN, VARP, BGP EVPN and Ethernet segment readbacks
  campaign-access test sFlow, MAC ACL, port security and 802.1X readbacks
  campaign-span-compact    repeat SPAN inputs and look for compact Ethernet names
  campaign-https-disabled  confirm API shutdown before checking client-certificate setting
  campaign-mirror-routing  check local SPAN and IS-IS independently
  campaign-mirror-security test local SPAN, disabled HTTPS client-cert config, and filtered IS-IS redistribution
  campaign-link-retry test routed strict uRPF, short track name, 100M and activated LDP
  campaign-link test Ethernet settings, loose uRPF, MPLS/LDP and object tracking
  campaign-link-openconfig test Ethernet speed and flow-control configuration readbacks
  campaign-dcbx test isolated DCBX application, ETS and interface configuration readbacks
  campaign-wan test routed Ethernet handoffs and RIP in a partner VRF
  campaign-compat test PIM and RIP aliases and QoS policy readbacks
  campaign-services run RIP, QoS, console and compatibility checks
  campaign-multicast run PIM, IGMP, MSDP and multicast routing readbacks
  campaign-targets check snooping and static MAC entries with explicit trunk mode
  campaign-switch run separate DHCP snooping, DAI, DHCPv6 relay and static FDB cases
  campaign-ethernet-policy check Ethernet, discovery, LACP, IGP, BGP and system settings
  campaign-icmp6-neighbors check expanded IPv6 neighbor names
  campaign-icmp6-names compare the same input against named IPv6 messages
  campaign-icmp6 check standalone IPv6 ACL rules and message selectors
  campaign-standard-acl check unbound IPv4 standard ACL and readback
  campaign-route-metric check scalar and relative route-map metric readbacks
  campaign-pref64  check RFC 8781 prefix spelling on isolated VLAN interfaces
  campaign-pref64-multi check two RFC 8781 prefixes on each of two isolated SVIs
  campaign-communities check BGP send-community selectors and group activation
  campaign-largecomm-decimal check EOS dotted-ASN readback and value ordering
  campaign-largecomm probe RFC 8092 large-community route-map, list and neighbor CLI forms
  campaign-prefix-limits-2 check zero-count normalization and combined warnings
  campaign-prefix-limits check absolute and percentage boundaries without traffic
  campaign-route-metric-2 check signed metrics and scalar boundaries independently
  mtu-path    compare IPv4 sizes through two detached routed ports across MTU changes
  campaign-ethernet-limits check routed MTUs, carrier delays and link tracking
  campaign-access-edge check ND timer, GRE and SNMP contact and location
  campaign-ethernet-policy-4 check OSPFv3 area notation and buffered logging variants
  campaign-ethernet-policy-3 check OSPFv3 area notation and buffered logging variants
  campaign-ethernet-policy-2 check OSPFv3 area notation and buffered logging variants
  campaign-isis-mt check dual-stack IS-IS family selection and costs on three isolated Ethernet ports
  campaign-interconnect-distinct use a separate IPv4 local route target in isolation
  campaign-interconnect-routing wait for isolated routing before the same EVPN checks
  campaign-interconnect check EVPN interconnect VRF and domain settings without peers
  campaign-mac-aging check dynamic MAC aging values and static unicast drop readback
  peer     run routing mode with one isolated local BGP speaker and withdrawal
  bgp-reflector  check two iBGP clients and withdrawals after OpenConfig conversion
  bgp-openconfig  exchange routes with an IOS XE peer translated through OpenConfig
  evpn-multiple exercise an extra EVPN import and a separate extra export target
  evpn-traffic check learned MAC routes, withdrawals and VLAN isolation
  vxlan-translated check a converted Nexus static overlay and learned unicast on EOS
  vxlan-traffic verify two VLANs, remote VTEPs and VXLAN packet isolation
  policy-competing test translated local preference, backup selection and UDP delivery
  policy-preference check local preference on accepted routes and verify outbound filtering
  policy-continue check BGP route-map next and numbered jumps with a single isolated peer
  limit-hard        test a three-prefix eBGP ceiling and the fourth route
  limit-count       add an absolute two-route warning limit
  limit-percent     set a 50 percent warning limit
  limit-combined    test a count alarm and warning-only on the same peer
  limit-warning     test excess-route handling on a warning-only peer
  limit-unlimited   exercise four routes with the limit explicitly set to zero
  policy-standard verify one standard BGP community and MED on the permitted route
  policy-extended verify the same MED without leaking the standard community
  policy-large verify RFC 8092 large communities and the large send selector
  policy-large-additive verify additive large-community export on an isolated peer
  policy-large-disabled verify a negative large selector control
  policy-med verify outbound MED after a route-map continuation at an isolated BGP peer
  policy   run a fresh isolated two-way BGP prefix-policy peer campaign
  policy-openconfig  verify both directions of translated IOS XE BGP filters
  ipv6-policy run a fresh isolated IPv6 unicast BGP prefix-policy campaign
  ztp-boot   compare isolated ZTP boot files and DHCP discovery
  ipv6-filter-restart check translated IPv6 BGP filters and traffic across a restart
  status   inspect only the recorded container after ownership checks
  cleanup  stop/remove only the recorded container after ownership checks
  help     print this help

The archive and checksum remain outside the repository. No command fetches an
image. The opt-in peer command starts one isolated cEOS lab container.

Optional environment:
  EOS_ARCHIVE_PATH  Override the local cEOS archive path
  ROSETTA_CACHE_DIR  Override the external cache and capture root
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Required command not found: $1" >&2; exit 1; }
}

verify_image() {
  [[ -f "$IMAGE_PATH" && -f "$CHECKSUM_PATH" ]] || {
    echo "Expected archive and adjacent checksum are required: $IMAGE_PATH" >&2; exit 1;
  }
  local actual listed
  actual="$(shasum -a 512 "$IMAGE_PATH" | awk '{print $1}')"
  listed="$(awk 'NR == 1 {print $1}' "$CHECKSUM_PATH")"
  [[ "$actual" == "$EXPECTED_SHA512" && "$listed" == "$EXPECTED_SHA512" ]] || {
    echo 'Archive SHA-512 does not match both expected values.' >&2; exit 1;
  }
  echo 'cEOS archive SHA-512 verified.'
}

exact_name_id() {
  docker ps --all --filter "name=^/${LAB_NAME}$" --format '{{.ID}}'
}

owned_container_id() {
  [[ -s "$CONTAINER_PATH" ]] || { echo 'No recorded owned container ID.' >&2; exit 1; }
  local cid label name
  cid="$(cat "$CONTAINER_PATH")"
  label="$(docker inspect --format '{{ index .Config.Labels "opennv.rosetta.owner" }}' "$cid")"
  name="$(docker inspect --format '{{.Name}}' "$cid")"
  [[ "$label" == 'lab-eos' && "$name" == "/${LAB_NAME}" ]] || {
    echo 'Recorded container does not match the owned label and exact name.' >&2; exit 1;
  }
  printf '%s\n' "$cid"
}

remove_owned_container() {
  local cid="$1" label name
  if ! docker inspect "$cid" >/dev/null 2>&1; then
    echo "Could not inspect recorded container ID $cid. Keeping its record for later cleanup." >&2
    return 1
  fi
  label="$(docker inspect --format '{{ index .Config.Labels "opennv.rosetta.owner" }}' "$cid" 2>/dev/null || true)"
  name="$(docker inspect --format '{{.Name}}' "$cid" 2>/dev/null || true)"
  if [[ "$label" != 'lab-eos' || "$name" != "/${LAB_NAME}" ]]; then
    echo "Cleanup refused for container ID $cid because ownership checks failed." >&2
    return 1
  fi
  docker rm --force "$cid" >/dev/null
}

cleanup_on_exit() {
  local status=$?
  local cleanup_status=0
  trap - EXIT INT TERM HUP
  if [[ -n "$OWNED_CID" ]]; then
    if remove_owned_container "$OWNED_CID"; then
      if [[ -f "$CONTAINER_PATH" ]] && [[ "$(cat "$CONTAINER_PATH")" == "$OWNED_CID" ]]; then
        rm -f "$CONTAINER_PATH"
      fi
    else
      echo "Owned container cleanup failed. Recorded ID remains in $CONTAINER_PATH." >&2
      cleanup_status=1
    fi
  fi
  if [[ "$status" == 0 && "$cleanup_status" != 0 ]]; then status=1; fi
  exit "$status"
}

trap cleanup_on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

run_bounded() {
  local seconds="$1" logfile="$2"
  shift 2
  python3 - "$seconds" "$logfile" "$@" <<'PY'
import subprocess
import sys

seconds, logfile, *command = sys.argv[1:]
with open(logfile, "wb") as output:
    try:
        result = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT,
                                timeout=int(seconds), check=False)
    except subprocess.TimeoutExpired:
        raise SystemExit(124)
raise SystemExit(result.returncode)
PY
}

load_image() {
  need_cmd docker
  need_cmd shasum
  need_cmd python3
  verify_image
  mkdir -p "$CACHE_ROOT"
  chmod 700 "$CACHE_ROOT"
  umask 077
  if run_bounded 1200 "$CACHE_ROOT/load.log" docker import "$IMAGE_PATH" "$IMAGE_TAG"; then
    echo "cEOS image import completed; private import output is in $CACHE_ROOT/load.log"
  else
    status=$?
    echo "cEOS image import failed; private output is in $CACHE_ROOT/load.log" >&2
    return "$status"
  fi
}

run_configuration() {
  local cid="$1" mode="${2:-baseline}"
  need_cmd python3
  if [[ "$mode" == 'ospf-portable' || "$mode" == 'pause-link' || "$mode" == 'pause-priority' || "$mode" == 'acl-portable' ]]; then
    local observation_dir="$CAPTURE_DIR/$mode" probe_file=ospf/portable.py
    if [[ "$mode" == 'pause-link' ]]; then probe_file=link/pause.py; fi
    if [[ "$mode" == 'pause-priority' ]]; then probe_file=link/priority.py; fi
    if [[ "$mode" == 'acl-portable' ]]; then probe_file=link/acl.py; fi
    mkdir -p "$observation_dir" || return 1
    chmod 700 "$observation_dir"
    run_bounded 300 "$observation_dir/session.log" python3 "$SCRIPT_DIR/$probe_file" \
      "$cid" "$observation_dir/observations.json" || return $?
    return 0
  fi
  if [[ "$command_name" == batch-readback ]]; then
    run_bounded 960 "$CACHE_ROOT/readback.log" python3 "$SCRIPT_DIR/campaign/reuse.py" \
      "$cid" "${readback_groups[@]}" || return $?
    return 0
  fi
  case "$mode" in
    link-alerts)
      local alerts_dir="$CAPTURE_DIR/link-alerts"
      mkdir -m700 "$alerts_dir" || return 1
      run_bounded 240 "$alerts_dir/session.log" python3 "$SCRIPT_DIR/link/alerts.py" "$cid" "$alerts_dir/observations.json" || return $?
      test -s "$alerts_dir/observations.json"
      return $?
      ;;
    acl-traffic|acl-icmp|nat-traffic)
      local acl_script="acl_traffic.py"
      if [[ "$mode" == acl-icmp ]]; then acl_script="acl_icmp.py"; fi
      if [[ "$mode" == nat-traffic ]]; then acl_script="nat_traffic.py"; fi
      local acl_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$acl_dir" || return 1
      run_bounded 360 "$acl_dir/session.log" python3 "$SCRIPT_DIR/link/$acl_script" "$cid" "$acl_dir/observations.json" || return $?
      test -s "$acl_dir/observations.json"
      return $?
      ;;
    evpn-traffic|evpn-multiple)
      local evpn_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$evpn_dir" || return 1
      run_bounded 420 "$evpn_dir/session.log" python3 "$SCRIPT_DIR/vxlan/evpn_probe.py" "$cid" "$evpn_dir" || return $?
      test -s "$evpn_dir/exchange.json"
      return $?
      ;;
    vxlan-traffic|vxlan-translated)
      local vxlan_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$vxlan_dir" || return 1
      run_bounded 420 "$vxlan_dir/session.log" python3 "$SCRIPT_DIR/vxlan/probe.py" "$cid" "$vxlan_dir" "$mode" || return $?
      test -s "$vxlan_dir/exchange.json"
      return $?
      ;;
    policy-competing)
      local compete_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$compete_dir" || return 1
      run_bounded 420 "$compete_dir/session.log" python3 "$SCRIPT_DIR/policy/competing.py" "$cid" "$compete_dir" || return $?
      test -s "$compete_dir/exchange.json"
      return $?
      ;;
    bgp-reflector)
      local rr_dir="$CAPTURE_DIR/bgp-reflector"
      mkdir -m 700 "$rr_dir" || return 1
      run_bounded 540 "$rr_dir/session.log" python3 "$SCRIPT_DIR/peer/reflect_session.py" "$cid" "$rr_dir" || return $?
      test -s "$rr_dir/observations.json"
      return $?
      ;;
    campaign-esi|campaign-esi-replay)
      local esi_plan=eos-esi-v1
      if [[ "$mode" == campaign-esi-replay ]]; then esi_plan=eos-esi-v2; fi
      run_bounded 600 "$CACHE_ROOT/${mode#campaign-}-session.log" python3 "$SCRIPT_DIR/campaign/run.py" \
        "$cid" "$esi_plan" || return $?
      echo 'EOS Ethernet segment CLI readbacks matched.'
      return 0
      ;;
    netconf-read)
      local netconf_dir="$CAPTURE_DIR/netconf-read"
      mkdir -p "$netconf_dir" || return 1
      chmod 700 "$netconf_dir"
      run_bounded 240 "$netconf_dir/session.log" python3 "$SCRIPT_DIR/netconf_read/probe.py" "$cid" "$netconf_dir/observations.json" || return $?
      test -s "$netconf_dir/observations.json"
      return $?
      ;;
    telemetry)
      local run_dir="$CAPTURE_DIR/telemetry"
      run_bounded 540 "$run_dir/session.log" python3 "$SCRIPT_DIR/telemetry/probe.py" \
        "$cid" "$run_dir/observations.json" "$run_dir/client" || return 1
      test -s "$run_dir/observations.json"
      return $?
      ;;
    vlan-restart)
      local restart_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$restart_dir" || return 1
      run_bounded 650 "$restart_dir/session.log" python3 "$SCRIPT_DIR/vlan_restart/probe.py" "$cid" "$restart_dir/observations.json" || return $?
      test -s "$restart_dir/observations.json"
      return $?
      ;;
    vlan-path)
      local vlan_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$vlan_dir" || return 1
      run_bounded 420 "$vlan_dir/session.log" python3 "$SCRIPT_DIR/vlan_path/probe.py" "$cid" "$vlan_dir/observations.json" || return $?
      test -s "$vlan_dir/observations.json"
      return $?
      ;;
    ethernet-security)
      local security_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$security_dir" || return 1
      run_bounded 450 "$security_dir/session.log" python3 "$SCRIPT_DIR/ethernet_security/probe.py" "$cid" "$security_dir/observations.json" || return $?
      return 0
      ;;
    pvlan-forwarding)
      local pvlan_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$pvlan_dir" || return 1
      run_bounded 420 "$pvlan_dir/session.log" python3 "$SCRIPT_DIR/pvlan_forwarding/probe.py" "$cid" "$pvlan_dir/observations.json" || return $?
      return 0
      ;;
    source-guard)
      local guard_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$guard_dir" || return 1
      run_bounded 600 "$guard_dir/session.log" python3 "$SCRIPT_DIR/source_guard/probe.py" "$cid" "$guard_dir/observations.json" || return $?
      return 0
      ;;
    static-paths|static-traffic)
      local static_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$static_dir" || return 1
      run_bounded 420 "$static_dir/session.log" python3 "$SCRIPT_DIR/static_paths/probe.py" "$cid" "$static_dir/observations.json" "$mode" || return $?
      return 0
      ;;
    client-lease)
      local lease_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$lease_dir" || return 1
      run_bounded 420 "$lease_dir/session.log" python3 "$SCRIPT_DIR/dhcp_client/probe.py" "$cid" "$lease_dir/observations.json" || return $?
      return 0
      ;;
    smart-relay)
      local relay_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$relay_dir" || return 1
      run_bounded 420 "$relay_dir/session.log" python3 "$SCRIPT_DIR/smart_relay/probe.py" "$cid" "$relay_dir/observations.json" || return $?
      return 0
      ;;
    stp-recovery|stp-precedence)
      local recovery_dir="$CAPTURE_DIR/$mode" recovery_script=recovery
      if [[ "$mode" == stp-precedence ]]; then recovery_script=precedence; fi
      mkdir -m700 "$recovery_dir" || return 1
      run_bounded 530 "$recovery_dir/session.log" python3 "$SCRIPT_DIR/stp_live/$recovery_script.py" "$cid" "$recovery_dir/observations.json" || return $?
      return 0
      ;;
    views|secondary|macsec|l2_forwarding|learning|stp_live)
      local views_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$views_dir" || return 1
      run_bounded 420 "$views_dir/session.log" python3 "$SCRIPT_DIR/$mode/probe.py" "$cid" "$views_dir/observations.json" || return $?
      return 0
      ;;
    management)
      local management_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$management_dir" || return 1
      run_bounded 420 "$management_dir/session.log" python3 "$SCRIPT_DIR/management/probe.py" "$cid" "$management_dir/observations.json" || return $?
      return 0
      ;;
    transactions|timed-session|dns-order|stp-guard|stp-filter|license-help|macsec-status|macsec-portable|macsec-attachment|ospf-paths|environment)
      local probe=transactions/probe.py
      if [[ "$mode" == timed-session ]]; then probe=transactions/timed.py; fi
      if [[ "$mode" == ospf-paths ]]; then probe=ospf/paths.py; fi
      if [[ "$mode" == dns-order ]]; then probe=dns_order.py; fi
      if [[ "$mode" == stp-guard || "$mode" == stp-filter ]]; then probe=stp_guard.py; fi
      if [[ "$mode" == license-help ]]; then probe=macsec/licensing.py; fi
      if [[ "$mode" == environment ]]; then probe=environment.py; fi
      if [[ "$mode" == macsec-status ]]; then probe=macsec/status.py; fi
      if [[ "$mode" == macsec-portable ]]; then probe=macsec/portable.py; fi
      if [[ "$mode" == macsec-attachment ]]; then probe=macsec/attachment.py; fi
      local txn_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$txn_dir" || return 1
      run_bounded 420 "$txn_dir/session.log" python3 "$SCRIPT_DIR/$probe" "$cid" "$txn_dir/observations.json" || return $?
      return 0
      ;;
    mtu-path)
      local path_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$path_dir" || return 1
      run_bounded 460 "$path_dir/session.log" python3 "$SCRIPT_DIR/mtu/probe.py" "$cid" "$path_dir/observations.json" || return $?
      return 0
      ;;
    bfd-help)
      local opt_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$opt_dir" || return 1
      run_bounded 230 "$opt_dir/session.log" python3 "$SCRIPT_DIR/bfd/options.py" "$cid" "$opt_dir/observations.json" || return $?
      return 0
      ;;
    bfd-static|bfd-auto|bfd-distance)
      local bfd_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$bfd_dir" || return 1
      run_bounded 500 "$bfd_dir/session.log" python3 "$SCRIPT_DIR/bfd/probe.py" "$cid" "$bfd_dir/observations.json" "$mode" || return $?
      return 0
      ;;
    fdb-context)
      local context_dir="$CAPTURE_DIR/$command_name" option=''
      if [[ "$command_name" == fdb-openconfig ]]; then option=--openconfig; fi
      mkdir -m700 "$context_dir" || return 1
      run_bounded 420 "$context_dir/session.log" python3 "$SCRIPT_DIR/fdb/context/probe.py" "$cid" "$context_dir/observations.json" ${option:+"$option"} || return $?
      python3 "$SCRIPT_DIR/fdb/context/verify_report.py" "$context_dir/observations.json" ${option:+"$option"} || return $?
      ;;
    fdb)
      local fdb_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$fdb_dir" || return 1
      run_bounded 420 "$fdb_dir/session.log" python3 "$SCRIPT_DIR/fdb/probe.py" "$cid" "$fdb_dir/observations.json" || return $?
      echo "Switch trial complete. Compare forwarding counts and both readbacks."
      return 0
      ;;
    hierarchy|repo-update)
      local scope_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$scope_dir" || return 1
      run_bounded 420 "$scope_dir/session.log" python3 "$SCRIPT_DIR/declarations/hierarchy.py" "$cid" "$scope_dir/observations.json" "$mode" || return $?
      test -s "$scope_dir/observations.json"
      return $?
      ;;
    declarations|repositories)
      local declarations_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$declarations_dir" || return 1
      run_bounded 420 "$declarations_dir/session.log" python3 "$SCRIPT_DIR/declarations/probe.py" "$cid" "$declarations_dir/observations.json" "$mode" || return $?
      echo "Declaration trial complete. Inspect command diagnostics and both readbacks."
      return 0
      ;;
    banners)
      local banner_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$banner_dir" || return 1
      run_bounded 420 "$banner_dir/session.log" python3 "$SCRIPT_DIR/banners/probe.py" "$cid" "$banner_dir/observations.json" || return $?
      echo "Banner trial complete. Check the two reads per phase."
      return 0
      ;;
    apis|bindings)
      local api_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$api_dir" || return 1
      run_bounded 600 "$api_dir/session.log" python3 "$SCRIPT_DIR/apis/probe.py" "$cid" "$api_dir/observations.json" "$mode" || return $?
      echo "cEOS API observation file written. Inspect per-command and readback results."
      return 0
      ;;
    limit-hard|limit-count|limit-percent|limit-combined|limit-warning|limit-unlimited)
      local limit_dir="$CAPTURE_DIR/$mode"
      mkdir -m700 "$limit_dir" || return 1
      run_bounded 900 "$limit_dir/base-session.log" python3 "$SCRIPT_DIR/routing_session.py" "$cid" "$limit_dir" || return $?
      run_bounded 310 "$limit_dir/limits-session.log" python3 "$SCRIPT_DIR/limits/invoke.py" "$cid" "$limit_dir" "$mode" || return $?
      echo 'EOS isolated IPv4 prefix-limit experiment matched the selected checks.'
      return 0 ;;
  esac
  if [[ "$mode" == 'qinq' ]]; then
    run_bounded 680 "$CACHE_ROOT/qinq-session.log" python3 "$SCRIPT_DIR/qinq/invoke.py" "$cid" || return $?
    echo "EOS QinQ configuration and Ethernet frame checks matched."
    return 0
  fi
  if [[ "$mode" == 'vrrp' ]]; then
    local vrrp_dir="$CAPTURE_DIR/vrrp"
    mkdir -p "$vrrp_dir"
    chmod 700 "$vrrp_dir"
    run_bounded 470 "$vrrp_dir/session.log" python3 "$SCRIPT_DIR/vrrp/invoke.py" "$cid" "$vrrp_dir" || return $?
    return 0
  fi
  if [[ "$mode" == 'rip-window-b' || "$mode" == 'rip-window-c' ]]; then
    local window_dir="$CAPTURE_DIR/$mode"
    mkdir -p "$window_dir"
    chmod 700 "$window_dir"
    run_bounded 600 "$window_dir/session.log" python3 "$SCRIPT_DIR/rip/window.py" "$cid" "$window_dir" "${mode##*-}" || return $?
    return 0
  fi
  if [[ "$mode" == 'rip-partner-a' || "$mode" == 'rip-partner-b' || "$mode" == 'rip-partner-c' || "$mode" == 'rip-partner-d' ]]; then
    local partner_dir="$CAPTURE_DIR/$mode"
    mkdir -p "$partner_dir"
    chmod 700 "$partner_dir"
    run_bounded 600 "$partner_dir/session.log" python3 "$SCRIPT_DIR/rip/invoke.py" "$cid" "$partner_dir" "${mode##*-}" || return $?
    echo "EOS isolated RIP partner filters matched."
    return 0
  fi
  if [[ "$mode" == 'lacp-peer' || "$mode" == 'lacp-minimum' ]]; then
    local worker='invoke.py'
    if [[ "$mode" == 'lacp-minimum' ]]; then worker='minimum.py'; fi
    local lacp_dir="$CAPTURE_DIR/lacp"
    mkdir -p "$lacp_dir"
    chmod 700 "$lacp_dir"
    run_bounded 600 "$lacp_dir/session.log" python3 "$SCRIPT_DIR/lacp/$worker" "$cid" "$lacp_dir" || return $?
    echo "EOS isolated LACP checks passed."
    return 0
  fi
  if [[ "$mode" == 'isis-passive' || "$mode" == 'isis-passive-interface-reset' ]]; then
    local passive_dir="$CAPTURE_DIR/isis-passive"
    mkdir -m700 "$passive_dir" || return 1
    run_bounded 600 "$passive_dir/session.log" python3 "$SCRIPT_DIR/isis/passive/invoke.py" "$cid" "$passive_dir" "$mode" || return $?
    echo "EOS isolated IS-IS passive and recovery checks passed."
    return 0
  fi
  if [[ "$mode" == 'isis-peer' ]]; then
    local isis_dir="$CAPTURE_DIR/isis"
    mkdir -p "$isis_dir"
    chmod 700 "$isis_dir"
    run_bounded 600 "$isis_dir/session.log" python3 "$SCRIPT_DIR/isis/invoke.py" "$cid" "$isis_dir" || return $?
    echo "EOS isolated IS-IS checks passed."
    return 0
  fi
  if [[ "$mode" == 'rip-tagged' || "$mode" == 'rip-tagged-global' || "$mode" == 'rip-tagged-staged' || "$mode" == 'rip-tagged-transition' ]]; then
    local tagged_dir="$CAPTURE_DIR/$mode"
    mkdir -m700 "$tagged_dir" || return 1
    local tagged_program=run.py
    if [[ "$mode" == 'rip-tagged-transition' ]]; then tagged_program=transition.py; fi
    run_bounded 390 "$tagged_dir/session.log" python3 "$SCRIPT_DIR/rip/tagged/$tagged_program" "$cid" "$tagged_dir/observations.json" "$mode" || return $?
    return 0
  fi
  if [[ "$mode" == isis-exchange ]]; then
    local exchange_dir="$CAPTURE_DIR/isis-exchange"
    mkdir -m700 "$exchange_dir" || return 1
    python3 "$SCRIPT_DIR/../extranet/isis/run.py" "$cid" "$exchange_dir" > "$exchange_dir/session.log" 2>&1 || return $?
    echo "IS-IS route exchange and reachability checks passed."
    return 0
  fi
  if [[ "$mode" == extranet || "$mode" == extranet-offset ]]; then
    local pair_dir="$CAPTURE_DIR/extranet"
    mkdir -m700 "$pair_dir" || return 1
    python3 "$SCRIPT_DIR/../extranet/run.py" "$cid" "$pair_dir" "$mode" > "$pair_dir/session.log" 2>&1 || return $?
    echo "Extranet trial finished. Review the recorded route and reachability checks."
    return 0
  fi
  if [[ "$mode" == dcbx ]]; then
    local dcbx_dir="$CAPTURE_DIR/dcbx"
    mkdir -m 700 "$dcbx_dir" || return 1
    run_bounded 390 "$dcbx_dir/session.log" python3 "$SCRIPT_DIR/dcbx/run.py" "$cid" "$dcbx_dir" || return $?
    return 0
  fi
  if [[ "$mode" == vmtracer ]]; then
    local vmtracer_dir="$CAPTURE_DIR/vmtracer"
    mkdir -m 700 "$vmtracer_dir" || return 1
    run_bounded 340 "$vmtracer_dir/session.log" python3 "$SCRIPT_DIR/vmtracer/run.py" "$cid" "$vmtracer_dir" || return $?
    return 0
  fi
  if [[ "$mode" == lldp ]]; then
    local lldp_dir="$CAPTURE_DIR/lldp"
    mkdir -m 700 "$lldp_dir" || return 1
    run_bounded 340 "$lldp_dir/session.log" python3 "$SCRIPT_DIR/lldp/run.py" "$cid" "$lldp_dir" || return $?
    return 0
  fi
  if [[ "$mode" == 'rip-peer' ]]; then
    local rip_dir="$CAPTURE_DIR/rip"
    mkdir -p "$rip_dir"
    chmod 700 "$rip_dir"
    run_bounded 600 "$rip_dir/session.log" python3 "$SCRIPT_DIR/rip/invoke.py" "$cid" "$rip_dir" || return $?
    echo "EOS isolated RIP checks passed."
    return 0
  fi
  if [[ "$mode" == 'rip-export' ]]; then
    local export_dir="$CAPTURE_DIR/rip-export"
    mkdir -p "$export_dir" || return 1
    chmod 700 "$export_dir"
    run_bounded 600 "$export_dir/session.log" python3 "$SCRIPT_DIR/rip/export/run.py" "$cid" "$export_dir" || return $?
    echo 'Isolated EOS static RIPv2 export checks passed.'
    return 0
  fi
  if [[ "$mode" == 'rip-static' ]]; then
    local static_rip_dir="$CAPTURE_DIR/rip-static"
    mkdir -p "$static_rip_dir" || return 1
    chmod 700 "$static_rip_dir"
    if run_bounded 600 "$static_rip_dir/session.log" python3 \
      "$SCRIPT_DIR/rip/static_probe.py" "$cid" "$static_rip_dir/observations.json"; then
      chmod 600 "$static_rip_dir/session.log"
      return 0
    else
      local static_rip_status=$?
      chmod 600 "$static_rip_dir/session.log" 2>/dev/null || true
      echo 'cEOS static RIP policy readback did not match; sanitized evidence remains in the external EOS cache.' >&2
      return "$static_rip_status"
    fi
  fi
  if [[ "$mode" == ztp-boot ]]; then
    local ztp_dir="$CAPTURE_DIR/$mode"
    mkdir -m700 "$ztp_dir" || return 1
    run_bounded 840 "$ztp_dir/session.log" python3 "$SCRIPT_DIR/ztp/probe.py" \
      "$cid" "$ztp_dir" || return $?
    echo 'Recorded four cEOS boots with isolated provisioning inputs.'
    return 0
  fi
  if [[ "$mode" == ipv6-filter-restart ]]; then
    local filter_dir="$CAPTURE_DIR/$mode"
    mkdir -m700 "$filter_dir" || return 1
    run_bounded 840 "$filter_dir/session.log" python3 "$SCRIPT_DIR/ipv6/restart.py" \
      "$cid" "$filter_dir" || return $?
    echo 'Translated IPv6 BGP policy, withdrawal, restart and transit checks passed.'
    return 0
  fi
  if [[ "$mode" == 'ipv6-policy' ]]; then
    local ipv6_dir="$CAPTURE_DIR/ipv6-policy"
    mkdir -p "$ipv6_dir"
    chmod 700 "$ipv6_dir"
    run_bounded 900 "$ipv6_dir/config-session.log" python3 "$SCRIPT_DIR/ipv6/session.py" "$cid" "$ipv6_dir" || return $?
    run_bounded 40 "$ipv6_dir/namespace-session.log" python3 "$SCRIPT_DIR/ipv6/prepare.py" "$cid" || return $?
    run_bounded 240 "$ipv6_dir/peer-session.log" python3 "$SCRIPT_DIR/ipv6/invoke.py" "$cid" "$ipv6_dir" || return $?
    echo 'EOS isolated IPv6 BGP policy and withdrawal checks passed.'
    return 0
  fi
  if [[ "$mode" == 'policy-large' || "$mode" == 'policy-large-additive' || "$mode" == 'policy-large-disabled' ]]; then
    local policy_dir="$CAPTURE_DIR/$mode"
    mkdir -p "$policy_dir"
    chmod 700 "$policy_dir"
    local config_log="$policy_dir/config-session.log"
    local setup_log="$policy_dir/peer-namespace-setup.log"
    local policy_log="$policy_dir/policy-session.log"
    if run_bounded 900 "$config_log" python3 "$SCRIPT_DIR/policy/large_community_session.py" "$cid" "$policy_dir" "$mode"; then
      chmod 600 "$config_log"
    else
      local config_status=$?
      chmod 600 "$config_log" 2>/dev/null || true
      echo 'EOS large-community configuration/readback failed; private output remains in the external EOS cache.' >&2
      return "$config_status"
    fi
    if run_bounded 40 "$setup_log" python3 "$SCRIPT_DIR/peer/prepare.py" "$cid"; then
      chmod 600 "$setup_log"
    else
      local setup_status=$?
      chmod 600 "$setup_log" 2>/dev/null || true
      echo 'EOS large-community peer namespace setup failed closed.' >&2
      return "$setup_status"
    fi
    if run_bounded 180 "$policy_log" python3 "$SCRIPT_DIR/policy/large_community_invoke.py" "$cid" "$mode"; then
      chmod 600 "$policy_log"
      echo 'EOS large-community peer checks completed; sanitized readback is in the external EOS cache.'
    else
      local policy_status=$?
      chmod 600 "$policy_log" 2>/dev/null || true
      echo 'EOS large-community peer check did not pass; private output remains in the external EOS cache.' >&2
      return "$policy_status"
    fi
    return 0
  fi
  local translated_policy=0
  if [[ "$mode" == policy-openconfig ]]; then
    translated_policy=1
    mode=policy
  fi
  if [[ "$mode" == 'policy' || "$mode" == 'policy-preference' || "$mode" == 'policy-continue' || "$mode" == 'policy-med' || "$mode" == 'policy-standard' || "$mode" == 'policy-extended' ]]; then
    local policy_dir="$CAPTURE_DIR/$mode"
    mkdir -p "$policy_dir"
    chmod 700 "$policy_dir"
    local config_log="$policy_dir/config-session.log"
    local setup_log="$policy_dir/peer-namespace-setup.log"
    local policy_log="$policy_dir/policy-session.log"
    if (( translated_policy )); then
      run_bounded 900 "$config_log" python3 "$SCRIPT_DIR/peer/openconfig_session.py" \
        "$cid" "$policy_dir" --filters || return $?
    elif run_bounded 900 "$config_log" python3 "$SCRIPT_DIR/policy/session.py" "$cid" "$policy_dir" "$mode"; then
      chmod 600 "$config_log"
    else
      local config_status=$?
      chmod 600 "$config_log" 2>/dev/null || true
      echo 'EOS BGP policy configuration/readback failed; private output remains in the external EOS cache.' >&2
      return "$config_status"
    fi
    if run_bounded 40 "$setup_log" python3 "$SCRIPT_DIR/peer/prepare.py" "$cid"; then
      chmod 600 "$setup_log"
    else
      local setup_status=$?
      chmod 600 "$setup_log" 2>/dev/null || true
      echo 'EOS BGP policy peer namespace setup failed closed.' >&2
      return "$setup_status"
    fi
    if run_bounded 180 "$policy_log" python3 "$SCRIPT_DIR/policy/invoke.py" "$cid" "$mode"; then
      chmod 600 "$policy_log"
      echo 'EOS BGP policy checks completed; sanitized readback is in the external EOS cache.'
    else
      local policy_status=$?
      chmod 600 "$policy_log" 2>/dev/null || true
      echo 'EOS BGP policy check did not pass; private output remains in the external EOS cache.' >&2
      return "$policy_status"
    fi
    return 0
  fi
  if [[ "$mode" == 'campaign' ]]; then
    local campaign_log="$CACHE_ROOT/campaign-session.log"
    if run_bounded 960 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid"; then
      echo "EOS campaign readbacks matched the allowlists."
      return 0
    else
      local campaign_status=$?
      echo "EOS campaign stopped or has unmatched cases. Review private results in the EOS cache." >&2
      return "$campaign_status"
    fi
  fi
  if [[ "$mode" == 'campaign-gateway' ]]; then
    local campaign_log="$CACHE_ROOT/gateway-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-gateway-v1 || return $?
    echo 'EOS VRRP and BGP process readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-gateway-2' ]]; then
    local campaign_log="$CACHE_ROOT/gateway-2-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-gateway-v2 || return $?
    echo 'EOS VRRP and BGP process readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-gateway-3' ]]; then
    local campaign_log="$CACHE_ROOT/gateway-3-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-gateway-v3 || return $?
    echo 'EOS VRRP tracking object readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-ethernet-policy' ]]; then
    local campaign_log="$CACHE_ROOT/ethernet-policy-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-ethernet-policy-v1 || return $?
    echo 'EOS Ethernet and policy readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-icmp6' || "$mode" == 'campaign-icmp6-names' || "$mode" == 'campaign-icmp6-neighbors' ]]; then
    local campaign_log="$CACHE_ROOT/icmp6-session.log" icmp_plan=eos-icmp6-v1
    if [[ "$mode" == 'campaign-icmp6-names' ]]; then icmp_plan=eos-icmp6-v2; fi
    if [[ "$mode" == 'campaign-icmp6-neighbors' ]]; then icmp_plan=eos-icmp6-v3; fi
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" "$icmp_plan" || return $?
    echo 'EOS unbound IPv6 ACL readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-standard-acl' ]]; then
    local campaign_log="$CACHE_ROOT/standard-acl-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-standard-acl-v1 || return $?
    echo 'EOS unbound standard ACL readback matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-route-metric' || "$mode" == 'campaign-route-metric-2' || "$mode" == 'campaign-prefix-limits' || "$mode" == 'campaign-prefix-limits-2' || "$mode" == 'campaign-pref64' || "$mode" == 'campaign-pref64-multi' || "$mode" == 'campaign-communities' || "$mode" == 'campaign-largecomm' || "$mode" == 'campaign-largecomm-decimal' ]]; then
    local campaign_log="$CACHE_ROOT/route-metric-session.log" plan=eos-route-metric-v1
    if [[ "$mode" == 'campaign-pref64' ]]; then
      campaign_log="$CACHE_ROOT/pref64-session.log"
      plan=eos-pref64-v1
    fi
    if [[ "$mode" == 'campaign-pref64-multi' ]]; then
      campaign_log="$CACHE_ROOT/pref64-multi-session.log"
      plan=eos-pref64-multi-v1
    fi
    if [[ "$mode" == 'campaign-communities' ]]; then
      campaign_log="$CACHE_ROOT/communities-session.log"
      plan=eos-communities-v1
    fi
    if [[ "$mode" == 'campaign-largecomm-decimal' ]]; then
      campaign_log="$CACHE_ROOT/largecomm-decimal-session.log"
      plan=eos-largecomm-decimal-v1
    fi
    if [[ "$mode" == 'campaign-largecomm' ]]; then
      campaign_log="$CACHE_ROOT/largecomm-session.log"
      plan=eos-largecomm-v1
    fi
    if [[ "$mode" == 'campaign-prefix-limits-2' ]]; then
      campaign_log="$CACHE_ROOT/prefix-limits-session.log"
      plan=eos-prefix-limits-v2
    fi
    if [[ "$mode" == 'campaign-prefix-limits' ]]; then
      campaign_log="$CACHE_ROOT/prefix-limits-session.log"
      plan=eos-prefix-limits-v1
    fi
    if [[ "$mode" == 'campaign-route-metric-2' ]]; then plan=eos-route-metric-v2; fi
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" "$plan" || return $?
    echo "EOS $plan configuration readback matched."
    return 0
  fi

  if [[ "$mode" == 'campaign-ethernet-limits' ]]; then
    local campaign_log="$CACHE_ROOT/ethernet-limits-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-ethernet-limits-v1 || return $?
    echo 'EOS Ethernet MTU and link settings readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-access-edge' ]]; then
    local campaign_log="$CACHE_ROOT/access-edge-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-access-edge-v1 || return $?
    echo 'EOS interface and SNMP readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-ethernet-policy-4' ]]; then
    local campaign_log="$CACHE_ROOT/ethernet-policy-4-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-ethernet-policy-v4 || return $?
    echo 'EOS Ethernet and policy readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-ethernet-policy-3' ]]; then
    local campaign_log="$CACHE_ROOT/ethernet-policy-3-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-ethernet-policy-v3 || return $?
    echo 'EOS Ethernet and policy readbacks matched.'
    return 0
  fi

  if [[ "$mode" == 'campaign-ethernet-policy-2' ]]; then
    local campaign_log="$CACHE_ROOT/ethernet-policy-2-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-ethernet-policy-v2 || return $?
    echo 'EOS Ethernet and policy readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-isis-mt' ]]; then
    local campaign_log="$CACHE_ROOT/isis-mt-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-isis-mt-v1 || return $?
    echo 'EOS IS-IS dual-stack multi-topology configuration readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-interconnect-distinct' ]]; then
    local campaign_log="$CACHE_ROOT/interconnect-distinct-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-interconnect-dci-v3 || return $?
    echo 'EOS EVPN DCI configuration readback matched with distinct route targets.'
    return 0
  fi
  if [[ "$mode" == 'campaign-interconnect-routing' ]]; then
    local campaign_log="$CACHE_ROOT/interconnect-routing-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-interconnect-dci-v2 || return $?
    echo 'EOS EVPN DCI configuration readback matched after enabling routing.'
    return 0
  fi
  if [[ "$mode" == 'campaign-interconnect' ]]; then
    local campaign_log="$CACHE_ROOT/interconnect-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-interconnect-dci-v1 || return $?
    echo 'EOS EVPN DCI configuration readback matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-mac-aging' ]]; then
    local campaign_log="$CACHE_ROOT/mac-aging-session.log"
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" eos-mac-aging-v1 || return $?
    echo 'EOS MAC aging and static drop readbacks matched.'
    return 0
  fi
  if [[ "$mode" == 'campaign-multicast' || "$mode" == 'campaign-services' || "$mode" == 'campaign-compat' || "$mode" == 'campaign-wan' || "$mode" == 'campaign-stp' || "$mode" == 'campaign-mlag' || "$mode" == 'campaign-copp' || "$mode" == 'campaign-gtsm' || "$mode" == 'campaign-counters' || "$mode" == 'campaign-link' || "$mode" == 'campaign-link-retry' || "$mode" == 'campaign-link-storm' || "$mode" == 'campaign-dcbx' || "$mode" == 'campaign-link-openconfig' || "$mode" == 'campaign-pbr' || "$mode" == 'campaign-pbr-numbered' || "$mode" == 'campaign-access' || "$mode" == 'campaign-fabric' || "$mode" == 'campaign-management-retry' || "$mode" == 'campaign-management' || "$mode" == 'campaign-pvlan' || "$mode" == 'campaign-servers' || "$mode" == 'qinq' || "$mode" == 'campaign-rip-filters' || "$mode" == 'campaign-aaa' || "$mode" == 'campaign-ospfv3' || "$mode" == 'campaign-flowspec' || "$mode" == 'campaign-queues' || "$mode" == 'campaign-segment' || "$mode" == 'campaign-carrier' || "$mode" == 'campaign-dhcpv6' || "$mode" == 'campaign-fabric-canonical' || "$mode" == 'campaign-mirror-security' || "$mode" == 'campaign-mirror-routing' || "$mode" == 'campaign-span-compact' || "$mode" == 'campaign-https-disabled' || "$mode" == 'campaign-routed-vrf' || "$mode" == 'campaign-dhcp-client' || "$mode" == 'campaign-wired-auth' || "$mode" == 'campaign-interface-events' ]]; then
    local variant="${mode#campaign-}"
    local campaign_log="$CACHE_ROOT/$variant-session.log"
    local plan="eos-${variant}-v1"
    if [[ "$mode" == 'campaign-rip-filters' ]]; then plan='eos-rip-filters-v2'; fi
    if [[ "$mode" == 'campaign-ospfv3' ]]; then plan='eos-ospfv3-v2'; fi
    if [[ "$mode" == 'campaign-flowspec' ]]; then plan='eos-flowspec-v6'; fi
    if [[ "$mode" == 'campaign-queues' ]]; then plan='eos-queues-v3'; fi
    if [[ "$mode" == 'campaign-segment' ]]; then plan='eos-segment-v3'; fi
    if [[ "$mode" == 'campaign-carrier' ]]; then plan='eos-carrier-v4'; fi
    if [[ "$mode" == 'campaign-dhcpv6' ]]; then plan='eos-dhcpv6-server-v2'; fi
    if [[ "$mode" == 'campaign-pbr' ]]; then plan="eos-pbr-v2"; fi
    if [[ "$mode" == 'campaign-routed-vrf' ]]; then plan='eos-routed-vrf-v1'; fi
    if [[ "$mode" == 'campaign-dcbx' ]]; then plan='eos-dcbx-v1'; fi
    if [[ "$mode" == 'campaign-link-openconfig' ]]; then plan='eos-link-openconfig-v1'; fi
    run_bounded 600 "$campaign_log" python3 "$SCRIPT_DIR/campaign/run.py" "$cid" "$plan" || return $?
    echo "EOS $variant CLI readbacks matched."
    return 0
  fi
  if [[ "$mode" == 'campaign-routing' ]]; then
    local campaign_log="$CACHE_ROOT/routing-campaign-session.log"
    if run_bounded 600 "$campaign_log" python3 \
      "$SCRIPT_DIR/campaign/run.py" "$cid" eos-routing-native-v1; then
      echo "EOS routing feature readbacks matched the fixed allowlists."
      return 0
    else
      local campaign_status=$?
      echo 'EOS routing feature campaign stopped or has unmatched cases. Review private results in the EOS cache.' >&2
      return "$campaign_status"
    fi
  fi
  if [[ "$mode" == 'campaign-nat-static' ]]; then
    local campaign_log="$CACHE_ROOT/nat-static-campaign-session.log"
    if run_bounded 600 "$campaign_log" python3 \
      "$SCRIPT_DIR/campaign/run.py" "$cid" eos-nat44-static-v1; then
      echo "EOS static NAT44 CLI readbacks matched the fixed allowlists."
      return 0
    else
      local campaign_status=$?
      echo 'EOS static NAT44 campaign stopped or has unmatched cases. Review private results in the EOS cache.' >&2
      return "$campaign_status"
    fi
  fi
  if [[ "$mode" == 'campaign-switch' || "$mode" == 'campaign-targets' ]]; then
    local case_set='eos-l2-services-v1'
    if [[ "$mode" == 'campaign-targets' ]]; then
      case_set='eos-switch-targets-v1'
    fi
    local campaign_log="$CACHE_ROOT/switch-campaign-session.log"
    if run_bounded 600 "$campaign_log" python3 \
      "$SCRIPT_DIR/campaign/run.py" "$cid" "$case_set"; then
      echo 'EOS switching service readbacks matched the fixed allowlists.'
      return 0
    else
      local campaign_status=$?
      echo 'EOS switching service campaign stopped or has unmatched cases. Review private results in the EOS cache.' >&2
      return "$campaign_status"
    fi
  fi
  local routing_session="$SCRIPT_DIR/routing_session.py"
  if [[ "$mode" == bgp-openconfig ]]; then
    mode=peer
    routing_session="$SCRIPT_DIR/peer/openconfig_session.py"
  fi
  if [[ "$mode" == 'routing' || "$mode" == 'peer' ]]; then
    local routing_capture_dir="$CAPTURE_DIR/routing"
    mkdir -p "$routing_capture_dir"
    chmod 700 "$routing_capture_dir"
    local session_log="$routing_capture_dir/session.log"
    if [[ "$mode" == 'peer' ]]; then
      session_log="$routing_capture_dir/peer-routing-session.log"
    fi
    if run_bounded 900 "$session_log" python3 \
      "$routing_session" "$cid" "$routing_capture_dir"; then
      chmod 600 "$session_log"
      if [[ "$mode" == 'peer' ]]; then
        local namespace_log="$routing_capture_dir/peer-namespace-setup.log"
        local peer_log="$routing_capture_dir/peer-session.log"
        if run_bounded 40 "$namespace_log" python3 "$SCRIPT_DIR/peer/prepare.py" "$cid"; then
          chmod 600 "$namespace_log"
        else
          local setup_status=$?
          chmod 600 "$namespace_log" 2>/dev/null || true
          echo 'cEOS peer namespace setup failed closed; private output is in the external routing cache.' >&2
          return "$setup_status"
        fi
        if run_bounded 240 "$peer_log" python3 "$SCRIPT_DIR/peer/invoke.py" "$cid"; then
          chmod 600 "$peer_log"
          echo "Local BGP peer exchange and withdrawal passed; sanitized readback is under $CACHE_ROOT/peer/."
        else
          local peer_status=$?
          chmod 600 "$peer_log" 2>/dev/null || true
          echo 'Local BGP peer check failed; private milestone output is in the external routing cache.' >&2
          return "$peer_status"
        fi
      fi
      return 0
    else
      local status=$?
      chmod 600 "$session_log" 2>/dev/null || true
      echo "cEOS routing CLI check failed; sanitized output is in $session_log" >&2
      return "$status"
    fi
  fi
  if run_bounded 900 "$CAPTURE_DIR/session.log" python3 "$SCRIPT_DIR/cli_session.py" "$cid" "$CAPTURE_DIR"; then
    chmod 600 "$CAPTURE_DIR/session.log"
    docker logs "$cid" >"$CACHE_ROOT/container.log" 2>&1 || true
    chmod 600 "$CACHE_ROOT/container.log" 2>/dev/null || true
  else
    local status=$?
    chmod 600 "$CAPTURE_DIR/session.log" 2>/dev/null || true
    docker logs "$cid" >"$CACHE_ROOT/container.log" 2>&1 || true
    chmod 600 "$CACHE_ROOT/container.log" 2>/dev/null || true
    run_bounded 30 "$CACHE_ROOT/guest-logs-private.log" docker exec "$cid" /bin/sh -c \
      'journalctl -b -n 250 --no-pager 2>&1; for f in /var/log/messages; do test ! -r "$f" || tail -n 250 "$f"; done; find /var/log/agents -maxdepth 1 -type f -print -exec tail -n 80 {} \; 2>/dev/null' || true
    chmod 600 "$CACHE_ROOT/guest-logs-private.log" 2>/dev/null || true
    echo "cEOS CLI check failed; private process output is in $CAPTURE_DIR/session.log" >&2
    return "$status"
  fi
}

start_container() {
  local mode="${1:-baseline}" scenario="${1:-baseline}"
  # These tests share the isolated routing guest and private Ethernet links.
  if [[ "$scenario" == static-traffic || "$scenario" == acl-traffic || "$scenario" == acl-icmp || "$scenario" == nat-traffic ]]; then mode=static-paths; fi
  # Use the same isolated switch as the view check. No network peer is needed.
  if [[ "$scenario" == macsec || "$scenario" == macsec-portable || "$scenario" == environment ]]; then mode=views; fi
  if [[ "$scenario" == macsec-attachment || "$scenario" == learning || "$scenario" == stp_live || "$scenario" == stp-recovery || "$scenario" == stp-precedence ]]; then mode=fdb; fi
  if [[ "$scenario" == isis-exchange ]]; then mode=isis-peer; fi
  if [[ "$scenario" == ospf-portable || "$scenario" == pause-link || "$scenario" == pause-priority || "$scenario" == acl-portable ]]; then mode=rip-peer; fi
  if [[ "$scenario" == dcbx || "$scenario" == lldp || "$scenario" == vmtracer || "$scenario" == extranet || "$scenario" == extranet-offset ]]; then mode=rip-peer; fi
  if [[ "$scenario" == l2_forwarding || "$scenario" == link-alerts ]]; then mode=ethernet-security; fi
  if [[ "$scenario" == bgp-openconfig || "$scenario" == bgp-reflector ]]; then mode=peer; fi
  if [[ "$scenario" == policy-openconfig || "$scenario" == policy-preference || "$scenario" == policy-competing || "$scenario" == vxlan-traffic || "$scenario" == vxlan-translated || "$scenario" == evpn-traffic || "$scenario" == evpn-multiple ]]; then mode=policy; fi
  if [[ "$scenario" == ipv6-filter-restart ]]; then mode=ipv6-policy; fi
  if [[ "$scenario" == ztp-boot ]]; then mode=views; fi
  if [[ "$scenario" == campaign-esi || "$scenario" == campaign-esi-replay ]]; then mode=campaign-fabric; fi
  [[ "$mode" == 'netconf-read' || "$mode" == 'baseline' || "$mode" == 'telemetry' || "$mode" == 'apis' || "$mode" == 'bindings' || "$mode" == 'banners' || "$mode" == 'declarations' || "$mode" == 'repositories' || "$mode" == 'hierarchy' || "$mode" == 'repo-update' || "$mode" == 'vlan-restart' || "$mode" == 'vlan-path' || "$mode" == 'ethernet-security' || "$mode" == 'pvlan-forwarding' || "$mode" == 'source-guard' || "$mode" == 'views' || "$mode" == 'secondary' || "$mode" == 'smart-relay' || "$mode" == 'client-lease' || "$mode" == 'static-paths' || "$mode" == 'management' || "$mode" == 'transactions' || "$mode" == 'timed-session' || "$mode" == 'macsec-status' || "$mode" == 'dns-order' || "$mode" == 'stp-guard' || "$mode" == 'stp-filter' || "$mode" == 'license-help' || "$mode" == 'ospf-paths' || "$mode" == 'fdb' || "$mode" == 'fdb-context' || "$mode" == 'bfd-static' || "$mode" == 'bfd-auto' || "$mode" == 'bfd-distance' || "$mode" == 'bfd-help' || "$mode" == 'routing' || "$mode" == 'peer' || "$mode" == 'campaign' || "$mode" == 'campaign-nat-static' || "$mode" == 'campaign-routing' || "$mode" == 'campaign-gateway' || "$mode" == 'campaign-gateway-2' || "$mode" == 'campaign-gateway-3' || "$mode" == 'campaign-interconnect' || "$mode" == 'campaign-interconnect-routing' || "$mode" == 'campaign-interconnect-distinct' || "$mode" == 'campaign-ethernet-policy' || "$mode" == 'campaign-standard-acl' || "$mode" == 'campaign-icmp6' || "$mode" == 'campaign-icmp6-names' || "$mode" == 'campaign-icmp6-neighbors' || "$mode" == 'campaign-route-metric' || "$mode" == 'campaign-route-metric-2' || "$mode" == 'campaign-prefix-limits' || "$mode" == 'campaign-prefix-limits-2' || "$mode" == 'campaign-pref64' || "$mode" == 'campaign-pref64-multi' || "$mode" == 'campaign-communities' || "$mode" == 'campaign-largecomm' || "$mode" == 'campaign-largecomm-decimal' || "$mode" == 'campaign-access-edge' || "$mode" == 'campaign-ethernet-limits' || "$mode" == 'mtu-path' || "$mode" == 'campaign-ethernet-policy-4' || "$mode" == 'campaign-ethernet-policy-3' || "$mode" == 'campaign-ethernet-policy-2' || "$mode" == 'campaign-isis-mt' || "$mode" == 'campaign-mac-aging' || "$mode" == 'campaign-multicast' || "$mode" == 'campaign-services' || "$mode" == 'campaign-compat' || "$mode" == 'campaign-wan' || "$mode" == 'campaign-stp' || "$mode" == 'campaign-mlag' || "$mode" == 'campaign-copp' || "$mode" == 'campaign-gtsm' || "$mode" == 'campaign-counters' || "$mode" == 'campaign-link' || "$mode" == 'campaign-link-retry' || "$mode" == 'campaign-link-storm' || "$mode" == 'campaign-dcbx' || "$mode" == 'campaign-link-openconfig' || "$mode" == 'campaign-pbr' || "$mode" == 'campaign-pbr-numbered' || "$mode" == 'campaign-access' || "$mode" == 'campaign-fabric' || "$mode" == 'campaign-management-retry' || "$mode" == 'campaign-management' || "$mode" == 'campaign-pvlan' || "$mode" == 'campaign-servers' || "$mode" == 'qinq' || "$mode" == 'campaign-rip-filters' || "$mode" == 'campaign-aaa' || "$mode" == 'campaign-ospfv3' || "$mode" == 'campaign-flowspec' || "$mode" == 'campaign-queues' || "$mode" == 'campaign-segment' || "$mode" == 'campaign-carrier' || "$mode" == 'campaign-dhcpv6' || "$mode" == 'campaign-fabric-canonical' || "$mode" == 'campaign-mirror-security' || "$mode" == 'campaign-mirror-routing' || "$mode" == 'campaign-span-compact' || "$mode" == 'campaign-https-disabled' || "$mode" == 'campaign-routed-vrf' || "$mode" == 'campaign-dhcp-client' || "$mode" == 'campaign-wired-auth' || "$mode" == 'campaign-interface-events' || "$mode" == 'vrrp' || "$mode" == 'isis-peer' || "$mode" == 'isis-passive' || "$mode" == 'isis-passive-interface-reset' || "$mode" == 'lacp-peer' || "$mode" == 'lacp-minimum' || "$mode" == 'rip-peer' || "$mode" == 'rip-tagged' || "$mode" == 'rip-tagged-global' || "$mode" == 'rip-tagged-staged' || "$mode" == 'rip-tagged-transition' || "$mode" == 'rip-static' || "$mode" == 'rip-export' || "$mode" == 'rip-partner-a' || "$mode" == 'rip-partner-b' || "$mode" == 'rip-partner-c' || "$mode" == 'rip-partner-d' || "$mode" == 'rip-window-b' || "$mode" == 'rip-window-c' || "$mode" == 'campaign-switch' || "$mode" == 'campaign-targets' || "$mode" == 'policy-continue' || "$mode" == 'limit-hard' || "$mode" == 'limit-count' || "$mode" == 'limit-percent' || "$mode" == 'limit-combined' || "$mode" == 'limit-warning' || "$mode" == 'limit-unlimited' || "$mode" == 'policy-med' || "$mode" == 'policy-standard' || "$mode" == 'policy-extended' || "$mode" == 'policy-large' || "$mode" == 'policy-large-additive' || "$mode" == 'policy-large-disabled' || "$mode" == 'policy' || "$mode" == 'ipv6-policy' ]] || {
    echo 'Unknown cEOS run mode.' >&2; exit 2;
  }
  need_cmd docker
  need_cmd shasum
  need_cmd python3
  verify_image
  docker image inspect "$IMAGE_TAG" >/dev/null 2>&1 || {
    echo "Local image $IMAGE_TAG is missing; run load first." >&2; exit 1;
  }
  local architecture
  architecture="$(docker image inspect --format '{{.Architecture}}' "$IMAGE_TAG")"
  [[ "$architecture" == 'arm64' ]] || {
    echo "Expected ARM64 cEOS image, found architecture $architecture." >&2; exit 1;
  }
  local conflict ready=0
  conflict="$(exact_name_id)"
  [[ -z "$conflict" ]] || { echo "Container name conflict (${LAB_NAME}); refusing reuse or removal." >&2; exit 1; }
  umask 077
  mkdir -p "$CACHE_ROOT" "$CAPTURE_DIR"
  chmod 700 "$CACHE_ROOT" "$CAPTURE_DIR"
  if [[ "$mode" == 'telemetry' ]]; then
    need_cmd go
    local bin_dir
    mkdir -m700 "$CAPTURE_DIR/telemetry"
    bin_dir="$(cd "$CAPTURE_DIR/telemetry" && pwd)"
    (cd "$SCRIPT_DIR/telemetry/client" && CGO_ENABLED=0 GOOS=linux GOARCH=arm64 GOMAXPROCS=2 \
      go build -mod=readonly -trimpath -o "$bin_dir/client" .)
    chmod 0555 "$bin_dir/client"
  fi
  local -a device_args=()
  local init_script='mount -t cgroup2 -o nsdelegate none /sys/fs/cgroup || exit 1; exec /sbin/init "$@"'
  if [[ "$mode" == 'telemetry' || "$mode" == 'apis' || "$mode" == 'bindings' || "$mode" == 'banners' || "$mode" == 'declarations' || "$mode" == 'repositories' || "$mode" == 'hierarchy' || "$mode" == 'repo-update' || "$mode" == 'vlan-restart' || "$mode" == 'vlan-path' || "$mode" == 'ethernet-security' || "$mode" == 'pvlan-forwarding' || "$mode" == 'source-guard' || "$mode" == 'views' || "$mode" == 'secondary' || "$mode" == 'smart-relay' || "$mode" == 'client-lease' || "$mode" == 'static-paths' || "$mode" == 'management' || "$mode" == 'transactions' || "$mode" == 'timed-session' || "$mode" == 'macsec-status' || "$mode" == 'dns-order' || "$mode" == 'stp-guard' || "$mode" == 'stp-filter' || "$mode" == 'license-help' || "$mode" == 'ospf-paths' || "$mode" == 'fdb' || "$mode" == 'fdb-context' || "$mode" == 'bfd-static' || "$mode" == 'bfd-auto' || "$mode" == 'bfd-distance' || "$mode" == 'bfd-help' || "$mode" == 'routing' || "$mode" == 'peer' || "$mode" == 'campaign' || "$mode" == 'campaign-nat-static' || "$mode" == 'campaign-routing' || "$mode" == 'campaign-multicast' || "$mode" == 'campaign-services' || "$mode" == 'campaign-compat' || "$mode" == 'campaign-wan' || "$mode" == 'campaign-stp' || "$mode" == 'campaign-mlag' || "$mode" == 'campaign-copp' || "$mode" == 'campaign-gtsm' || "$mode" == 'campaign-gateway' || "$mode" == 'campaign-gateway-2' || "$mode" == 'campaign-gateway-3' || "$mode" == 'campaign-interconnect' || "$mode" == 'campaign-interconnect-routing' || "$mode" == 'campaign-interconnect-distinct' || "$mode" == 'campaign-ethernet-policy' || "$mode" == 'campaign-standard-acl' || "$mode" == 'campaign-icmp6' || "$mode" == 'campaign-icmp6-names' || "$mode" == 'campaign-icmp6-neighbors' || "$mode" == 'campaign-route-metric' || "$mode" == 'campaign-route-metric-2' || "$mode" == 'campaign-prefix-limits' || "$mode" == 'campaign-prefix-limits-2' || "$mode" == 'campaign-pref64' || "$mode" == 'campaign-pref64-multi' || "$mode" == 'campaign-communities' || "$mode" == 'campaign-largecomm' || "$mode" == 'campaign-largecomm-decimal' || "$mode" == 'campaign-access-edge' || "$mode" == 'campaign-ethernet-limits' || "$mode" == 'mtu-path' || "$mode" == 'campaign-ethernet-policy-4' || "$mode" == 'campaign-ethernet-policy-3' || "$mode" == 'campaign-ethernet-policy-2' || "$mode" == 'campaign-isis-mt' || "$mode" == 'campaign-mac-aging' || "$mode" == 'campaign-counters' || "$mode" == 'campaign-link' || "$mode" == 'campaign-link-retry' || "$mode" == 'campaign-link-storm' || "$mode" == 'campaign-dcbx' || "$mode" == 'campaign-link-openconfig' || "$mode" == 'campaign-pbr' || "$mode" == 'campaign-pbr-numbered' || "$mode" == 'campaign-access' || "$mode" == 'campaign-fabric' || "$mode" == 'campaign-management-retry' || "$mode" == 'campaign-management' || "$mode" == 'campaign-pvlan' || "$mode" == 'campaign-servers' || "$mode" == 'qinq' || "$mode" == 'campaign-rip-filters' || "$mode" == 'campaign-aaa' || "$mode" == 'campaign-ospfv3' || "$mode" == 'campaign-flowspec' || "$mode" == 'campaign-queues' || "$mode" == 'campaign-segment' || "$mode" == 'campaign-carrier' || "$mode" == 'campaign-dhcpv6' || "$mode" == 'campaign-fabric-canonical' || "$mode" == 'campaign-mirror-security' || "$mode" == 'campaign-mirror-routing' || "$mode" == 'campaign-span-compact' || "$mode" == 'campaign-https-disabled' || "$mode" == 'campaign-routed-vrf' || "$mode" == 'campaign-dhcp-client' || "$mode" == 'campaign-wired-auth' || "$mode" == 'vrrp' || "$mode" == 'isis-peer' || "$mode" == 'isis-passive' || "$mode" == 'isis-passive-interface-reset' || "$mode" == 'lacp-peer' || "$mode" == 'lacp-minimum' || "$mode" == 'rip-peer' || "$mode" == 'rip-tagged' || "$mode" == 'rip-tagged-global' || "$mode" == 'rip-tagged-staged' || "$mode" == 'rip-tagged-transition' || "$mode" == 'rip-static' || "$mode" == 'rip-export' || "$mode" == 'rip-partner-a' || "$mode" == 'rip-partner-b' || "$mode" == 'rip-partner-c' || "$mode" == 'rip-partner-d' || "$mode" == 'rip-window-b' || "$mode" == 'rip-window-c' || "$mode" == 'campaign-switch' || "$mode" == 'campaign-targets' || "$mode" == 'policy-continue' || "$mode" == 'limit-hard' || "$mode" == 'limit-count' || "$mode" == 'limit-percent' || "$mode" == 'limit-combined' || "$mode" == 'limit-warning' || "$mode" == 'limit-unlimited' || "$mode" == 'policy-med' || "$mode" == 'policy-standard' || "$mode" == 'policy-extended' || "$mode" == 'policy-large' || "$mode" == 'policy-large-additive' || "$mode" == 'policy-large-disabled' || "$mode" == 'policy' || "$mode" == 'ipv6-policy' ]]; then
    device_args+=(--device=/dev/net/tun:/dev/net/tun:rw)
    # Keep /proc/sys read-only. Only VRF trials need network settings in
    # namespaces created after startup. Other modes keep the narrower mounts.
    init_script='if [ "${ROSETTA_EOS_VRF_STACKS:-0}" = 1 ]; then
  # An ipv4 or ipv6 bind mount resolves only in the starting network namespace.
  # Bind the private network subtree before EOS creates any additional VRFs.
  [ -f /.dockerenv ] && [ "$(ip -o link show up | cut -d: -f2 | tr -d " ")" = lo ] || exit 1
  [ ! -w /proc/sys/kernel/hostname ] && [ ! -w /proc/sys/vm/swappiness ] || exit 1
  mount --bind /proc/sys/net /proc/sys/net || exit 1
  mount -o remount,bind,rw,nosuid,nodev,noexec /proc/sys/net || exit 1
  check_stack="test -w /proc/sys/net/ipv4/ip_forward &&
  test -w /proc/sys/net/ipv6/conf/all/forwarding &&
  test ! -w /proc/sys/kernel/hostname &&
  test ! -w /proc/sys/vm/swappiness"
  sh -ec "$check_stack" || exit 1
  unshare --net sh -ec "$check_stack" || exit 1
else
  for family in ipv4 ipv6; do
    dir=/proc/sys/net/$family
    mount --bind "$dir" "$dir" || exit 1
    mount -o remount,bind,rw,nosuid,nodev,noexec "$dir" || exit 1
  done
fi
ip link add eth0 type veth peer name labmgmt0 || exit 1
ip link set eth0 up || exit 1
ip addr add 172.31.255.1/30 dev labmgmt0 || exit 1
ip link set labmgmt0 up || exit 1
if [ "${ROSETTA_EOS_ZTP:-0}" = 1 ]; then
  # Guest initialization replaces /tmp. Keep the bounded observer on its private flash.
  tcpdump -p -l -nn -v -i labmgmt0 -c 8 "udp src port 68 and udp dst port 67" >/mnt/flash/.rosetta-ztp.log 2>&1 &
  echo "$!" >/mnt/flash/.rosetta-ztp.pid
fi
ip link add eth1 type veth peer name labdata0 || exit 1
ip link set eth1 up || exit 1
ip addr add 192.0.2.102/30 dev labdata0 || exit 1
ip link set labdata0 up || exit 1
if [ "${ROSETTA_EOS_CAMPAIGN:-0}" = 1 ]; then
  ip link add eth2 type veth peer name labacl0 || exit 1
  ip link set eth2 up || exit 1
  ip link set labacl0 up || exit 1
fi
if [ "${ROSETTA_EOS_RIP_STATIC:-0}" = 1 ]; then
  ip link add eth2 type veth peer name labrip2 || exit 1
  ip link set eth2 up || exit 1
  ip link set labrip2 up || exit 1
fi
if [ "${ROSETTA_EOS_ACCESS:-0}" = 1 ]; then
  for n in 2 3; do
    ip link add "eth$n" type veth peer name "labaccess$n" || exit 1
    ip link set "eth$n" up || exit 1
    ip link set "labaccess$n" up || exit 1
    if [ "${ROSETTA_EOS_MTU:-0}" = 1 ]; then
      ip link set "eth$n" mtu 9600 || exit 1
      ip link set "labaccess$n" mtu 9600 || exit 1
    fi
  done
fi
if [ "${ROSETTA_EOS_STATIC_PATHS:-0}" = 1 ]; then
  # Each virtual next hop has to respond to neighbor discovery on its own link.
  ip addr add 198.51.100.2/29 dev labaccess2 || exit 1
  ip addr add 198.51.100.10/29 dev labaccess3 || exit 1
  if [ "${ROSETTA_EOS_STATIC_TRAFFIC:-0}" = 1 ]; then
    for n in 4 5; do
      ip link add "eth$n" type veth peer name "labaccess$n" || exit 1
      ip link set "eth$n" up || exit 1
      ip link set "labaccess$n" up || exit 1
    done
  fi
fi
if [ "${ROSETTA_EOS_SWITCH:-0}" = 1 ]; then
  for n in 2 3 4 5 6 7; do
    ip link add "eth$n" type veth peer name "labsw$n" || exit 1
    ip link set "eth$n" up || exit 1
    if [ "${ROSETTA_EOS_QUIET_PEERS:-0}" = 1 ]; then
      # Avoid automatic IPv6 traffic on just the private test endpoints.
      echo 1 > "/proc/sys/net/ipv6/conf/labsw$n/disable_ipv6" || exit 1
    fi
    ip link set "labsw$n" up || exit 1
  done
fi
mount -t cgroup2 -o nsdelegate none /sys/fs/cgroup || exit 1
exec /sbin/init "$@"'
  fi
  local campaign_env=()
  if [[ "$scenario" == ztp-boot ]]; then
    campaign_env+=(--env ROSETTA_EOS_ZTP=1)
  fi
  if [[ "$scenario" == ipv6-filter-restart ]]; then
    campaign_env+=(--env ROSETTA_EOS_CAMPAIGN=1)
  fi
  case "$mode" in
    static-paths|rip-tagged|rip-tagged-staged|rip-tagged-transition)
      campaign_env+=(--env ROSETTA_EOS_VRF_STACKS=1)
      ;;
  esac
  if [[ "$scenario" == policy-competing || "$scenario" == vxlan-traffic || "$scenario" == vxlan-translated || "$scenario" == evpn-traffic || "$scenario" == evpn-multiple ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1)
  elif [[ "$mode" == 'vrrp' || "$mode" == 'campaign' || "$mode" == 'campaign-mirror-security' || "$mode" == 'campaign-mirror-routing' || "$mode" == 'campaign-span-compact' || "$mode" == 'campaign-https-disabled' ]]; then
    campaign_env+=(--env ROSETTA_EOS_CAMPAIGN=1)
  elif [[ "$mode" == 'campaign-dcbx' || "$mode" == 'campaign-ethernet-policy' || "$mode" == 'campaign-standard-acl' || "$mode" == 'campaign-icmp6' || "$mode" == 'campaign-icmp6-names' || "$mode" == 'campaign-icmp6-neighbors' || "$mode" == 'campaign-route-metric' || "$mode" == 'campaign-route-metric-2' || "$mode" == 'campaign-prefix-limits' || "$mode" == 'campaign-prefix-limits-2' || "$mode" == 'campaign-pref64' || "$mode" == 'campaign-pref64-multi' || "$mode" == 'campaign-communities' || "$mode" == 'campaign-largecomm' || "$mode" == 'campaign-largecomm-decimal' || "$mode" == 'campaign-access-edge' || "$mode" == 'campaign-ethernet-policy-4' || "$mode" == 'campaign-ethernet-policy-3' || "$mode" == 'campaign-ethernet-policy-2' || "$mode" == 'campaign-isis-mt' || "$mode" == 'campaign-pbr' || "$mode" == 'campaign-pbr-numbered' || "$mode" == 'campaign-access' || "$mode" == 'campaign-fabric' || "$mode" == 'campaign-management-retry' || "$mode" == 'campaign-management' || "$mode" == 'campaign-pvlan' || "$mode" == 'campaign-servers' || "$mode" == 'qinq' || "$mode" == 'campaign-rip-filters' || "$mode" == 'campaign-aaa' || "$mode" == 'campaign-ospfv3' || "$mode" == 'campaign-flowspec' || "$mode" == 'campaign-queues' || "$mode" == 'campaign-segment' || "$mode" == 'campaign-carrier' || "$mode" == 'campaign-dhcpv6' || "$mode" == 'campaign-fabric-canonical' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1)
  elif [[ "$mode" == 'rip-tagged' || "$mode" == 'rip-tagged-global' || "$mode" == 'rip-tagged-staged' || "$mode" == 'rip-tagged-transition' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1 --env ROSETTA_EOS_RIP_TAGGED=1)
  elif [[ "$mode" == 'static-paths' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1 --env ROSETTA_EOS_STATIC_PATHS=1)
    if [[ "$scenario" == static-traffic || "$scenario" == acl-traffic || "$scenario" == acl-icmp || "$scenario" == nat-traffic ]]; then
      campaign_env+=(--env ROSETTA_EOS_STATIC_TRAFFIC=1)
    fi
  elif [[ "$mode" == 'client-lease' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1 --env ROSETTA_EOS_DHCP_CLIENT=1)
  elif [[ "$mode" == 'smart-relay' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1 --env ROSETTA_EOS_SMART_RELAY=1)
  elif [[ "$mode" == 'mtu-path' ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1 --env ROSETTA_EOS_MTU=1)
  elif [[ "$mode" == bfd-* ]]; then
    campaign_env+=(--env ROSETTA_EOS_ACCESS=1)
  elif [[ "$mode" == "vlan-restart" || "$mode" == "vlan-path" || "$mode" == "ethernet-security" || "$mode" == "pvlan-forwarding" || "$mode" == "source-guard" || "$mode" == "campaign-ethernet-limits" || "$mode" == "views" || "$mode" == "secondary" || "$mode" == "management" || "$mode" == "transactions" || "$mode" == "timed-session" || "$mode" == "macsec-status" || "$mode" == "dns-order" || "$mode" == "stp-guard" || "$mode" == "stp-filter" || "$mode" == "license-help" || "$mode" == "ospf-paths" || "$mode" == "fdb" || "$mode" == "fdb-context" || "$mode" == "campaign-switch" || "$mode" == "campaign-targets" || "$mode" == "campaign-wired-auth" || "$mode" == "campaign-interface-events" || "$mode" == "lacp-peer" || "$mode" == "lacp-minimum" ]]; then
    campaign_env+=(--env ROSETTA_EOS_SWITCH=1)
    if [[ "$mode" == "vlan-restart" || "$mode" == "vlan-path" || "$mode" == "ethernet-security" || "$mode" == "pvlan-forwarding" ]]; then
      campaign_env+=(--env ROSETTA_EOS_QUIET_PEERS=1)
    fi
  elif [[ "$mode" == "rip-static" || "$mode" == "rip-export" ]]; then
    campaign_env+=(--env ROSETTA_EOS_RIP_STATIC=1)
  fi
  OWNED_CID="$(docker create \
    --name "$LAB_NAME" \
    --label opennv.rosetta.owner=lab-eos \
    --network none \
    ${device_args[@]+"${device_args[@]}"} \
    --cpus 1 \
    --memory 3g \
    --memory-swap 3g \
    --cgroupns private \
    --tmpfs /sys/fs/cgroup:rw,nosuid,nodev,noexec,mode=755,size=64m \
    --cap-add NET_ADMIN \
    --cap-add SYS_ADMIN \
    --cap-add SYS_NICE \
    --cap-add SYS_RESOURCE \
    --env INTFTYPE=eth \
    --env ETBA=1 \
    --env SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1 \
    --env CEOS=1 \
    --env EOS_PLATFORM=ceoslab \
    --env container=docker \
    --env MAPETH0=1 \
    --env MGMT_INTF=eth0 \
    ${campaign_env[@]+"${campaign_env[@]}"} \
    --entrypoint /bin/sh \
    "$IMAGE_TAG" \
    -c "$init_script" \
    ceos-init \
    systemd.setenv=INTFTYPE=eth \
    systemd.setenv=ETBA=1 \
    systemd.setenv=SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1 \
    systemd.setenv=CEOS=1 \
    systemd.setenv=EOS_PLATFORM=ceoslab \
    systemd.setenv=container=docker \
    systemd.setenv=MAPETH0=1 \
    systemd.setenv=MGMT_INTF=eth0 \
    systemd.log_target=console \
    systemd.log_level=debug)"
  printf '%s\n' "$OWNED_CID" > "${CONTAINER_PATH}.part"
  mv "${CONTAINER_PATH}.part" "$CONTAINER_PATH"
  docker start "$OWNED_CID" >/dev/null

  local deadline=$((SECONDS + 360))
  while (( SECONDS < deadline )); do
    if [[ "$(docker inspect --format '{{.State.Running}}' "$OWNED_CID")" != 'true' ]]; then
      if [[ "$mode" == 'baseline' ]]; then
        docker logs "$OWNED_CID" >"$CACHE_ROOT/container.log" 2>&1 || true
      fi
      docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}}' \
        "$OWNED_CID" >"$CACHE_ROOT/container-state.log" 2>/dev/null || true
      chmod 600 "$CACHE_ROOT/container-state.log" 2>/dev/null || true
      if [[ "$mode" == 'baseline' ]]; then
        chmod 600 "$CACHE_ROOT/container.log" 2>/dev/null || true
        echo "cEOS container exited before CLI readiness; private diagnostics are in $CACHE_ROOT." >&2
      else
        echo 'cEOS routing container exited before CLI readiness.' >&2
      fi
      exit 1
    fi
    if [[ "$mode" == 'campaign-dcbx' || "$mode" == 'netconf-read' || "$mode" == 'telemetry' || "$mode" == 'apis' || "$mode" == 'bindings' || "$mode" == 'banners' || "$mode" == 'declarations' || "$mode" == 'repositories' || "$mode" == 'hierarchy' || "$mode" == 'repo-update' || "$mode" == 'vlan-restart' || "$mode" == 'vlan-path' || "$mode" == 'ethernet-security' || "$mode" == 'pvlan-forwarding' || "$mode" == 'source-guard' || "$mode" == 'views' || "$mode" == 'secondary' || "$mode" == 'smart-relay' || "$mode" == 'client-lease' || "$mode" == 'static-paths' || "$mode" == 'management' || "$mode" == 'transactions' || "$mode" == 'timed-session' || "$mode" == 'macsec-status' || "$mode" == 'dns-order' || "$mode" == 'stp-guard' || "$mode" == 'stp-filter' || "$mode" == 'license-help' || "$mode" == 'ospf-paths' || "$mode" == 'fdb' || "$mode" == 'fdb-context' || "$mode" == 'bfd-static' || "$mode" == 'bfd-auto' || "$mode" == 'bfd-distance' || "$mode" == 'bfd-help' || "$mode" == 'routing' || "$mode" == 'peer' || "$mode" == 'campaign' || "$mode" == 'campaign-nat-static' || "$mode" == 'campaign-routing' || "$mode" == 'campaign-gateway' || "$mode" == 'campaign-gateway-2' || "$mode" == 'campaign-gateway-3' || "$mode" == 'campaign-interconnect' || "$mode" == 'campaign-interconnect-routing' || "$mode" == 'campaign-interconnect-distinct' || "$mode" == 'campaign-ethernet-policy' || "$mode" == 'campaign-standard-acl' || "$mode" == 'campaign-icmp6' || "$mode" == 'campaign-icmp6-names' || "$mode" == 'campaign-icmp6-neighbors' || "$mode" == 'campaign-route-metric' || "$mode" == 'campaign-route-metric-2' || "$mode" == 'campaign-prefix-limits' || "$mode" == 'campaign-prefix-limits-2' || "$mode" == 'campaign-pref64' || "$mode" == 'campaign-pref64-multi' || "$mode" == 'campaign-communities' || "$mode" == 'campaign-largecomm' || "$mode" == 'campaign-largecomm-decimal' || "$mode" == 'campaign-access-edge' || "$mode" == 'campaign-ethernet-limits' || "$mode" == 'mtu-path' || "$mode" == 'campaign-ethernet-policy-4' || "$mode" == 'campaign-ethernet-policy-3' || "$mode" == 'campaign-ethernet-policy-2' || "$mode" == 'campaign-isis-mt' || "$mode" == 'campaign-mac-aging' || "$mode" == 'campaign-multicast' || "$mode" == 'campaign-services' || "$mode" == 'campaign-compat' || "$mode" == 'campaign-wan' || "$mode" == 'campaign-stp' || "$mode" == 'campaign-mlag' || "$mode" == 'campaign-copp' || "$mode" == 'campaign-gtsm' || "$mode" == 'campaign-counters' || "$mode" == 'campaign-link' || "$mode" == 'campaign-link-retry' || "$mode" == 'campaign-link-storm' || "$mode" == 'campaign-dcbx' || "$mode" == 'campaign-link-openconfig' || "$mode" == 'campaign-pbr' || "$mode" == 'campaign-pbr-numbered' || "$mode" == 'campaign-access' || "$mode" == 'campaign-fabric' || "$mode" == 'campaign-management-retry' || "$mode" == 'campaign-management' || "$mode" == 'campaign-pvlan' || "$mode" == 'campaign-servers' || "$mode" == 'qinq' || "$mode" == 'campaign-rip-filters' || "$mode" == 'campaign-aaa' || "$mode" == 'campaign-ospfv3' || "$mode" == 'campaign-flowspec' || "$mode" == 'campaign-queues' || "$mode" == 'campaign-segment' || "$mode" == 'campaign-carrier' || "$mode" == 'campaign-dhcpv6' || "$mode" == 'campaign-fabric-canonical' || "$mode" == 'campaign-mirror-security' || "$mode" == 'campaign-mirror-routing' || "$mode" == 'campaign-span-compact' || "$mode" == 'campaign-https-disabled' || "$mode" == 'campaign-routed-vrf' || "$mode" == 'campaign-dhcp-client' || "$mode" == 'campaign-wired-auth' || "$mode" == 'campaign-interface-events' || "$mode" == 'vrrp' || "$mode" == 'isis-peer' || "$mode" == 'isis-passive' || "$mode" == 'isis-passive-interface-reset' || "$mode" == 'lacp-peer' || "$mode" == 'lacp-minimum' || "$mode" == 'rip-peer' || "$mode" == 'rip-tagged' || "$mode" == 'rip-tagged-global' || "$mode" == 'rip-tagged-staged' || "$mode" == 'rip-tagged-transition' || "$mode" == 'rip-static' || "$mode" == 'rip-export' || "$mode" == 'rip-partner-a' || "$mode" == 'rip-partner-b' || "$mode" == 'rip-partner-c' || "$mode" == 'rip-partner-d' || "$mode" == 'rip-window-b' || "$mode" == 'rip-window-c' || "$mode" == 'campaign-switch' || "$mode" == 'campaign-targets' || "$mode" == 'policy-continue' || "$mode" == 'limit-hard' || "$mode" == 'limit-count' || "$mode" == 'limit-percent' || "$mode" == 'limit-combined' || "$mode" == 'limit-warning' || "$mode" == 'limit-unlimited' || "$mode" == 'policy-med' || "$mode" == 'policy-standard' || "$mode" == 'policy-extended' || "$mode" == 'policy-large' || "$mode" == 'policy-large-additive' || "$mode" == 'policy-large-disabled' || "$mode" == 'policy' || "$mode" == 'ipv6-policy' ]]; then
      if run_bounded 25 /dev/null docker exec "$OWNED_CID" Cli -p 15 -c 'show version' >/dev/null 2>&1; then
        ready=1
        break
      fi
    elif run_bounded 25 "$CAPTURE_DIR/readiness.log" docker exec "$OWNED_CID" Cli -p 15 -c 'show version'; then
      ready=1
      break
    fi
    sleep 5
  done
  if [[ "$ready" != 1 ]]; then
    if [[ "$mode" == 'baseline' ]]; then
      docker logs "$OWNED_CID" >"$CACHE_ROOT/container.log" 2>&1 || true
      chmod 600 "$CACHE_ROOT/container.log" 2>/dev/null || true
      echo "Timed out after six minutes waiting for cEOS CLI; private diagnostics are in $CACHE_ROOT." >&2
    else
      echo 'Timed out after six minutes waiting for cEOS routing CLI.' >&2
    fi
    exit 124
  fi
  if [[ "$command_name" == vrrp-left || "$command_name" == vrrp-right ]]; then
    # The pair supervisor keeps stdin open until the shared experiment ends.
    # EOF, timeout or interruption still runs this child's ownership-checked trap.
    printf '%s\n' "$OWNED_CID" > "$CACHE_ROOT/ready.part"
    mv "$CACHE_ROOT/ready.part" "$CACHE_ROOT/ready"
    local release
    IFS= read -r -t 600 release && [[ "$release" == stop ]]
    return
  fi
  run_configuration "$OWNED_CID" "$scenario"
}

command_name="${1:-help}"
case "$command_name" in
  verify)
    need_cmd shasum
    verify_image
    ;;
  batch-readback)
    [[ "${ROSETTA_BATCH_PROFILE:-}" == eos && "$#" -ge 3 ]] || exit 2
    shift
    readback_groups=("$@")
    start_container campaign-standard-acl
    ;;
  vrrp-left|vrrp-right)
    [[ "${ROSETTA_CACHE_DIR:-}" && ! -e "$CACHE_ROOT/ready" && ! -e "$CONTAINER_PATH" ]] || exit 2
    LAB_NAME="opennv-rosetta-lab-$command_name"
    start_container vrrp
    ;;
  load) load_image ;;
  start) start_container baseline ;;
  telemetry) start_container telemetry ;;
  netconf-read) start_container netconf-read ;;
  apis) start_container apis ;;
  banners) start_container banners ;;
  vlan-restart|vlan-path|ethernet-security|source-guard|views|secondary|smart-relay|client-lease|static-paths|management|transactions|timed-session|dns-order|stp-guard|stp-filter|license-help|macsec-status|macsec-portable|macsec-attachment|ospf-paths|fdb|fdb-context|bfd-static|bfd-auto|bfd-distance|bfd-help|declarations|repositories|hierarchy|repo-update) start_container "$command_name" ;;
  fdb-openconfig) start_container fdb-context ;;
  static-traffic) start_container static-traffic ;;
  link-alerts) start_container link-alerts ;;
  acl-traffic) start_container acl-traffic ;;
  nat-traffic) start_container nat-traffic ;;
  acl-icmp) start_container acl-icmp ;;
  environment) start_container environment ;;
  macsec) start_container macsec ;;
  dcbx) start_container dcbx ;;
  lldp) start_container lldp ;;
  vmtracer) start_container vmtracer ;;
  ospf-portable|pause-link|pause-priority|acl-portable) start_container "$command_name" ;;
  learning) start_container learning ;;
  stp-live) start_container stp_live ;;
  stp-recovery|stp-precedence) start_container "$command_name" ;;
  l2-forwarding) start_container l2_forwarding ;;
  bindings) start_container bindings ;;
  routing) start_container routing ;;
  peer) start_container peer ;;
  bgp-reflector) start_container bgp-reflector ;;
  bgp-openconfig) start_container bgp-openconfig ;;
  policy) start_container policy ;;
  policy-openconfig) start_container policy-openconfig ;;
  vxlan-translated) start_container vxlan-translated ;;
  evpn-traffic|evpn-multiple) start_container "$command_name" ;;
  vxlan-traffic) start_container vxlan-traffic ;;
  policy-competing) start_container policy-competing ;;
  policy-preference) start_container policy-preference ;;
  policy-continue) start_container policy-continue ;;
  policy-med) start_container policy-med ;;
  policy-standard) start_container policy-standard ;;
  policy-extended) start_container policy-extended ;;
  policy-large) start_container policy-large ;;
  policy-large-additive) start_container policy-large-additive ;;
  policy-large-disabled) start_container policy-large-disabled ;;
  limit-hard) start_container limit-hard ;;
  limit-count) start_container limit-count ;;
  limit-percent) start_container limit-percent ;;
  limit-combined) start_container limit-combined ;;
  limit-warning) start_container limit-warning ;;
  limit-unlimited) start_container limit-unlimited ;;
  ipv6-policy) start_container ipv6-policy ;;
  ztp-boot) start_container ztp-boot ;;
  ipv6-filter-restart) start_container ipv6-filter-restart ;;
  campaign) start_container campaign ;;
  campaign-pbr-numbered) start_container campaign-pbr-numbered ;;
  campaign-pbr) start_container campaign-pbr ;;
  campaign-fabric-canonical) start_container campaign-fabric-canonical ;;
  campaign-management-retry) start_container campaign-management-retry ;;
  campaign-management) start_container campaign-management ;;
  campaign-pvlan) start_container campaign-pvlan ;;
  pvlan-forwarding) start_container pvlan-forwarding ;;
  qinq) start_container qinq ;;
  campaign-rip-filters) start_container campaign-rip-filters ;;
  campaign-aaa) start_container campaign-aaa ;;
  campaign-ospfv3) start_container campaign-ospfv3 ;;
  campaign-flowspec) start_container campaign-flowspec ;;
  campaign-queues) start_container campaign-queues ;;
  campaign-segment) start_container campaign-segment ;;
  campaign-carrier) start_container campaign-carrier ;;
  campaign-dhcpv6) start_container campaign-dhcpv6 ;;
  campaign-servers) start_container campaign-servers ;;
  campaign-esi) start_container campaign-esi ;;
  campaign-esi-replay) start_container campaign-esi-replay ;;
  campaign-fabric) start_container campaign-fabric ;;
  campaign-access) start_container campaign-access ;;
  campaign-mirror-security) start_container campaign-mirror-security ;;
  campaign-mirror-routing) start_container campaign-mirror-routing ;;
  campaign-span-compact) start_container campaign-span-compact ;;
  campaign-https-disabled) start_container campaign-https-disabled ;;
  campaign-nat-static) start_container campaign-nat-static ;;
  campaign-routing) start_container campaign-routing ;;
  campaign-routed-vrf) start_container campaign-routed-vrf ;;
  campaign-wired-auth) start_container campaign-wired-auth ;;
  campaign-interface-events) start_container campaign-interface-events ;;
  campaign-dhcp-client) start_container campaign-dhcp-client ;;
  vrrp) start_container vrrp ;;
  lacp-minimum) start_container lacp-minimum ;;
  lacp-peer) start_container lacp-peer ;;
  isis-passive|isis-passive-interface-reset) start_container "$command_name" ;;
  isis-peer) start_container isis-peer ;;
  rip-tagged|rip-tagged-global|rip-tagged-staged|rip-tagged-transition) start_container "$command_name" ;;
  isis-exchange|extranet|extranet-offset) start_container "$command_name" ;;
  rip-peer) start_container rip-peer ;;
  rip-static) start_container rip-static ;;
  rip-export) start_container rip-export ;;
  rip-partner-a|rip-partner-b|rip-partner-c|rip-partner-d|rip-window-b|rip-window-c) start_container "$1" ;;
  campaign-stp) start_container campaign-stp ;;
  campaign-mlag) start_container campaign-mlag ;;
  campaign-gateway-3) start_container campaign-gateway-3 ;;
  campaign-gateway-2) start_container campaign-gateway-2 ;;
  campaign-gateway) start_container campaign-gateway ;;
  campaign-gtsm) start_container campaign-gtsm ;;
  campaign-copp) start_container campaign-copp ;;
  campaign-counters) start_container campaign-counters ;;
  campaign-link) start_container campaign-link ;;
  campaign-link-openconfig) start_container campaign-link-openconfig ;;
  campaign-dcbx) start_container campaign-dcbx ;;
  campaign-link-retry) start_container campaign-link-retry ;;
  campaign-link-storm) start_container campaign-link-storm ;;
  campaign-wan) start_container campaign-wan ;;
  campaign-compat) start_container campaign-compat ;;
  campaign-services) start_container campaign-services ;;
  campaign-multicast) start_container campaign-multicast ;;
  campaign-targets) start_container campaign-targets ;;
  campaign-switch) start_container campaign-switch ;;
  campaign-ethernet-policy) start_container campaign-ethernet-policy ;;
  campaign-icmp6-neighbors) start_container campaign-icmp6-neighbors ;;
  campaign-icmp6-names) start_container campaign-icmp6-names ;;
  campaign-icmp6) start_container campaign-icmp6 ;;
  campaign-standard-acl) start_container campaign-standard-acl ;;
  campaign-route-metric) start_container campaign-route-metric ;;
  campaign-pref64) start_container campaign-pref64 ;;
  campaign-pref64-multi) start_container campaign-pref64-multi ;;
  campaign-communities) start_container campaign-communities ;;
  campaign-largecomm-decimal) start_container campaign-largecomm-decimal ;;
  campaign-largecomm) start_container campaign-largecomm ;;
  campaign-prefix-limits-2) start_container campaign-prefix-limits-2 ;;
  campaign-prefix-limits) start_container campaign-prefix-limits ;;
  campaign-route-metric-2) start_container campaign-route-metric-2 ;;
  mtu-path) start_container mtu-path ;;
  campaign-ethernet-limits) start_container campaign-ethernet-limits ;;
  campaign-access-edge) start_container campaign-access-edge ;;
  campaign-ethernet-policy-4) start_container campaign-ethernet-policy-4 ;;
  campaign-ethernet-policy-3) start_container campaign-ethernet-policy-3 ;;
  campaign-ethernet-policy-2) start_container campaign-ethernet-policy-2 ;;
  campaign-isis-mt) start_container campaign-isis-mt ;;
  campaign-interconnect-distinct) start_container campaign-interconnect-distinct ;;
  campaign-interconnect-routing) start_container campaign-interconnect-routing ;;
  campaign-interconnect) start_container campaign-interconnect ;;
  campaign-mac-aging) start_container campaign-mac-aging ;;
  status)
    need_cmd docker
    cid="$(owned_container_id)"
    docker inspect --format 'ID={{.Id}} State={{.State.Status}} Name={{.Name}}' "$cid"
    ;;
  cleanup)
    need_cmd docker
    cid="$(owned_container_id)"
    remove_owned_container "$cid"
    rm -f "$CONTAINER_PATH"
    ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
