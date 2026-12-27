#!/bin/sh
set -eu

rosetta_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cache_dir="$HOME/Library/Caches/opennv-rosetta"
capture_dir="$rosetta_root/fixtures/captures/vyos"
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

docker build --tag "$image_name" "$(dirname -- "$0")"
python3 "$(dirname -- "$0")/run-container.py" "$cache_dir" "$capture_dir" "$image_name" "$container_name"
