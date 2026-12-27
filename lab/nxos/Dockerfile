FROM --platform=linux/arm64 debian:bookworm-slim

LABEL opennv.lab.image="nexus9300v-lite-10.7.1-tcg"

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates coreutils expect openssl ovmf qemu-system-x86 qemu-utils \
 && test -s /usr/share/OVMF/OVMF_CODE.fd \
 && test -s /usr/share/OVMF/OVMF_VARS.fd \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/nxos-lab
COPY run-container.sh run-nxos.exp ./
RUN chmod 0755 /opt/nxos-lab/run-container.sh && install -d -m 0755 /inputs
ENTRYPOINT ["/opt/nxos-lab/run-container.sh"]
