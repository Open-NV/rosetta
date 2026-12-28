# cEOSarm-lab 4.35.8M multicast readback

The [fixed campaign](../../../../lab/eos/campaign/multicast-v1.json) ran on a fresh SHA-512-verified guest with one CPU, a 3 GiB cap and no Docker network. The guest was removed at the end of the run. Use `lab/eos/run.sh campaign-multicast` with the licensed archive and checksum outside the repository.

[Trial 1](trial-1.json) matched 23 selected lines in six cases. Each case recorded only commands, statuses and allowlisted running configuration. The selector matches the complete parent chain. For example, a line below another VRF or address family cannot satisfy the planned hierarchy. The cases share a guest. The IGMP check follows the PIM port setup.

This verifies explicit IPv4 multicast routing, a static RP, routed-port PIM settings, IGMPv2 and its query interval, a VLAN querier toggle, and a disabled MSDP peer with a description. No receiver or peer participated. Querier election, convergence, replication and forwarding remain open.
