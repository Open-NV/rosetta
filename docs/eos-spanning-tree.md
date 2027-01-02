# EOS spanning tree and interface names

The [Arista spanning tree guide](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) documents MSTP, RSTP, rapid PVST and disabled mode. Rosetta preserves the explicit mode, including `none` in an existing configuration. Disabling spanning tree can create loops. Changing mode can interrupt traffic. A topology review is required before testing either change.

The system model stores each explicitly configured MST priority under its own instance number. Instance zero represents the internal tree. The profile accepts a single instance per command from 0 through 4094 and priorities from 0 through 61440 in increments of 4096. Verify the actual platform's active instance limits. Check that both ends agree on region name, revision and VLAN assignments before assessing convergence.

The interface model preserves the bare PortFast command and the distinct edge, normal, network and auto forms. Explicit BPDU Guard enablement and disablement remain distinct from omission. An input that restores a default needs separate handling. The parser rejects routed ports with these switched-port settings. A device review must confirm the intended port role. A CLI readback cannot prove that an unwanted BPDU shuts a port, that a loop is prevented or that recovery works.

The [isolated cases](../lab/eos/campaign/stp-v1.json) check exact selected settings on an unconnected virtual switch. They also exercise the two-token [loopback](https://www.arista.com/en/um-eos/eos-ipv4) and [port-channel](https://www.arista.com/en/um-eos/eos-port-channels-and-lacp) interface spellings. Use `bash lab/eos/run.sh campaign-stp` after completing any other guest runs. The RSTP and MST cases are successive states on one guest.

On cEOSarm-lab 4.35.8M, [all six checks](../fixtures/captures/eos/stp/trial-1.json) matched on 2026-12-28. Each check used its own running configuration readback. The isolated Ethernet port had no external peer, and the aggregate had no member links. LACP, port failure, BPDU handling and physical forwarding remain untested in this experiment.

See [port protection overrides and the two cEOS readback trials](openconfig-stp.md#what-the-virtual-switches-returned). In a [separate forwarding test](openconfig-stp.md#what-happened-to-traffic), removing a local exception let the global guard disable the port when the peer sent a BPDU.

## Isolated MLAG control VLANs

The [EOS VLAN guide](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans) describes VLAN membership through trunk groups. The VLAN's `trunk group` and the Port-Channel's `switchport trunk group` are distinct bindings. Rosetta preserves repeated groups and checks the group names, VLAN declarations and referenced interfaces. The [MLAG examples](ethernet-pairs.md#independent-eos-heartbeat-and-reload-behavior) use an SVI with `no autostate` and a single explicit `no spanning-tree vlan-id` command. The device check flags a peer VLAN group on another trunk, or spanning tree disabled outside the declared control VLAN. Check for other paths before accepting an exception. A loop can disrupt the entire broadcast domain.

[Ethernet range notation](https://www.arista.com/en/um-eos/eos-port-channels-and-lacp) such as `interface Ethernet1-2` expands to two separate typed ports. Range parsing accepts contiguous flat EOS Ethernet numbers with a maximum of 512 selected ports. It rejects overlapping declarations, routed addresses, nested commands and ambiguous chassis ranges. The [tests](../tests/opennv/test_eos_ethernet_ranges.py) verify individual membership and retained original text through inspection. A syntactically valid Port-Channel number does not confirm the hardware's maximum ID or aggregate capacity.
