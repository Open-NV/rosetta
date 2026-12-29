# Ethernet aggregation regression guide

Use the [LACP command guide](lacp.md) for the supported switch syntax and the [inventory](../inventory/README.md) for the lab plan. The [cross-profile tests](../tests/opennv/test_lacp_combinations.py) generate complete synthetic fragments from literal command forms. Each test parameter is part of its pytest ID. Reproduce the entire set offline from the repository root.

```sh
python -m pytest -q tests/opennv/test_lacp_combinations.py
```

Each positive case checks the exact modeled fields after parsing and the complete model after rendering and reparsing. Each changed configuration goes through the same reader used for device readback. Each VyOS case has four distinct changes. Each other positive case has three. A change must be detected even when the remaining fields agree. Keep partial configurations and expected review flags in the results.

| Profiles | Configurations | Variations and assumptions |
| --- | ---: | --- |
| IOS and autonomous XE | 72 each | Catalyst active or passive members, fast or normal PDUs, one through three local members, two thresholds and three priorities. Groups that fall short retain a missing-members finding. |
| NX-OS | 36 | The Nexus subset sets `feature lacp` and the fast rate. Member counts below threshold are intentional. |
| EOS | 72 | Both timer values, member priorities and thresholds. Compare the [separate cEOS packet trial](../lab/eos/lacp/README.md) for actual behavior at the observed checkpoints. |
| [Managed XE](managed-lan-switching.md) | 36 | Three group numbers, independent active and passive choices on two ports, and zero, default and highest numeric priorities. Requires the appropriate LAN hardware, a Manager preview and controller acceptance. |
| [IOS XR](xr-bundles.md) | 48 | Minimum one or two, both member modes, three priority values and short period present or omitted. No protection or standby timing is inferred. |
| SONiC | 12 | Two administrative states, minimum one or two and three member sets. Table keys and string leaf values must survive JSON round trips. Port availability and LACP team state remain external. |
| [VyOS](vyos-bonds.md) | 60 | Two member pairs, five transmit hash choices, both LACP rates and explicit minima of zero, one and two. Rosetta retains the configured number. See the [separate trial with a Linux peer](../lab/vyos/lacp/README.md) for the hardware-independent checks on one configuration. |

In total, the tests check 408 configurations and 1,284 changes within those configurations. Another 84 tests try rendering explicit system, member and aggregate settings from the four switch profiles to each of the other seven targets. Each attempt must stop on the profile mismatch. These generated combinations reuse syntax already represented by the source and tests. They contribute no new primary inventory entries or device observations.

The [managed interface reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) and [XR bundle commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/link-bundling-commands.html) use different ranges for member priority. The [SONiC PortChannel schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-portchannel.yang) defines the minimum in CONFIG_DB. The [VyOS rolling guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html) explains the mode dependencies and hashing choices.

## Checking configured minimums

[Threshold tests](../tests/opennv/test_aggregate_minimums.py) vary the required and available counts independently. The complete-device check counts members separately for each IOS XR bundle, VyOS bond and SONiC PortChannel. A missing member can appear on the candidate, the readback, or both. Check both sides even when the configurations agree. A matching but incomplete configuration still requires review.

In the [SONiC fixtures](../fixtures/typed/sonic.json), `bundle-minimum-1`, `bundle-minimum-2`, `bundle-minimum-1024` and [the tagged uplink](sonic-routes.md#saved-sonic-vs-trial) retain their original inputs. All four need more member rows when evaluated alone. The 1,023 and 1,024 member tests exercise the [schema boundary](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-portchannel.yang#L80-L85) with synthetic input. They make no claim about switch capacity.

## Qualifying the complete Ethernet path

Use one disposable network guest at a time. A Linux peer inside that guest can exercise a bounded negotiation and traffic test. Record the exact operating image and component versions, both member IDs, negotiated partner information and observations before and after each change. Distinguish a live partial bundle from a static configuration that cannot form one. Two passive endpoints will not initiate negotiation with each other.

| Stage | What to vary | Evidence to retain privately |
| --- | --- | --- |
| Boot | One management connection, then a separate trial with a single physical Ethernet connection on an isolated provisioning network | DHCP interface, boot file selection, successful startup and subsequent formation of the aggregate |
| Negotiation | Peer active, passive, silent, or on the wrong member | Local and remote selection, synchronization, collecting and distributing state for each port |
| Member loss | Each individual link, then all links, with and without a threshold | Transit replies in both directions, an independent gateway control, link state and timestamps |
| Restoration | Each member order, including standby replacement | Return of usable service and counters on the expected ports |
| Hardware | Multiple flows, different frame sizes and representative load | Per-member distribution, drops, queue counters and measured interruption |
| MACsec | Correct peer, unauthorized peer, rollover and loss on each protected member | License confirmation, secure association state, fail-closed results, integrity and replay counters |

### Bootstrap and licensing

In the [documented EOS boot sequence](https://www.arista.com/en/um-eos/eos-initial-switch-access), the absence of both startup and zero-touch configuration files allows automatic provisioning. [EOS System Reset](https://www.arista.com/en/um-eos/eos-system-reset) describes DHCP on physical and management ports and the role of options 66 and 67. Design the isolated initial path to work before the port-channel exists. Keep the post-bootstrap bundle configuration as a separate test. The existing [EOS operational fixtures](../fixtures/operations/eos.json) inspect status. They cannot certify provisioning, perform a reload or validate a boot server.

Check [EOS platform licensing](https://www.arista.com/en/support/product-documentation/eos-feature-licensing/eos-platform-licensing) for the exact model and release. The [MACsec guide](https://www.arista.com/en/um-eos/eos-data-plane-security) requires a valid license for every participating switch. Confirm that the intended ports support the combination of MACsec and aggregation. Follow the [hardware checks](macsec.md) with both ends and a controlled load. The [CloudEOS and vEOS Router licensing procedure](https://www.arista.com/en/cg-veos-router/veos-router-license-management) has its own product scope. Never save licensing files, device identifiers or keys in the public evidence.

### Packet observations

The [VyOS monitoring command](https://docs.vyos.io/en/rolling/troubleshooting/monitoring.html) can continue until interrupted. Its [operation-mode wrapper](https://github.com/vyos/vyos-1x/blob/rolling/src/op_mode/tcpdump.py) exposes filtering and saving. Do not assume a built-in packet count or time limit. Use an isolated synthetic link and a separate deadline, and verify the observer has stopped. The [SONiC management VRF design](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/sonic_stretch_management_vrf_design.md) describes ping and traceroute as applications. Check tool flags and routing context on the actual build. A management probe can succeed while the tested data path is down.

The [VyOS](../fixtures/operations/vyos.json) and [SONiC](../fixtures/operations/sonic.json) operational examples stay outside configuration replay. Keep only sanitized observations and command inputs in the project. A diagnostic command cannot fill a missing persistent configuration case.
