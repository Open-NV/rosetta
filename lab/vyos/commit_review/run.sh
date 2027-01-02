#!/usr/bin/env bash
# One signed, disposable VyOS live CD. Supply its documented console password on stdin.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
iso="${ROSETTA_VYOS_ISO_DIR:-$HOME/Library/Caches/opennv-rosetta}/vyos-2026.12.24-0014-rolling-generic-amd64.iso"
image=opennv-rosetta-vyos-lab:local
test -r "$iso" && test -r "$iso.minisig" || exit 2
test "$#" -ge 1 && test "$#" -le 2 && test ! -e "$1" && test ! -L "$1" || exit 2
plan=${2:-commit_review}
case "$plan" in commit_review|access_review|bgp_review|filter_review|acl_review|icmp_review|ntp_review|ntp_recovery) ;; *) exit 2 ;; esac
candidate="$here/../$plan"
commands="$candidate/candidate.set"
if [[ "$plan" == acl_review ]]; then commands="$root/fixtures/devices/acl/vyos.cfg"; fi
PYTHONPATH="$root" python3 "$candidate/preflight.py"
running=$(docker ps -a --format '{{.Image}} {{.Names}}')
container_name=${ROSETTA_BATCH_CONTAINER_NAME:-opennv-rosetta-lab}
if [[ -z ${ROSETTA_BATCH_CONTAINER_NAME:-} ]] && grep -Eiq 'opennv-rosetta|ceos|sonic-vs|c8000|xrv|nxos|vyos' <<<"$running"; then
  echo 'Stop the previous lab first.' >&2
  exit 2
fi
if [[ -n ${ROSETTA_BATCH_CONTAINER_NAME:-} && ! $container_name =~ ^opennv-rosetta-lab-vyos$ ]]; then exit 2; fi
image_id=$(docker image inspect --format '{{.Id}}' "$image")
[[ "$image_id" =~ ^sha256:[0-9a-f]{64}$ ]] || exit 2
mkdir -m 700 "$1"
out=$(cd "$1" && pwd)
cid=
cleanup() {
  if [[ "$cid" =~ ^[0-9a-f]{64}$ ]]; then
    docker rm -f "$cid" >/dev/null
  fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
cid=$(docker create --pull=never --interactive --name "$container_name" --network none \
  --cpus 1 --memory 3g --memory-swap 3g --pids-limit 512 --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --mount "type=bind,src=$iso,dst=/inputs/live.iso,readonly" \
  --mount "type=bind,src=$iso.minisig,dst=/inputs/live.iso.minisig,readonly" \
  --mount "type=bind,src=$here,dst=/review,readonly" \
  --mount "type=bind,src=$commands,dst=/inputs/candidate.set,readonly" \
  --mount "type=bind,src=$out,dst=/scratch" --entrypoint /bin/sh "$image_id" /review/boot.sh "$plan")
[[ "$cid" =~ ^[0-9a-f]{64}$ ]] || exit 2
echo "$cid" > "$out/container.id"
echo "$image_id" > "$out/image-id"
if [[ -t 0 ]]; then
  read -r -s -p "Live CD console password (hidden) " console
  echo >&2
  printf '%s\n' "$console" | docker start --attach --interactive "$cid"
  unset console
else
  docker start --attach --interactive "$cid"
fi
