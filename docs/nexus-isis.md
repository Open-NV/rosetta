# IS-IS on NX-OS and EOS

## Configuration model

The [NX-OS 10.5 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) describes feature activation, process settings and interface commands. Rosetta requires `feature isis`, a process NET and explicit IPv4 unicast in the NX-OS subset. IPv6 unicast may also be enabled. Interface activation retains `ip router isis` and `ipv6 router isis` independently, including both orders on a dual-stack port. Verify the platform, license and software release before using the [NX-OS examples](../fixtures/research/nxos.json). They have offline coverage.

The [EOS IS-IS guide](https://www.arista.com/en/um-eos/eos-is-is) documents process address families, passive Ethernet interfaces, metrics and overload settings. Both profiles model manual overload and an explicit startup interval. NX-OS accepts 5 through 86400 seconds in this profile. For EOS the model uses positive 32-bit seconds. Confirm the permitted range on the release in use.

## What cEOS stored

[Trial 5](../fixtures/captures/eos/flowspec/trial-5.json) on cEOSarm-lab 4.35.8M matched the NET, IPv4 and IPv6 families, the 90-second startup timer, and an enabled, passive Ethernet1 with metric 45. The process accepted `passive ethernet 2`, but that line was absent under the router. [Trial 6](../fixtures/captures/eos/flowspec/trial-6.json) confirmed the same input appears as `isis passive` under Ethernet2.

Rosetta maps both forms to the same state. On an explicitly activated port, the passive flag belongs to its IS-IS attachment. An unattached port retains `eos-isis-passive` without adding `isis enable`. Duplicate settings and conflicting process ownership fail validation. The [regression tests](../tests/opennv/test_nexus_isis.py) cover both cases.

The [combined candidate](../fixtures/captures/eos/flowspec/trial-6-candidate.cfg) groups the input commands by parent. The [scoped readback](../fixtures/captures/eos/flowspec/trial-6-scoped.cfg) consolidates only lines matched in the individual allowlists. Neither file is a complete running configuration. Replay compares every observed command path and the [expected model](../fixtures/captures/eos/flowspec/trial-6-expected.json). See [FlowSpec and BGP monitoring](flowspec.md) for reproduction. Adjacency formation, route installation, overload timing after reboot and actual diversion of transit traffic still need operational tests.
