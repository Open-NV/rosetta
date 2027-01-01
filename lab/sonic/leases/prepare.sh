#!/usr/bin/env bash
# Fetch public inputs into a new local cache. Run from the repository root.
set -euo pipefail
umask 077
cache="${1:?Supply a new directory outside the repository}"
mkdir -- "$cache"
revision=07b0b1a0c25ee58a97959932c46ac11afcce4982
base="https://raw.githubusercontent.com/sonic-net/sonic-buildimage/$revision"
src="src/sonic-dhcp-utilities/dhcp_utilities"
for file in "$src/common/utils.py" "$src/dhcpservd/dhcp_cfggen.py" \
    "$src/dhcpservd/dhcp_option.csv" dockers/docker-dhcp-server/kea-dhcp4.conf.j2
do
    curl --fail --silent --show-error --max-time 45 "$base/$file" -o "$cache/${file##*/}"
done
image=$(python -c 'from lab.sonic.leases.run import IMAGE_PIN; print(IMAGE_PIN)')
# This temporary downloader has Internet access. No server or switch service runs here.
docker run --rm --pull never --platform linux/amd64 --memory 1g --cpus 1 \
    --security-opt no-new-privileges --entrypoint /bin/sh "$image" -ec '
    mkdir -p /tmp/empty
    echo "deb https://deb.debian.org/debian bookworm main" >/tmp/debian.list
    debian_apt() {
        apt-get -o Dir::Etc::sourcelist=/tmp/debian.list \
            -o Dir::Etc::sourceparts=/tmp/empty -o Acquire::Languages=none \
            -o Acquire::Retries=1 -o Acquire::https::Timeout=20 "$@"
    }
    debian_apt update >&2
    debian_apt install -y --no-install-recommends --download-only kea-dhcp4-server=2.2.0-6 >&2
    cd /var/cache/apt/archives
    tar cf - *.deb
' >"$cache/pkgs.tar"
python - "$cache" <<'PY'
from lab.sonic.leases.run import files
from pathlib import Path
import sys

print("Verified", sum(1 for _ in files(Path(sys.argv[1]))), "pinned input files.")
PY
