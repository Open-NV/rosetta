#!/usr/bin/env bash
set -euo pipefail

LAB_NAME='opennv-rosetta-lab'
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
  status   inspect only the recorded container after ownership checks
  cleanup  stop/remove only the recorded container after ownership checks
  help     print this help

The archive and checksum remain outside the repository. No command fetches an
image. Use load and start only after explicit lab approval.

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
  local cid="$1"
  need_cmd python3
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
  OWNED_CID="$(docker create \
    --name "$LAB_NAME" \
    --label opennv.rosetta.owner=lab-eos \
    --network none \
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
    --entrypoint /bin/sh \
    "$IMAGE_TAG" \
    -c 'mount -t cgroup2 -o nsdelegate none /sys/fs/cgroup || exit 1; exec /sbin/init "$@"' \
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
      docker logs "$OWNED_CID" >"$CACHE_ROOT/container.log" 2>&1 || true
      docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}}' \
        "$OWNED_CID" >"$CACHE_ROOT/container-state.log" 2>/dev/null || true
      chmod 600 "$CACHE_ROOT/container.log" "$CACHE_ROOT/container-state.log" 2>/dev/null || true
      echo "cEOS container exited before CLI readiness; private diagnostics are in $CACHE_ROOT." >&2
      exit 1
    fi
    if run_bounded 25 "$CAPTURE_DIR/readiness.log" docker exec "$OWNED_CID" Cli -p 15 -c 'show version'; then
      ready=1
      break
    fi
    sleep 5
  done
  if [[ "$ready" != 1 ]]; then
    docker logs "$OWNED_CID" >"$CACHE_ROOT/container.log" 2>&1 || true
    chmod 600 "$CACHE_ROOT/container.log" 2>/dev/null || true
    echo "Timed out after six minutes waiting for cEOS CLI; private diagnostics are in $CACHE_ROOT." >&2
    exit 124
  fi
  run_configuration "$OWNED_CID"
}

command_name="${1:-help}"
case "$command_name" in
  verify)
    need_cmd shasum
    verify_image
    ;;
  load) load_image ;;
  start) start_container ;;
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
