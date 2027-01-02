#!/usr/bin/env bash
set -euo pipefail

LAB_NAME='opennv-rosetta-lab'
if [[ "${ROSETTA_BATCH_PROFILE:-}" == 'c8000v' ]]; then LAB_NAME='opennv-rosetta-lab-c8000v'; fi
IMAGE_TAG='opennv-rosetta-c8000v:local'
EXPECTED_SHA512='4bada9586fe6caf77e39257bfb12090f01929dcf3102fd6fbfb44f5fd6b640167320c4e355e27015a00920de167330cc742db92a7310c451d1b50ded71edceac'
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
CACHE_ROOT="${ROSETTA_CACHE_DIR:-${HOME}/Library/Caches/opennv-rosetta/c8000v}"
IMAGE_PATH="${C8000V_IMAGE_PATH:-${HOME}/Downloads/c8000v-universalk9_8G_serial.17.18.05.qcow2}"
CAPTURE_DIR="${CACHE_ROOT}/captures"
CONTAINER_PATH="${CACHE_ROOT}/container.id"
OWNED_CID=''

usage() {
  cat <<'EOF'
Usage: lab/c8000v/run.sh COMMAND

Commands:
  build    build the arm64 runner image from the local Dockerfile
  start    create and start the isolated named container
  full     start once with the isolated streaming full-config readback mode
  rip-peer check live RIP advertisements, import controls, forwarding and withdrawal
  rip      check two isolated Ethernet ports and RIPv2 prefix filters
  edge     verify interface PAT, inbound BGP policy and per-port link notifications
  link-alerts   verify interface trap and logging suppression across carrier changes
  dual-wan      check primary, backup and restored Ethernet NAT paths and persistent UDP tuples
  subnet-nat    verify TCP and UDP translation across a routed IPv4 block
  vrf-static    check two overlapping servers with separate public IPv4 addresses
  vrf-mixed     verify per-VRF static NAT and interface overload on isolated Ethernet
  vrf-filter    verify WAN egress filtering and per-VRF NAT on isolated Ethernet
  vrf-idle      compare active, idle and reopened UDP translations on separate customer VLANs
  vrf-tcp       check four simultaneous TCP sessions using interface and pool overload
  vrf-pat       verify overlapping clients on two tagged Ethernet VRFs sharing one WAN address
  edge-traffic  also verify NAT traffic and replies on two isolated Ethernet links
  edge-filter   check input and output filters independently on a translated UDP port
  ethernet check Ethernet first and record individual uRPF/MPLS/LDP parser outcomes
  urpf     check fixed isolated dual-stack strict/loose uRPF command forms
  mpls     check isolated Ethernet /31 uRPF and MPLS/LDP configuration
  fabric   verify BGP EVPN first, then probe IOS XE NVE/VNI syntax
  levels   read the software package table and usage twice without changing licensing
  epc      compare three temporary IPv4 filters and forwarded probes on isolated ports
  survey   compare reported software levels and inactive Ethernet capture settings
  management check isolated management settings and inactive capture parameters
  security check the reported boot packages and isolated firewall, IKE and IPsec settings
  links    check Ethernet carrier timers, tracking groups and fallback routes
  transport check MPLS prerequisites, VPN targets, BMP and link-state export
  nat-subnets         check four static network translation forms in two readings
  bgp-direct-filters  compare direct IPv4 and VRF IPv6 prefix filters in two readings
  routing  compare nested BGP, templates, both address families and filtered OSPF export
  evc-explicit  test a named EVC with explicit CIR, burst and nested actions
  evc      probe isolated EVC declaration, policy policing and EFP attachment syntax
  bfd-static  interrupt an isolated BFD peer while testing primary and backup forwarding
  bfd      compare two autonomous Ethernet BFD timer and echo settings
  acl-portable  send TCP and UDP through translated IPv4 and IPv6 access lists
  acl6     compare IPv6 ACL views and forward synthetic UDP through two private ports
  probe    compare selected IOS XE defaults, interface, console and IPv6 ACL spellings
  secondary  compare IPv4 address roles, connected routes and DHCP smart relay
  utd      run the fixed autonomous UTD lab plan and retain its completion marker
  dhcpv6-pd  compare fixed IPv6 prefix delegations with two running configs
  handoff  compare the isolated Ethernet handoff plan to baseline and two full reads
  eogre    check six fixed Ethernet over GRE fragments and two independent reads
  appnav   probe fixed, disabled AppNav-XE group, class, policy, context and interface commands
  cdp-wire  count selected outbound fields on two isolated ports in five windows
  cdp-filter-active  retry the same lists with explicit CDP activation and two status checks
  cdp-filter  test global and interface CDP TLV filter lists and scoped running-config readback
  te       probe Ethernet RSVP, OSPF repairs and segment routing in one disposable boot
  servers  check DHCP server scope, then probe one BGP RPKI cache command
  ipsec    verify only the independently allowlisted non-secret IKEv2 proposal and policy
  ospfv3   verify isolated classic and process-scoped OSPFv3 interface configuration
  bgp      verify direct global IPv4 BGP neighbor controls
  flex     check autonomous IPv4 and IPv6 authorization pool bindings
  hosting  verify IOS XE app-hosting management guest-interface syntax only
  limits   compare per-neighbor BGP prefix-limit actions on autonomous XE
  limitdefaults compare implicit and explicit BGP prefix-limit defaults on autonomous XE
  tuning   test autonomous BGP process timers and graceful-restart controls
  largecomm  read back unattached BGP large-community filters and route maps
  policy   test isolated IPv4 and IPv6 routing filters and route maps
  track    read back unscheduled IP SLA, track object and static routes
  nat64-numbered  test the same plan with an explicitly numbered IPv6 permit entry
  nat64    probe two isolated Ethernet attachments, scoped NAT64 mappings and a pool variant
  audit    compare command accounting destinations and detached SNMP views
  accounting   test fixed AAA lists and compare two scoped readbacks
  aaa      probe isolated TACACS+/RADIUS named endpoints and ordered groups
  aaa-enabled   repeat the same probe with aaa new-model in the disposable guest
  status   inspect only the recorded container after ownership checks
  cleanup  stop and remove only the recorded container after ownership checks
  help     print this help

The image is read from C8000V_IMAGE_PATH or the default Downloads path and
checked against its expected SHA-512 before Docker creates the container.
Docker and guest execution require separate explicit authorization.

Optional environment:
  ROSETTA_CACHE_DIR  Override the external cache and capture root
  C8000V_IMAGE_PATH  Override the local qcow2 image path
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo "Required command not found: $1" >&2; exit 1; }
}

verify_image() {
  [[ -f "$IMAGE_PATH" ]] || { echo "Expected local disk image not found: $IMAGE_PATH" >&2; exit 1; }
  local actual
  actual="$(shasum -a 512 "$IMAGE_PATH" | awk '{print $1}')"
  [[ "$actual" == "$EXPECTED_SHA512" ]] || { echo 'C8000V image SHA-512 mismatch.' >&2; exit 1; }
  echo 'C8000V image SHA-512 verified.'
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
  [[ "$label" == 'lab-c8000v' && "$name" == "/${LAB_NAME}" ]] || {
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
  if [[ "$label" != 'lab-c8000v' || "$name" != "/${LAB_NAME}" ]]; then
    echo "Cleanup refused for container ID $cid because ownership checks failed." >&2
    return 1
  fi
  docker rm --force "$cid" >/dev/null
}

remove_record_if_id_matches() {
  local cid="$1" recorded
  if [[ -f "$CONTAINER_PATH" ]]; then
    recorded="$(cat "$CONTAINER_PATH")"
    if [[ "$recorded" == "$cid" ]]; then
      rm -f "$CONTAINER_PATH"
    fi
  fi
}

verify_server_artifact() {
  local mode="$1" path="$2"
  if [[ -n "$mode" ]]; then
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_servers.py" "$path" "$mode"
  else
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_servers.py" "$path"
  fi
}

cleanup_on_exit() {
  local exit_status=$? cleanup_failed=0
  trap - EXIT INT TERM HUP
  if [[ -n "$OWNED_CID" ]]; then
    if remove_owned_container "$OWNED_CID"; then
      remove_record_if_id_matches "$OWNED_CID"
    else
      echo "Owned container cleanup failed. Recorded ID remains in $CONTAINER_PATH." >&2
      cleanup_failed=1
    fi
  fi
  if [[ "$exit_status" == 0 && "$cleanup_failed" == 1 ]]; then
    exit_status=1
  fi
  exit "$exit_status"
}

trap cleanup_on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

build_image() {
  need_cmd docker
  docker build --platform linux/arm64 --tag "$IMAGE_TAG" "$SCRIPT_DIR"
}

start_container() {
  local readback_mode="${1:-scoped}"
  need_cmd docker
  need_cmd shasum
  verify_image
  local conflict
  conflict="$(exact_name_id)"
  [[ -z "$conflict" ]] || { echo "Container name conflict (${LAB_NAME}); refusing reuse or removal." >&2; exit 1; }
  umask 077
  mkdir -p "$CACHE_ROOT" "$CAPTURE_DIR"
  chmod 700 "$CACHE_ROOT" "$CAPTURE_DIR"
  if [[ "$readback_mode" == 'vrf-static' || "$readback_mode" == 'vrf-mixed' || "$readback_mode" == 'vrf-filter' || "$readback_mode" == 'edge-filter' || "$readback_mode" == 'vrf-pat' || "$readback_mode" == 'vrf-tcp' || "$readback_mode" == 'vrf-idle' || "$readback_mode" == 'dual-wan' || "$readback_mode" == 'subnet-nat' ]]; then
    test ! -e "$CAPTURE_DIR/$readback_mode.json" && test ! -e "$CAPTURE_DIR/c8000v-readback-verified.txt" || {
      echo "Use a fresh cache for $readback_mode." >&2
      exit 1
    }
  fi
  if [[ "$readback_mode" == 'link-alerts' ]]; then
    test ! -e "$CAPTURE_DIR/link-alerts.json" && test ! -e "$CAPTURE_DIR/c8000v-readback-verified.txt" || {
      echo 'Use a fresh cache for link-alerts.' >&2
      exit 1
    }
  fi
  if [[ "$readback_mode" == 'edge-traffic' ]]; then
    test ! -e "$CAPTURE_DIR/edge-traffic.json" && test ! -e "$CAPTURE_DIR/c8000v-readback-verified.txt" || {
      echo 'Use a fresh cache for edge-traffic.' >&2
      exit 1
    }
  fi
  if [[ "$readback_mode" == 'rip-peer' ]]; then
    test ! -e "$CAPTURE_DIR/rip-peer.json" && test ! -e "$CAPTURE_DIR/c8000v-readback-verified.txt" || {
      echo 'Use a fresh cache for rip-peer.' >&2
      exit 1
    }
  fi
  rm -f "$CAPTURE_DIR/c8000v-readback-verified.txt"
  rm -f "$CAPTURE_DIR/c8000v-fabric-bgp-checkpoint.txt" "$CAPTURE_DIR/c8000v-fabric-base.txt"
  rm -f "$CAPTURE_DIR/c8000v-servers-rpki-status.txt" "$CAPTURE_DIR/c8000v-servers-rpki-checkpoint.txt"
  rm -f "$CAPTURE_DIR/c8000v-servers-dhcp-baseline.txt" "$CAPTURE_DIR/c8000v-servers-final.txt" "$CAPTURE_DIR/c8000v-servers-status.txt"
  # An empty array expansion fails under nounset on macOS Bash 3.2.
  local -a readback_env=(-e ROSETTA_C8000V_READBACK=)
  if [[ "$readback_mode" == 'full' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=full)
  elif [[ "$readback_mode" == 'rip-peer' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=rip-peer)
  elif [[ "$readback_mode" == 'edge' || "$readback_mode" == 'edge-traffic' || "$readback_mode" == 'link-alerts' || "$readback_mode" == 'vrf-static' || "$readback_mode" == 'vrf-mixed' || "$readback_mode" == 'vrf-filter' || "$readback_mode" == 'edge-filter' || "$readback_mode" == 'vrf-pat' || "$readback_mode" == 'vrf-tcp' || "$readback_mode" == 'vrf-idle' || "$readback_mode" == 'dual-wan' || "$readback_mode" == 'subnet-nat' ]]; then
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
  elif [[ "$readback_mode" == 'rip' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=rip)
  elif [[ "$readback_mode" == 'ethernet' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=ethernet)
  elif [[ "$readback_mode" == 'urpf' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=urpf)
  elif [[ "$readback_mode" == 'mpls' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=mpls)
  elif [[ "$readback_mode" == 'fabric' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=fabric)
  elif [[ "$readback_mode" == 'links' || "$readback_mode" == 'transport' || "$readback_mode" == 'security' || "$readback_mode" == 'management' || "$readback_mode" == 'survey' || "$readback_mode" == 'levels' || "$readback_mode" == 'epc' ]]; then
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
    if [[ "$readback_mode" == 'epc' && -e "$CAPTURE_DIR/c8000v-epc.psv.part" ]]; then
      echo 'Use a fresh cache for EPC.' >&2
      exit 1
    fi
    if [[ "$readback_mode" == 'survey' && -e "$CAPTURE_DIR/c8000v-survey.psv.points" ]]; then
      echo 'Use a fresh cache for the survey.' >&2
      exit 1
    fi
    test ! -e "$CAPTURE_DIR/c8000v-$readback_mode.psv" || { echo 'Use a fresh cache for this experiment.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'routing' || "$readback_mode" == 'bgp-direct-filters' || "$readback_mode" == 'nat-subnets' ]]; then
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
    test ! -e "$CAPTURE_DIR/c8000v-$readback_mode.psv" || { echo 'Use a fresh cache for routing.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'evc' || "$readback_mode" == 'evc-explicit' ]]; then
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
    test ! -e "$CAPTURE_DIR/c8000v-$readback_mode.psv" || { echo 'Use a fresh cache for EVC.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'bfd-static' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=bfd-static)
    test ! -e "$CAPTURE_DIR/bfd-path.txt" && test ! -e "$CAPTURE_DIR/bfd-path.json" || {
      echo 'Use a fresh cache for bfd-static.' >&2
      exit 1
    }
  elif [[ "$readback_mode" == 'bfd' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=bfd)
    test ! -e "$CAPTURE_DIR/c8000v-bfd.psv" || { echo 'Use a fresh cache for bfd.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'audit' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=audit)
    test ! -e "$CAPTURE_DIR/c8000v-audit.psv" || { echo 'Use a fresh cache for audit.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'accounting' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=accounting)
    test ! -e "$CAPTURE_DIR/c8000v-accounting.psv" || { echo 'Use a fresh cache for accounting.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'acl-portable' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=acl-portable)
    test ! -e "$CAPTURE_DIR/c8000v-acl-portable.psv" || { echo 'Use a fresh cache for acl-portable.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'acl6' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=acl6)
    test ! -e "$CAPTURE_DIR/c8000v-acl6.psv" || { echo 'Use a fresh cache for acl6.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'probe' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=probe)
    test ! -e "$CAPTURE_DIR/c8000v-probe.psv" || { echo 'Use a fresh cache for probe.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'secondary' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=secondary)
    test ! -e "$CAPTURE_DIR/c8000v-secondary.psv" || { echo 'Use a fresh cache for secondary.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'utd' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=utd)
    test ! -e "$CAPTURE_DIR/c8000v-utd.psv" || { echo 'Use a fresh cache for UTD.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'dhcpv6-pd' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=dhcpv6-pd)
    test ! -e "$CAPTURE_DIR/c8000v-dhcpv6-pd.psv" || { echo 'Use a fresh cache for dhcpv6-pd.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'handoff' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=handoff)
    test ! -e "$CAPTURE_DIR/c8000v-handoff.psv" || { echo 'Use a fresh cache for handoff.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'eogre' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=eogre)
    test ! -e "$CAPTURE_DIR/c8000v-eogre.psv" || { echo 'Use a fresh cache for EoGRE.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'appnav' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=appnav)
    test ! -e "$CAPTURE_DIR/c8000v-appnav.psv" || { echo 'Use a fresh cache for AppNav.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'cdp-filter' || "$readback_mode" == 'cdp-filter-active' || "$readback_mode" == 'cdp-wire' ]]; then
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
    test ! -e "$CAPTURE_DIR/c8000v-${readback_mode}.psv" || { echo 'Use a fresh cache for CDP filter.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'te' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=te)
    test ! -e "$CAPTURE_DIR/c8000v-te.psv" || { echo 'Use a fresh cache for TE.' >&2; exit 1; }
  elif [[ "$readback_mode" == 'servers' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=servers)
  elif [[ "$readback_mode" == 'ipsec' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-ipsec-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK=ipsec)
  elif [[ "$readback_mode" == 'nat64-numbered' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=nat64 -e ROSETTA_C8000V_NAT64_NUMBERED=1)
  elif [[ "$readback_mode" == 'nat64' ]]; then
    readback_env=(-e ROSETTA_C8000V_READBACK=nat64)
  elif [[ "$readback_mode" == 'ospfv3' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-ospfv3-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK=ospfv3)
  elif [[ "$readback_mode" == 'bgp' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-bgp-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK=bgp)
  elif [[ "$readback_mode" == 'policy' || "$readback_mode" == 'largecomm' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-$readback_mode-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK="$readback_mode")
  elif [[ "$readback_mode" == 'track' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-track-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK=track)
  elif [[ "$readback_mode" == 'tuning' || "$readback_mode" == 'limits' || "$readback_mode" == 'limitdefaults' || "$readback_mode" == 'flex' || "$readback_mode" == 'hosting' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-$readback_mode-status.txt"
    readback_env=(-e "ROSETTA_C8000V_READBACK=$readback_mode")
  elif [[ "$readback_mode" == 'aaa' || "$readback_mode" == 'aaa-enabled' ]]; then
    rm -f "$CAPTURE_DIR/c8000v-aaa-status.txt"
    readback_env=(-e ROSETTA_C8000V_READBACK=aaa)
    if [[ "$readback_mode" == 'aaa-enabled' ]]; then
      readback_env+=(-e ROSETTA_C8000V_AAA_MODEL=1)
    fi
  elif [[ "$readback_mode" != 'scoped' ]]; then
    echo 'Unsupported C8000V readback mode.' >&2
    exit 2
  fi
  OWNED_CID="$(docker create \
    --name "$LAB_NAME" \
    --label opennv.rosetta.owner=lab-c8000v \
    --network none \
    --cpus 1 \
    --memory 6g \
    --memory-swap 6g \
    --pids-limit 64 \
    --tmpfs /tmp:rw,noexec,nosuid,size=512m \
    --cap-drop ALL \
    --security-opt no-new-privileges \
    "${readback_env[@]}" \
    "$IMAGE_TAG")"
  printf '%s\n' "$OWNED_CID" > "${CONTAINER_PATH}.part"
  mv "${CONTAINER_PATH}.part" "$CONTAINER_PATH"
  echo 'Created the owned C8000V container.'
  if [[ "$readback_mode" == 'link-alerts' ]]; then
    docker cp "$SCRIPT_DIR/../eos/link/alert_packets.py" "$OWNED_CID:/lab/alert_packets.py" || return 1
  fi
  echo 'Copying the verified image into the private container storage.'
  need_cmd python3
  python3 - "$IMAGE_PATH" <<'PY' | docker cp - "$OWNED_CID:/inputs"
import os
import sys
import tarfile
from pathlib import Path

source = Path(sys.argv[1])
info = tarfile.TarInfo(source.name)
info.size = source.stat().st_size
info.mode = 0o400
info.uid = 0
info.gid = 0
info.uname = "root"
info.gname = "root"
info.mtime = 0
with source.open("rb") as stream, tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
    archive.addfile(info, stream)
PY
  local session_log="$CACHE_ROOT/runner-session.log" start_status
  (umask 077; : > "$session_log")
  chmod 600 "$session_log"
  if docker start --attach "$OWNED_CID" 2>&1 | tee "$session_log" | while IFS= read -r line; do
    case "$line" in
      'C8000V stage:'*) printf '%s\n' "$line" ;;
    esac
  done; then
    start_status=0
  else
    start_status=$?
  fi
  if [[ "$readback_mode" == 'vrf-static' || "$readback_mode" == 'vrf-mixed' || "$readback_mode" == 'vrf-filter' || "$readback_mode" == 'edge-filter' || "$readback_mode" == 'vrf-pat' || "$readback_mode" == 'vrf-tcp' || "$readback_mode" == 'vrf-idle' || "$readback_mode" == 'dual-wan' || "$readback_mode" == 'subnet-nat' ]]; then
    local proof="$CAPTURE_DIR/$readback_mode.json" filtered="$CAPTURE_DIR/c8000v-readback-verified.txt"
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$filtered" >/dev/null || return 1
    chmod 600 "$filtered"
    docker cp "$OWNED_CID:/captures/$readback_mode.json" "$proof" >/dev/null || return 1
    chmod 600 "$proof"
    [[ "$start_status" == 0 ]] || return "$start_status"
    local replay="lab.c8000v.replay_${readback_mode//-/_}"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m "$replay" "$filtered" "$proof"
    return $?
  fi
  if [[ "$readback_mode" == 'link-alerts' ]]; then
    local alerts="$CAPTURE_DIR/link-alerts.json" edge_config="$CAPTURE_DIR/c8000v-readback-verified.txt"
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$edge_config" >/dev/null || return 1
    chmod 600 "$edge_config"
    docker cp "$OWNED_CID:/captures/link-alerts.json" "$alerts" >/dev/null || return 1
    chmod 600 "$alerts"
    [[ "$start_status" == 0 ]] || return "$start_status"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_edge "$edge_config" || return 1
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.alert_peer --verify "$alerts" "$edge_config"
    return $?
  fi
  if [[ "$readback_mode" == 'edge-traffic' ]]; then
    local traffic="$CAPTURE_DIR/edge-traffic.json"
    local edge_file="$CAPTURE_DIR/c8000v-readback-verified.txt"
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$edge_file" >/dev/null || return 1
    chmod 600 "$edge_file"
    docker cp "$OWNED_CID:/captures/edge-traffic.json" "$traffic" >/dev/null || return 1
    chmod 600 "$traffic"
    [[ "$start_status" == 0 ]] || return "$start_status"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_edge "$edge_file" --traffic "$traffic"
    return $?
  fi
  if [[ "$readback_mode" == 'rip-peer' ]]; then
    local observations="$CAPTURE_DIR/rip-peer.json"
    docker cp "$OWNED_CID:/captures/rip-peer.json" "$observations" >/dev/null || return 1
    chmod 600 "$observations"
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$CAPTURE_DIR/" >/dev/null || return 1
    chmod 600 "$CAPTURE_DIR/c8000v-readback-verified.txt"
    [[ "$start_status" == 0 ]] || return "$start_status"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_rip "$CAPTURE_DIR/c8000v-readback-verified.txt" >/dev/null || return 1
    python3 -I "$SCRIPT_DIR/rip_peer.py" --verify "$observations"
    return $?
  fi
  if [[ "$readback_mode" == 'links' || "$readback_mode" == 'transport' || "$readback_mode" == 'security' || "$readback_mode" == 'management' || "$readback_mode" == 'survey' || "$readback_mode" == 'levels' || "$readback_mode" == 'epc' ]]; then
    if [[ "$readback_mode" == 'epc' && "$start_status" != 0 ]]; then
      local partial="$CAPTURE_DIR/c8000v-epc.psv.part"
      if docker cp "$OWNED_CID:/captures/c8000v-epc.psv.part" "$partial" >/dev/null 2>&1; then
        chmod 600 "$partial"
        echo 'Incomplete EPC run. Saved only the partial observations.' >&2
      fi
    fi
    if [[ "$readback_mode" == 'survey' && "$start_status" != 0 ]]; then
      local points="$CAPTURE_DIR/c8000v-survey.psv.points"
      if docker cp "$OWNED_CID:/captures/c8000v-survey.psv.points" "$points" >/dev/null 2>&1; then
        chmod 600 "$points"
        echo 'Incomplete survey. Only the separate inactive point observations were saved.' >&2
      fi
    fi
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-$readback_mode.psv"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    test -s "$selected" || return 1
    return 0
  fi
  if [[ "$readback_mode" == 'nat-subnets' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-nat-subnets.psv"
    docker cp "$OWNED_CID:/captures/c8000v-nat-subnets.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    test -s "$selected" || return 1
    return 0
  fi
  if [[ "$readback_mode" == 'bgp-direct-filters' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-bgp-direct-filters.psv"
    docker cp "$OWNED_CID:/captures/c8000v-bgp-direct-filters.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_direct_filters "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'routing' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-routing.psv"
    docker cp "$OWNED_CID:/captures/c8000v-routing.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 "$SCRIPT_DIR/replay_routing.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'evc' || "$readback_mode" == 'evc-explicit' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-$readback_mode.psv"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 "$SCRIPT_DIR/replay_evc.py" "$selected" "$readback_mode"
    return $?
  fi
  if [[ "$readback_mode" == 'bfd-static' ]]; then
    local path_artifact
    for path_artifact in bfd-path.txt bfd-path.json; do
      if docker cp "$OWNED_CID:/captures/$path_artifact" "$CAPTURE_DIR/$path_artifact" >/dev/null 2>&1; then
        chmod 600 "$CAPTURE_DIR/$path_artifact"
      elif [[ "$start_status" == 0 ]]; then
        return 1
      fi
    done
    [[ "$start_status" == 0 ]] || return "$start_status"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_bfd_path "$CAPTURE_DIR"
    return $?
  fi
  if [[ "$readback_mode" == 'bfd' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-bfd.psv"
    docker cp "$OWNED_CID:/captures/c8000v-bfd.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_bfd "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'audit' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-audit.psv"
    docker cp "$OWNED_CID:/captures/c8000v-audit.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 -I "$SCRIPT_DIR/replay_audit.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'accounting' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-accounting.psv"
    docker cp "$OWNED_CID:/captures/c8000v-accounting.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 -I "$SCRIPT_DIR/replay_accounting.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'acl6' || "$readback_mode" == 'acl-portable' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-$readback_mode.psv"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    test -s "$selected" || return 1
    return 0
  fi
  if [[ "$readback_mode" == 'probe' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-probe.psv"
    docker cp "$OWNED_CID:/captures/c8000v-probe.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    test -s "$selected" || return 1
    return 0
  fi
  if [[ "$readback_mode" == 'utd' || "$readback_mode" == 'secondary' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-$readback_mode.psv" marker="complete|$readback_mode"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    [[ -s "$selected" && "$(tail -n 1 "$selected")" == "$marker" && "$(grep -Fxc "$marker" "$selected")" == 1 ]] || {
      echo "C8000V $readback_mode capture did not end with exactly one completion marker." >&2
      return 1
    }
    echo "C8000V $readback_mode run completed."
    return 0
  fi
  if [[ "$readback_mode" == 'dhcpv6-pd' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-dhcpv6-pd.psv"
    docker cp "$OWNED_CID:/captures/c8000v-dhcpv6-pd.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 "$SCRIPT_DIR/replay_pd.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'handoff' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-handoff.psv"
    docker cp "$OWNED_CID:/captures/c8000v-handoff.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 "$SCRIPT_DIR/replay_handoff.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'eogre' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-eogre.psv"
    docker cp "$OWNED_CID:/captures/c8000v-eogre.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    python3 "$SCRIPT_DIR/replay_eogre.py" "$selected"
    return $?
  fi
  if [[ "$readback_mode" == 'appnav' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-appnav.psv"
    docker cp "$OWNED_CID:/captures/c8000v-appnav.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    test -s "$selected" || return 1
    return 0
  fi
  if [[ "$readback_mode" == 'cdp-filter' || "$readback_mode" == 'cdp-filter-active' || "$readback_mode" == 'cdp-wire' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local selected="$CAPTURE_DIR/c8000v-${readback_mode}.psv"
    docker cp "$OWNED_CID:/captures/c8000v-${readback_mode}.psv" "$selected" >/dev/null || return 1
    chmod 600 "$selected"
    if [[ "$readback_mode" == cdp-wire ]]; then
      python3 "$SCRIPT_DIR/replay_cdp_wire.py" "$selected"
    else
      python3 "$SCRIPT_DIR/replay_cdp_filter.py" "$selected"
    fi
    return $?
  fi
  if [[ "$readback_mode" == 'te' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    docker cp "$OWNED_CID:/captures/c8000v-te.psv" "$CAPTURE_DIR/c8000v-te.psv"
    chmod 600 "$CAPTURE_DIR/c8000v-te.psv"
    python3 "$SCRIPT_DIR/replay_te.py" "$CAPTURE_DIR/c8000v-te.psv"
    return $?
  fi
  if [[ "$readback_mode" == 'urpf' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local urpf_capture="$CAPTURE_DIR/c8000v-readback-verified.txt"
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$urpf_capture" >/dev/null || return 1
    chmod 600 "$urpf_capture"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_urpf.py" "$urpf_capture"
    return $?
  fi
  if [[ "$readback_mode" == 'fabric' ]]; then
    local base_file="$CAPTURE_DIR/c8000v-fabric-base.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-fabric-base.txt" "$base_file" >/dev/null 2>&1; then
      chmod 600 "$base_file"
      echo 'Pre-EVPN BGP and interface checkpoint saved for strict replay verification.'
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing required pre-EVPN checkpoint.' >&2
      return 1
    fi
  fi
  if [[ "$readback_mode" == 'servers' ]]; then
    local cache_status="$CAPTURE_DIR/c8000v-servers-rpki-status.txt"
    local cache_projection="$CAPTURE_DIR/c8000v-servers-rpki-checkpoint.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-servers-rpki-status.txt" "$cache_status" >/dev/null 2>&1; then
      chmod 600 "$cache_status"
      verify_server_artifact --checkpoint-status "$cache_status" || return 1
      if [[ "$(cat "$cache_status")" == "complete" ]]; then
        docker cp "$OWNED_CID:/captures/c8000v-servers-rpki-checkpoint.txt" "$cache_projection" >/dev/null || return 1
        chmod 600 "$cache_projection"
        verify_server_artifact --rpki-checkpoint "$cache_projection" || return 1
      fi
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing independent RPKI checkpoint status.' >&2
      return 1
    fi
  fi
  if [[ "$readback_mode" == 'ipsec' ]]; then
    local ipsec_status_path="$CAPTURE_DIR/c8000v-ipsec-status.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-ipsec-status.txt" "$ipsec_status_path" >/dev/null 2>&1; then
      chmod 600 "$ipsec_status_path"
      PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_ipsec.py" --status "$ipsec_status_path" || return 1
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing independent IKEv2 result status.' >&2
      return 1
    fi
  fi
  if [[ "$readback_mode" == 'ospfv3' ]]; then
    local ospfv3_status_path="$CAPTURE_DIR/c8000v-ospfv3-status.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-ospfv3-status.txt" "$ospfv3_status_path" >/dev/null 2>&1; then
      chmod 600 "$ospfv3_status_path"
      PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_ospfv3.py" --status "$ospfv3_status_path" || return 1
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing independent OSPFv3 result status.' >&2
      return 1
    fi
  fi
  if [[ "$readback_mode" == 'bgp' ]]; then
    local bgp_status_path="$CAPTURE_DIR/c8000v-bgp-status.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-bgp-status.txt" "$bgp_status_path" >/dev/null 2>&1; then
      chmod 600 "$bgp_status_path"
      PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_bgp.py" --status "$bgp_status_path" || return 1
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing independent BGP result status.' >&2
      return 1
    fi
  fi
  if [[ "$readback_mode" == 'policy' || "$readback_mode" == 'largecomm' ]]; then
    [[ "$start_status" == 0 ]] || return "$start_status"
    local policy_status="$CAPTURE_DIR/c8000v-$readback_mode-status.txt"
    local policy_capture="$CAPTURE_DIR/c8000v-readback-verified.txt"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode-status.txt" "$policy_status" >/dev/null || return 1
    chmod 600 "$policy_status"
    [[ "$(cat "$policy_status")" == complete ]] || return 1
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$policy_capture" >/dev/null || return 1
    chmod 600 "$policy_capture"
    python3 "$SCRIPT_DIR/replay_policy.py" "$policy_capture" "$readback_mode"
    return $?
  fi
  if [[ "$readback_mode" == 'track' ]]; then
    local track_capture="$CAPTURE_DIR/c8000v-readback-verified.txt"
    local track_status="$CAPTURE_DIR/c8000v-track-status.txt"
    docker cp "$OWNED_CID:/captures/c8000v-track-status.txt" "$track_status" >/dev/null || return 1
    chmod 600 "$track_status"
    if [[ "$(cat "$track_status")" == preexisting-track ]]; then
      echo 'C8000V tracking preflight found an existing target configuration.' >&2
      return 1
    fi
    [[ "$(cat "$track_status")" == complete ]] || return 1
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$track_capture" >/dev/null || return 1
    chmod 600 "$track_capture"
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_track.py" "$track_capture" --status "$track_status" || return 1
    return "$start_status"
  fi
  if [[ "$readback_mode" == 'tuning' || "$readback_mode" == 'limits' || "$readback_mode" == 'limitdefaults' || "$readback_mode" == 'flex' || "$readback_mode" == 'hosting' ]]; then
    local tuning_capture="$CAPTURE_DIR/c8000v-readback-verified.txt"
    local tuning_status="$CAPTURE_DIR/c8000v-$readback_mode-status.txt"
    docker cp "$OWNED_CID:/captures/c8000v-$readback_mode-status.txt" "$tuning_status" >/dev/null || return 1
    chmod 600 "$tuning_status"
    [[ "$(cat "$tuning_status")" == complete ]] || return 1
    docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$tuning_capture" >/dev/null || return 1
    chmod 600 "$tuning_capture"
    if [[ "$readback_mode" == 'limitdefaults' ]]; then
      local initial_capture="$CAPTURE_DIR/c8000v-limitdefaults-initial.txt"
      docker cp "$OWNED_CID:/captures/c8000v-limitdefaults-initial.txt" "$initial_capture" >/dev/null || return 1
      chmod 600 "$initial_capture"
      echo 'Initial threshold scan'
      PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_tuning.py" --mode limitdefaults "$initial_capture" --status "$tuning_status" || return 1
      echo 'Final threshold scan'
    fi
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_tuning.py" --mode "$readback_mode" "$tuning_capture" --status "$tuning_status" || return 1
    return "$start_status"
  fi
  if [[ "$readback_mode" == 'aaa' || "$readback_mode" == 'aaa-enabled' ]]; then
    local aaa_status_path="$CAPTURE_DIR/c8000v-aaa-status.txt"
    if docker cp "$OWNED_CID:/captures/c8000v-aaa-status.txt" "$aaa_status_path" >/dev/null 2>&1; then
      chmod 600 "$aaa_status_path"
      PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_aaa.py" --status "$aaa_status_path" || return 1
    elif [[ "$start_status" == 0 ]]; then
      echo 'Missing independent AAA endpoint result status.' >&2
      return 1
    fi
  fi
  if [[ "$start_status" != 0 ]]; then
    if [[ "$readback_mode" == 'servers' ]]; then
      local server_base="$CAPTURE_DIR/c8000v-servers-dhcp-baseline.txt"
      local server_status="$CAPTURE_DIR/c8000v-servers-status.txt"
      local server_result=''
      if docker cp "$OWNED_CID:/captures/c8000v-servers-status.txt" "$server_status" >/dev/null 2>&1; then
        chmod 600 "$server_status"
        verify_server_artifact --status "$server_status" || return 1
        server_result="$(cat "$server_status")"
      fi
      if docker cp "$OWNED_CID:/captures/c8000v-servers-dhcp-baseline.txt" "$server_base" >/dev/null 2>&1; then
        chmod 600 "$server_base"
        verify_server_artifact --baseline "$server_base" || return 1
      fi
      if [[ ( "$server_result" == 'rpki-command-rejected' || "$server_result" == 'rpki-command-error' ) && -s "$server_base" ]]; then
        echo "C8000V DHCP checkpoint verified; RPKI result: $server_result"
      else
        echo 'C8000V DHCP/RPKI runner exited unsuccessfully; only sanitized allowlisted artifacts were retained.' >&2
      fi
    fi
    if [[ "$readback_mode" == 'fabric' ]]; then
      local checkpoint_file="$CAPTURE_DIR/c8000v-fabric-bgp-checkpoint.txt"
      if docker cp "$OWNED_CID:/captures/c8000v-fabric-bgp-checkpoint.txt" "$checkpoint_file" >/dev/null 2>&1; then
        chmod 600 "$checkpoint_file"
        echo 'C8000V BGP checkpoint retained as sanitized evidence; a later fabric stage failed.' >&2
      fi
    fi
    echo 'C8000V runner exited unsuccessfully; raw runner output remains private in the external cache.' >&2
    return "$start_status"
  fi
  if [[ "$readback_mode" == 'servers' ]]; then
    local server_base="$CAPTURE_DIR/c8000v-servers-dhcp-baseline.txt"
    local server_final="$CAPTURE_DIR/c8000v-servers-final.txt"
    local server_status="$CAPTURE_DIR/c8000v-servers-status.txt"
    docker cp "$OWNED_CID:/captures/c8000v-servers-dhcp-baseline.txt" "$server_base" >/dev/null
    docker cp "$OWNED_CID:/captures/c8000v-servers-final.txt" "$server_final" >/dev/null
    docker cp "$OWNED_CID:/captures/c8000v-servers-status.txt" "$server_status" >/dev/null
    chmod 600 "$server_base" "$server_final" "$server_status"
    verify_server_artifact --baseline "$server_base"
    verify_server_artifact '' "$server_final"
    verify_server_artifact --status "$server_status"
    echo 'C8000V DHCP checkpoint and RPKI configuration were verified.'
    return 0
  fi
  local capture_file="$CAPTURE_DIR/c8000v-readback-verified.txt"
  docker cp "$OWNED_CID:/captures/c8000v-readback-verified.txt" "$capture_file" >/dev/null
  chmod 600 "$capture_file"
  if [[ "$readback_mode" == 'edge' ]]; then
    PYTHONPATH="$SCRIPT_DIR/../.." python3 -m lab.c8000v.replay_edge "$capture_file" || return 1
  fi
  if [[ "$readback_mode" == 'nat64' || "$readback_mode" == 'nat64-numbered' ]]; then
    if [[ "$readback_mode" == 'nat64-numbered' ]]; then
      python3 "$SCRIPT_DIR/replay_nat64.py" --numbered "$capture_file" || return 1
    else
      python3 "$SCRIPT_DIR/replay_nat64.py" "$capture_file" || return 1
    fi
    echo 'C8000V NAT64 evidence verified. Inspect each command outcome and match bit.'
    return 0
  fi
  if [[ "$readback_mode" == 'aaa-enabled' ]]; then
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_aaa.py" --model "$capture_file" || return 1
  elif [[ "$readback_mode" == 'aaa' ]]; then
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_aaa.py" "$capture_file" || return 1
  fi
  if [[ "$readback_mode" == 'fabric' ]]; then
    local checkpoint_file="$CAPTURE_DIR/c8000v-fabric-bgp-checkpoint.txt"
    docker cp "$OWNED_CID:/captures/c8000v-fabric-bgp-checkpoint.txt" "$checkpoint_file" >/dev/null
    chmod 600 "$checkpoint_file"
  fi
  if [[ "$readback_mode" == 'ipsec' ]]; then
    [[ "$(cat "$CAPTURE_DIR/c8000v-ipsec-status.txt")" == complete ]] || return 1
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_ipsec.py" "$capture_file" || return 1
  fi
  if [[ "$readback_mode" == 'ospfv3' ]]; then
    [[ "$(cat "$CAPTURE_DIR/c8000v-ospfv3-status.txt")" == complete ]] || return 1
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_ospfv3.py" "$capture_file" || return 1
  fi
  if [[ "$readback_mode" == 'bgp' ]]; then
    [[ "$(cat "$CAPTURE_DIR/c8000v-bgp-status.txt")" == complete ]] || return 1
    PYTHONPATH="$SCRIPT_DIR/../.." python3 "$SCRIPT_DIR/replay_bgp.py" "$capture_file" || return 1
  fi
  echo 'C8000V runner completed; verified synthetic readback is in the external cache.'
}

command_name="${1:-help}"
case "$command_name" in
  build) build_image ;;
  start) start_container scoped ;;
  full) start_container full ;;
  edge|edge-traffic|edge-filter|link-alerts|vrf-static|subnet-nat|vrf-mixed|vrf-filter|vrf-pat|vrf-tcp|vrf-idle|dual-wan|rip|rip-peer) start_container "$command_name" ;;
  mpls) start_container mpls ;;
  ethernet) start_container ethernet ;;
  urpf) start_container urpf ;;
  fabric) start_container fabric ;;
  links|transport|security|management|survey|levels|epc) start_container "$command_name" ;;
  routing|bgp-direct-filters|nat-subnets) start_container "$command_name" ;;
  evc|evc-explicit) start_container "$command_name" ;;
  bfd-static) start_container bfd-static ;;
  bfd) start_container bfd ;;
  audit) start_container audit ;;
  accounting) start_container accounting ;;
  acl-portable) start_container acl-portable ;;
  acl6) start_container acl6 ;;
  probe) start_container probe ;;
  secondary) start_container secondary ;;
  utd) start_container utd ;;
  dhcpv6-pd) start_container dhcpv6-pd ;;
  handoff) start_container handoff ;;
  eogre) start_container eogre ;;
  appnav) start_container appnav ;;
  cdp-filter|cdp-filter-active|cdp-wire) start_container "$command_name" ;;
  te) start_container te ;;
  servers) start_container servers ;;
  ipsec) start_container ipsec ;;
  ospfv3) start_container ospfv3 ;;
  bgp) start_container bgp ;;
  limits) start_container limits ;;
  limitdefaults) start_container limitdefaults ;;
  tuning) start_container tuning ;;
  policy) start_container policy ;;
  largecomm) start_container largecomm ;;
  track) start_container track ;;
  flex) start_container flex ;;
  hosting) start_container hosting ;;
  nat64) start_container nat64 ;;
  nat64-numbered) start_container nat64-numbered ;;
  aaa) start_container aaa ;;
  aaa-enabled) start_container aaa-enabled ;;
  status)
    need_cmd docker
    if [[ ! -s "$CONTAINER_PATH" ]]; then
      conflict="$(exact_name_id)"
      [[ -z "$conflict" ]] || { echo 'C8000V name is occupied without an owned container record.' >&2; exit 1; }
      echo 'C8000V container: absent'
      if [[ -f "$CACHE_ROOT/runner-session.log" ]]; then
        grep -E '^C8000V stage:' "$CACHE_ROOT/runner-session.log" || true
      fi
      exit 0
    fi
    cid="$(owned_container_id)"
    docker inspect --format 'State={{.State.Status}} MemoryBytes={{.HostConfig.Memory}} SwapLimitBytes={{.HostConfig.MemorySwap}} NanoCPUs={{.HostConfig.NanoCpus}} NetworkMode={{.HostConfig.NetworkMode}} MountCount={{len .Mounts}}' "$cid"
    if [[ "$(docker inspect --format '{{.State.Running}}' "$cid")" == 'true' ]]; then
      docker exec "$cid" sh -c 'for c in /proc/[0-9]*/comm; do [ -r "$c" ] || continue; comm=$(cat "$c" 2>/dev/null || true); case "$comm" in qemu-system-x86*) d=${c%/comm}; awk '\''{ printf "QemuRSSKiB=%d\n", $2 * 4 }'\'' "$d/statm"; awk '\''/^(read_bytes|write_bytes):/ { printf "%s=%s ", substr($1,1,length($1)-1), $2 } END { print "" }'\'' "$d/io" ;; esac; done' 2>/dev/null || true
    fi
    if [[ -f "$CACHE_ROOT/runner-session.log" ]]; then
      grep -E '^C8000V stage:' "$CACHE_ROOT/runner-session.log" || true
    fi
    ;;
  cleanup)
    need_cmd docker
    cid="$(owned_container_id)"
    remove_owned_container "$cid"
    remove_record_if_id_matches "$cid"
    ;;
  help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
