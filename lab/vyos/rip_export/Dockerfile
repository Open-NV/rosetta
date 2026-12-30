FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates expect minisign qemu-system-x86 qemu-utils \
 && rm -rf /var/lib/apt/lists/*

COPY run-vyos.exp /lab/run-vyos.exp
COPY run-container.sh /lab/run-container.sh
COPY run-vyos-extra.exp /lab/run-vyos-extra.exp
COPY run-vyos-policy.exp /lab/run-vyos-policy.exp
COPY run-vyos-config.exp /lab/run-vyos-config.exp
RUN chmod 0555 /lab/run-vyos.exp /lab/run-container.sh /lab/run-vyos-extra.exp /lab/run-vyos-policy.exp /lab/run-vyos-config.exp
COPY macsec/run.exp /lab/macsec/run.exp
COPY rip_export/run.tcl /lab/rip_export/run.tcl
COPY aaa/run.exp /lab/aaa/run.exp
RUN chmod 0555 /lab/aaa/run.exp
RUN mkdir -p /inputs /scratch /captures
ENTRYPOINT ["/lab/run-container.sh"]
