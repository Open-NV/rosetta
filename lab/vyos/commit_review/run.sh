#!/usr/bin/env bash
# One signed, disposable VyOS live CD. Supply its documented console password on stdin.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
iso="$HOME/Library/Caches/opennv-rosetta/vyos-2026.12.24-0014-rolling-generic-amd64.iso"
image=opennv-rosetta-vyos-lab:local
test -r "$iso" && test -r "$iso.minisig" || exit 2
test "$#" -eq 1 && test ! -e "$1" || exit 2
PYTHONPATH="$root" python3 "$here/preflight.py"
running=$(docker ps -a --format '{{.Image}} {{.Names}}')
if grep -Eiq 'opennv-rosetta|ceos|sonic-vs|c8000|xrv|nxos|vyos' <<<"$running"; then
  echo 'Stop the previous lab first.' >&2
  exit 2
fi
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
cid=$(docker create --pull=never --interactive --name opennv-rosetta-lab --network none \
  --cpus 1 --memory 3g --memory-swap 3g --pids-limit 512 --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=128m \
  --mount "type=bind,src=$iso,dst=/inputs/live.iso,readonly" \
  --mount "type=bind,src=$iso.minisig,dst=/inputs/live.iso.minisig,readonly" \
  --mount "type=bind,src=$here,dst=/review,readonly" \
  --mount "type=bind,src=$out,dst=/scratch" --entrypoint /bin/sh "$image" /review/boot.sh)
[[ "$cid" =~ ^[0-9a-f]{64}$ ]] || exit 2
echo "$cid" > "$out/container.id"
docker start --attach --interactive "$cid"
