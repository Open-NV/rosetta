#!/usr/bin/env bash
# One signed, disposable VyOS live CD. Supply its console password on stdin.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
iso="$HOME/Library/Caches/opennv-rosetta/vyos-2026.12.24-0014-rolling-generic-amd64.iso"
image=opennv-rosetta-vyos-lab:local
bundle="$here/bundle.py"
dual_only=false
if [[ "${1:-}" == --limits ]]; then
  bundle="$here/../bgp_limits/bundle.py"
  shift
elif [[ "${1:-}" == --policy || "${1:-}" == --policy-dual ]]; then
  if [[ "$1" == --policy-dual ]]; then dual_only=true; fi
  bundle="$here/../bgp_limits/policy_bundle.py"
  shift
fi
test "$#" -eq 1 && test ! -e "$1" || exit 2
test -r "$iso" && test -r "$iso.minisig" || exit 2
# Build the exact guest payload before creating or starting Docker.
mkdir -m 700 "$1"
out=$(cd "$1" && pwd)
if $dual_only; then
  PYTHONPATH="$root" python3 "$bundle" "$out/probe.zip" --dual-only
else
  PYTHONPATH="$root" python3 "$bundle" "$out/probe.zip"
fi
size=$(wc -c < "$out/probe.zip" | tr -d ' ')
sha=$(shasum -a 256 "$out/probe.zip" | awk '{print $1}')
[[ "$size" =~ ^[1-9][0-9]{1,5}$ && "$sha" =~ ^[a-f0-9]{64}$ ]] || exit 2

running=$(docker ps -a --format '{{.Image}} {{.Names}}')
if grep -Eiq 'opennv-rosetta|ceos|sonic-vs|c8000|xrv|nxos|vyos' <<<"$running"; then
  echo 'Stop the previous lab first.' >&2
  exit 2
fi
image_id=$(docker image inspect --format '{{.Id}}' "$image")
[[ "$image_id" =~ ^sha256:[0-9a-f]{64}$ ]] || exit 2
cid=
cleanup() {
  if [[ "$cid" =~ ^[0-9a-f]{64}$ ]]; then docker rm -f "$cid" >/dev/null; fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
cid=$(docker create --pull=never --interactive --name opennv-rosetta-lab --network none \
  --cpus 1 --memory 3g --memory-swap 3g --pids-limit 512 --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --mount "type=bind,src=$iso,dst=/inputs/live.iso,readonly" \
  --mount "type=bind,src=$iso.minisig,dst=/inputs/live.iso.minisig,readonly" \
  --mount "type=bind,src=$here,dst=/runner,readonly" \
  --mount "type=bind,src=$here/../macsec,dst=/review,readonly" \
  --mount "type=bind,src=$out,dst=/scratch" \
  --entrypoint /bin/sh "$image_id" /runner/boot.sh)
[[ "$cid" =~ ^[0-9a-f]{64}$ ]] || exit 2
echo "$cid" > "$out/container.id"
echo "$image_id" > "$out/image-id"
if [[ -t 0 ]]; then
  read -r -s -p 'Live CD console password (hidden) ' console
  echo >&2
  printf '%s\n' "$console" | docker start --attach --interactive "$cid"
  unset console
else
  docker start --attach --interactive "$cid"
fi
