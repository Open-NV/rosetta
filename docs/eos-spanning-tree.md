# EOS spanning tree and interface names

The [Arista spanning tree guide](https://www.arista.com/en/um-eos/eos-spanning-tree-protocol) documents MSTP, RSTP, rapid PVST and disabled mode. Rosetta preserves the explicit mode, including `none` in an existing configuration. Disabling spanning tree can create loops. Changing mode can interrupt traffic. A topology review is required before testing either change.

The system model stores each explicitly configured MST priority under its own instance number. Instance zero represents the internal tree. The profile accepts a single instance per command from 0 through 4094 and priorities from 0 through 61440 in increments of 4096. Verify the actual platform's active instance limits. Check that both ends agree on region name, revision and VLAN assignments before assessing convergence.

The interface model preserves the bare PortFast command and the distinct edge, normal, network and auto forms. Explicit BPDU Guard enablement and disablement remain distinct from omission. An input that restores a default needs separate handling. The parser rejects routed ports with these switched-port settings. A device review must confirm the intended port role. A CLI readback cannot prove that an unwanted BPDU shuts a port, that a loop is prevented or that recovery works.

The [isolated cases](../lab/eos/campaign/stp-v1.json) check exact selected settings on an unconnected virtual switch. They also exercise the two-token [loopback](https://www.arista.com/en/um-eos/eos-ipv4) and [port-channel](https://www.arista.com/en/um-eos/eos-port-channels-and-lacp) interface spellings. Use `bash lab/eos/run.sh campaign-stp` after completing any other guest runs. The RSTP and MST cases are successive states on one guest.

On cEOSarm-lab 4.35.8M, [all six checks](../fixtures/captures/eos/stp/trial-1.json) matched on 2026-12-28. Each check used its own running configuration readback. The isolated Ethernet port had no external peer, and the aggregate had no member links. LACP, port failure, BPDU handling and physical forwarding remain untested in this experiment.
