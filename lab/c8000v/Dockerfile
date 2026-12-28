FROM --platform=linux/arm64 debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends coreutils expect qemu-system-x86 seabios \
 && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /inputs /captures \
 && chmod 0700 /inputs /captures

COPY run-container.sh /lab/run-container.sh
COPY ethernet.cfg run-c8000v-ethernet.exp /lab/
COPY rip.cfg run-c8000v-rip.exp mpls.cfg run-c8000v-mpls.exp /lab/
COPY run-c8000v.exp /lab/run-c8000v.exp
COPY ipsec.cfg run-c8000v-ipsec.exp /lab/
COPY ospfv3.cfg run-c8000v-ospfv3.exp replay_ospfv3.py /lab/
COPY run-c8000v-full-readback.exp /lab/run-c8000v-full-readback.exp
COPY fabric.cfg fabric-nve-probe.cfg run-c8000v-fabric.exp /lab/
COPY te.psv run-c8000v-te.exp /lab/
COPY run-c8000v-servers.exp /lab/run-c8000v-servers.exp
COPY servers/ /lab/servers/
RUN chmod 0555 /lab/run-container.sh /lab/run-c8000v.exp /lab/run-c8000v-full-readback.exp /lab/run-c8000v-fabric.exp /lab/run-c8000v-servers.exp /lab/run-c8000v-ospfv3.exp /lab/replay_ospfv3.py

ENTRYPOINT ["/lab/run-container.sh"]
