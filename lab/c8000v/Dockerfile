FROM --platform=linux/arm64 debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends coreutils expect qemu-system-x86 seabios \
 && rm -rf /var/lib/apt/lists/*

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /inputs /captures \
 && chmod 0700 /inputs /captures

COPY run-container.sh /lab/run-container.sh
COPY ethernet.cfg run-c8000v-ethernet.exp /lab/
COPY urpf.cfg run-c8000v-urpf.exp replay_urpf.py /lab/
COPY rip_peer.py /lab/
COPY edge.cfg edge_peer.py run-c8000v-edge.exp /lab/
COPY edge-filter.cfg edge_filter_peer.py run-c8000v-edge-filter.exp /lab/
COPY alert_peer.py link_carrier.py run-c8000v-alerts.exp /lab/
COPY dual-wan.cfg dual_wan_peer.py run-c8000v-dual-wan.exp /lab/
COPY vrf-pat.cfg vrf_pat_peer.py /lab/
COPY vrf-static.cfg vrf_static_peer.py /lab/
COPY subnet-nat.cfg subnet_nat_peer.py /lab/
COPY vrf-mixed.cfg vrf_mixed_peer.py /lab/
COPY vrf-filter.cfg run-c8000v-filter.exp /lab/
COPY vrf-tcp.cfg vrf_tcp_peer.py /lab/
COPY vrf-idle.cfg vrf_idle_peer.py /lab/
COPY rip.cfg run-c8000v-rip.exp mpls.cfg run-c8000v-mpls.exp /lab/
COPY run-c8000v.exp /lab/run-c8000v.exp
COPY ipsec.cfg run-c8000v-ipsec.exp /lab/
COPY ospfv3.cfg run-c8000v-ospfv3.exp replay_ospfv3.py /lab/
COPY bgp.cfg run-c8000v-bgp.exp replay_bgp.py /lab/
COPY bgp-tuning.cfg bgp-limits.cfg bgp-limitdefaults.cfg flex.cfg hosting.cfg track.cfg run-c8000v-tuning.exp replay_tuning.py /lab/
COPY run-c8000v-track.exp replay_track.py /lab/
COPY policy.cfg largecomm.cfg run-c8000v-policy.exp /lab/
COPY nat64.cfg nat64-numbered.cfg nat64-pool-variant.cfg run-c8000v-nat64.exp /lab/
COPY accounting.cfg run-c8000v-accounting.exp /lab/
COPY audit.cfg run-c8000v-audit.exp /lab/
COPY aaa.cfg aaa-new-model.cfg run-c8000v-aaa.exp replay_aaa.py /lab/
COPY run-c8000v-full-readback.exp /lab/run-c8000v-full-readback.exp
COPY fabric.cfg fabric-nve-probe.cfg run-c8000v-fabric.exp /lab/
COPY te.psv run-c8000v-te.exp /lab/
COPY management.psv run-c8000v-management.exp /lab/
COPY run-c8000v-survey.exp /lab/
COPY epc_peer.py run-c8000v-epc.exp /lab/
COPY nat-subnets.psv bgp-direct-filters.psv links.psv security.psv transport.psv routing.psv run-c8000v-routing.exp /lab/
COPY evc.psv evc-explicit.psv run-c8000v-evc.exp /lab/
COPY bfd.cfg run-c8000v-bfd.exp /lab/
COPY bfd-static.cfg run-c8000v-bfd-static.exp /lab/
COPY bfd_path.py bfd_wire.py rip_peer.py /peer/lab/c8000v/
COPY acl_portable_peer.py acl-portable.psv run-c8000v-acl-portable.exp /lab/
COPY acl6_peer.py acl6.psv acl6-messages.psv run-c8000v-acl6.exp /lab/
COPY probe.psv run-c8000v-probe.exp /lab/
COPY appnav.psv run-c8000v-appnav.exp /lab/
COPY cdp-filter.psv run-c8000v-cdp-filter.exp /lab/
COPY cdp_peer.py run-c8000v-cdp-wire.exp /lab/
COPY run-c8000v-utd.exp run-c8000v-secondary.exp /lab/
COPY dhcpv6-pd.psv dhcpv6-iaid.psv replay_pd.py run-c8000v-pd.exp /lab/
COPY handoff.psv run-c8000v-handoff.exp /lab/
COPY eogre.psv run-c8000v-eogre.exp /lab/
COPY run-c8000v-servers.exp /lab/run-c8000v-servers.exp
COPY servers/ /lab/servers/
RUN chmod 0555 /lab/run-container.sh /lab/run-c8000v.exp /lab/run-c8000v-full-readback.exp /lab/run-c8000v-fabric.exp /lab/run-c8000v-servers.exp /lab/run-c8000v-ospfv3.exp /lab/replay_ospfv3.py /lab/run-c8000v-bgp.exp /lab/replay_bgp.py /lab/run-c8000v-tuning.exp /lab/replay_tuning.py /lab/run-c8000v-track.exp /lab/replay_track.py /lab/run-c8000v-aaa.exp /lab/replay_aaa.py /lab/run-c8000v-urpf.exp /lab/replay_urpf.py

ENTRYPOINT ["/lab/run-container.sh"]
