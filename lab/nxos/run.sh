#!/bin/bash
set -Eeuo pipefail

NAME=opennv-rosetta-lab
if [[ "${ROSETTA_BATCH_PROFILE:-}" == nxos ]]; then NAME=opennv-rosetta-lab-nxos; fi
LABEL_KEY=opennv.lab
LABEL_VALUE=nxos
IMAGE_NAME=opennv-nxos-lab:10.7.1
IMAGE_PATH=${NXOS_IMAGE_PATH:-${HOME}/Downloads/nexus9300v64-lite.10.7.1.qcow2}
EXPECTED=7de870ef75957b68a73bf14dffa9343cfb25b3af06878e4983f9bd3a5a870cb8853fcdaef7e4f5c17123479adfb166247ad174f94ab23e531874c0dca7fa7d55
ROOT=$(cd "$(dirname "$0")" && pwd)
CAPTURE_DIR=${NXOS_CAPTURE_DIR:-${HOME}/Library/Caches/opennv-rosetta/nxos}
OWNER_ID=
CONTAINER_ID=
LOCAL_CAPTURE=
LOCAL_STATUS=
RUN_TOKEN="$(date -u +%s)-$$-${RANDOM}"
RUN_LABEL_KEY=opennv.run

usage() {
  cat <<'EOF'
Usage: ./run.sh verify | build | run | cleanup

verify  Check the configured image path and SHA-512.
build   Build the ARM64 Debian runner image (does not boot NX-OS).
run     Start the isolated TCG trial, apply synthetic CLI, verify readback, clean up.
cleanup Remove only the exact container owned by this invocation or lab label.

Set NXOS_IMAGE_PATH to use a different local path to the same verified image.
EOF
}

verify_image() {
  [[ "$IMAGE_PATH" == /* ]] || { echo "NX-OS disk path must be absolute" >&2; return 1; }
  [[ -f "$IMAGE_PATH" ]] || { echo "NX-OS disk not found at configured path" >&2; return 1; }
  local digest
  digest=$(shasum -a 512 "$IMAGE_PATH" | awk '{print $1}')
  [[ "$digest" == "$EXPECTED" ]] || { echo "NX-OS disk digest mismatch" >&2; return 1; }
}

owned_container() {
  local id=$1 expected_run=${2:-} name label run
  [[ -n "$id" ]] || return 1
  name=$(docker inspect --format '{{.Name}}' "$id" 2>/dev/null) || return 1
  label=$(docker inspect --format "{{ index .Config.Labels \"$LABEL_KEY\" }}" "$id" 2>/dev/null) || return 1
  [[ "$name" == "/$NAME" && "$label" == "$LABEL_VALUE" ]] || return 1
  if [[ -n "$expected_run" ]]; then
    run=$(docker inspect --format "{{ index .Config.Labels \"$RUN_LABEL_KEY\" }}" "$id" 2>/dev/null) || return 1
    [[ "$run" == "$expected_run" ]] || return 1
  fi
  return 0
}

cleanup_id() {
  local id=$1 expected_run=${2:-}
  [[ -n "$id" ]] || return 0
  if owned_container "$id" "$expected_run"; then
    docker rm -f "$id" >/dev/null || { echo "Could not remove owned guest" >&2; return 1; }
  else
    echo "Could not confirm lab container ownership" >&2
    return 1
  fi
}

verify_runner_image() {
  local image_label image_arch
  image_label=$(docker image inspect --format '{{ index .Config.Labels "opennv.lab.image" }}' "$IMAGE_NAME" 2>/dev/null) || {
    echo "Build the ARM64 runner image first with ./run.sh build" >&2
    return 1
  }
  image_arch=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE_NAME" 2>/dev/null) || return 1
  [[ "$image_label" == 'nexus9300v-lite-10.7.1-tcg' && "$image_arch" == 'linux/arm64' ]] || {
    echo "Runner image tag does not identify the expected ARM64 TCG image" >&2
    return 1
  }
}

verify_container_isolation() {
  local id=$1 network ports binds mounts tmpfs devices privileged cap_drop security_opt cpus memory memory_swap pids
  owned_container "$id" "$RUN_TOKEN" || return 1
  network=$(docker inspect --format '{{.HostConfig.NetworkMode}}' "$id") || return 1
  ports=$(docker inspect --format '{{json .HostConfig.PortBindings}}' "$id") || return 1
  binds=$(docker inspect --format '{{json .HostConfig.Binds}}' "$id") || return 1
  mounts=$(docker inspect --format '{{json .HostConfig.Mounts}}' "$id") || return 1
  tmpfs=$(docker inspect --format '{{json .HostConfig.Tmpfs}}' "$id") || return 1
  devices=$(docker inspect --format '{{json .HostConfig.Devices}}' "$id") || return 1
  privileged=$(docker inspect --format '{{.HostConfig.Privileged}}' "$id") || return 1
  cap_drop=$(docker inspect --format '{{json .HostConfig.CapDrop}}' "$id") || return 1
  security_opt=$(docker inspect --format '{{json .HostConfig.SecurityOpt}}' "$id") || return 1
  cpus=$(docker inspect --format '{{.HostConfig.NanoCpus}}' "$id") || return 1
  memory=$(docker inspect --format '{{.HostConfig.Memory}}' "$id") || return 1
  memory_swap=$(docker inspect --format '{{.HostConfig.MemorySwap}}' "$id") || return 1
  pids=$(docker inspect --format '{{.HostConfig.PidsLimit}}' "$id") || return 1
  [[ "$network" == none && ( "$ports" == null || "$ports" == '{}' ) ]] || return 1
  [[ ( "$binds" == null || "$binds" == '[]' ) && "$privileged" == false ]] || return 1
  [[ "$cap_drop" == '["ALL"]' && "$security_opt" == *'no-new-privileges'* ]] || return 1
  [[ "$mounts" == null || "$mounts" == '[]' ]] || return 1
  [[ "$devices" == null || "$devices" == '[]' ]] || return 1
  [[ "$cpus" == 1000000000 && "$memory" == 6442450944 && "$memory_swap" == 6442450944 && "$pids" == 256 ]] || return 1
  [[ "$tmpfs" == *'"/run/nxos"'* ]]
}

docker_with_deadline() {
  local timeout_seconds=$1
  shift
  python3 - "$timeout_seconds" "$@" <<'PY_DOCKER_DEADLINE'
import subprocess
import sys

timeout_seconds = float(sys.argv[1])
try:
    completed = subprocess.run(["docker", *sys.argv[2:]], check=False, timeout=timeout_seconds)
except subprocess.TimeoutExpired:
    print("NX-OS lab stopped: Docker file transfer exceeded its deadline", file=sys.stderr)
    raise SystemExit(124)
raise SystemExit(completed.returncode)
PY_DOCKER_DEADLINE
}

docker_stream_copy() {
  local timeout_seconds=$1 source=$2 container=$3
  python3 - "$timeout_seconds" "$source" "$container" <<'PY_DOCKER_STREAM'
import subprocess
import sys
import tarfile
import threading
from pathlib import Path

timeout_seconds = float(sys.argv[1])
source = Path(sys.argv[2])
container = sys.argv[3]
process = subprocess.Popen(["docker", "cp", "-", f"{container}:/inputs"], stdin=subprocess.PIPE)
timer = threading.Timer(timeout_seconds, process.kill)
timer.start()
try:
    info = tarfile.TarInfo("nexus9300v64-lite.10.7.1.qcow2")
    info.size = source.stat().st_size
    info.mode = 0o400
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = 0
    with source.open("rb") as stream, tarfile.open(fileobj=process.stdin, mode="w|") as archive:
        archive.addfile(info, stream)
    process.stdin.close()
    status = process.wait(timeout=60)
except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
    process.kill()
    process.wait()
    print("NX-OS lab stopped: private image copy failed or exceeded its deadline", file=sys.stderr)
    raise SystemExit(1)
finally:
    timer.cancel()
if status != 0:
    print("NX-OS lab stopped: private image copy failed or exceeded its deadline", file=sys.stderr)
    raise SystemExit(status)
PY_DOCKER_STREAM
}

cleanup_all_owned() {
  local ids id
  ids=$(docker ps -aq --filter "name=^/${NAME}$" --filter "label=${LABEL_KEY}=${LABEL_VALUE}" 2>/dev/null || true)
  for id in $ids; do cleanup_id "$id"; done
}

on_exit() {
  local status=$?
  trap - EXIT INT TERM HUP QUIT
  local id="$OWNER_ID"
  if [[ -z "$id" ]]; then
    id=$(docker ps -aq --filter "name=^/${NAME}$" --filter "label=${LABEL_KEY}=${LABEL_VALUE}" --filter "label=${RUN_LABEL_KEY}=${RUN_TOKEN}" 2>/dev/null || true)
  fi
  if [[ -n "$id" ]] && ! cleanup_id "$id" "$RUN_TOKEN"; then
    echo "Could not remove the container created by this run" >&2
    [[ "$status" -ne 0 ]] || status=1
  fi
  if [[ "$status" -ne 0 && -n "$LOCAL_CAPTURE" ]]; then rm -f "$LOCAL_CAPTURE"; fi
  if [[ "$status" -ne 0 && -n "$LOCAL_STATUS" && ! -s "$LOCAL_STATUS" ]]; then rm -f "$LOCAL_STATUS"; fi
  exit "$status"
}

case "${1:-}" in
  verify)
    verify_image
    echo "NX-OS disk SHA-512 verified"
    ;;
  build)
    if existing_label=$(docker image inspect --format '{{ index .Config.Labels "opennv.lab.image" }}' "$IMAGE_NAME" 2>/dev/null); then
      [[ "$existing_label" == 'nexus9300v-lite-10.7.1-tcg' ]] || { echo "Runner image tag already belongs to another image" >&2; exit 1; }
      existing_arch=$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$IMAGE_NAME")
      [[ "$existing_arch" == 'linux/arm64' ]] || { echo "Existing runner image is not ARM64" >&2; exit 1; }
    fi
    docker build --platform linux/arm64 -t "$IMAGE_NAME" "$ROOT"
    ;;
  cleanup)
    cleanup_all_owned
    ;;
  run)
    verify_image
    verify_runner_image
    umask 077
    trap on_exit EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    trap 'exit 129' HUP
    trap 'exit 131' QUIT
    mkdir -p "$CAPTURE_DIR"
    chmod 700 "$CAPTURE_DIR"
    LOCAL_CAPTURE=$(mktemp "$CAPTURE_DIR/nxos-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
    LOCAL_STATUS=$(mktemp "$CAPTURE_DIR/nxos-status-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
    existing=$(docker ps -aq --filter "name=^/${NAME}$" || true)
    [[ -z "$existing" ]] || { echo "Exclusive lab container name is already occupied" >&2; exit 1; }
    deadline=$((SECONDS + 2710))
    CONTAINER_ID=$(docker_with_deadline 90 create --name "$NAME" --label "${LABEL_KEY}=${LABEL_VALUE}" --label "${RUN_LABEL_KEY}=${RUN_TOKEN}" \
      --network none --tmpfs /run/nxos:rw,nosuid,nodev,noexec,size=8m --cpus 1 --memory 6g --memory-swap 6g --pids-limit 256 \
      --cap-drop ALL --security-opt no-new-privileges \
      "$IMAGE_NAME")
    OWNER_ID=$CONTAINER_ID
    verify_container_isolation "$CONTAINER_ID" || { echo "Created container failed ownership or isolation checks" >&2; exit 1; }
    copy_timeout=${NXOS_COPY_TIMEOUT:-1800}
    [[ "$copy_timeout" =~ ^[1-9][0-9]{0,3}$ ]] || { echo "NXOS_COPY_TIMEOUT must be an integer from 1 to 9999" >&2; exit 2; }
    remaining=$((deadline - SECONDS))
    (( remaining > 0 )) || { echo "NX-OS lab deadline expired before image copy" >&2; exit 1; }
    if (( copy_timeout > remaining )); then copy_timeout=$remaining; fi
    docker_stream_copy "$copy_timeout" "$IMAGE_PATH" "$CONTAINER_ID"
    docker_with_deadline 60 start "$CONTAINER_ID" >/dev/null
    status=
    while (( SECONDS < deadline )); do
      status=$(docker inspect --format '{{.State.Status}}' "$CONTAINER_ID" 2>/dev/null || true)
      [[ "$status" == exited || "$status" == dead ]] && break
      sleep 2
    done
    if [[ "$status" != exited ]]; then
      echo "NX-OS trial exceeded its 45 minute deadline" >&2
      exit 1
    fi
    code=$(docker inspect --format '{{.State.ExitCode}}' "$CONTAINER_ID")
    if ! docker_with_deadline 60 cp "$CONTAINER_ID:/opt/nxos-lab/nxos-status.txt" "$LOCAL_STATUS" >/dev/null 2>&1; then
      rm -f "$LOCAL_STATUS"
      LOCAL_STATUS=
      echo "Could not collect sanitized NX-OS boot milestones" >&2
      exit 1
    fi
    chmod 600 "$LOCAL_STATUS"
    cat "$LOCAL_STATUS"
    if [[ "$code" != 0 ]]; then
      rm -f "$LOCAL_CAPTURE"
      LOCAL_CAPTURE=
      echo "NX-OS synthetic CLI verification failed; private console output was discarded. Sanitized milestones saved at $LOCAL_STATUS" >&2
      exit "$code"
    fi
    # The expect process emits only sanitized synthetic configuration after strict readback.
    if ! docker_with_deadline 60 cp "$CONTAINER_ID:/opt/nxos-lab/nxos-capture.txt" "$LOCAL_CAPTURE" >/dev/null 2>&1; then
      rm -f "$LOCAL_CAPTURE"
      LOCAL_CAPTURE=
      echo "Could not capture sanitized NX-OS verification output" >&2
      exit 1
    fi
    cat "$LOCAL_CAPTURE"
    echo "Saved sanitized readback at $LOCAL_CAPTURE"
    ;;
  *) usage; exit 2 ;;
esac
