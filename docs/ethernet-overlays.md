# Ethernet tunnels on VyOS

[IOS XE Ethernet over GRE](iosxe-eogre.md) has its own service-provider tunnel examples. The VyOS bridge tests below do not establish interoperability with those tunnels.

The [VyOS Geneve guide](https://docs.vyos.io/en/rolling/configuration/interfaces/geneve.html) and [tunnel guide](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html) describe these Ethernet overlays. The outer links in this lab are Ethernet. Routed GRE and [multipoint GRE with NHRP](nhrp.md) have their own models.

## Capture and replay

A single signed VyOS 2026.12.24-0014 rolling guest ran with one virtual CPU and a Linux peer namespace on an internal QEMU Ethernet hub. The peer used the second guest port. Neither endpoint had an external uplink. The [eleven commands](../lab/vyos/ethernet_tunnels/candidate.set) committed together. The [readback](../fixtures/captures/vyos/ethernet_tunnels/running-readback.set) contains only those commands, in candidate order with observed quoting. Replay compares both sides with the [typed snapshot](../fixtures/captures/vyos/ethernet_tunnels/expected.json).

The [probe](../lab/vyos/ethernet_tunnels/probe.py) checked interface type, operational settings, VNI and destination port where applicable. It sent three IPv4 echo requests with a 1,372-byte payload per direction, using a 1,400-byte IP packet with fragmentation prohibited. Each test bound traffic to its tunnel. See the [recorded counts and hashes](../fixtures/captures/vyos/ethernet_tunnels/trial-1.json).

| Phase | Peer Geneve VNI | Replies from peer | Replies from VyOS |
|---|---:|---:|---:|
| Geneve on UDP 6082 | 10120 | 3/3 | 3/3 |
| GRETAP | 10120 | 3/3 | 3/3 |
| Geneve with only the peer VNI changed | 10121 | 0/3 | 0/3 |
| GRETAP with the same underlay | 10121 | 3/3 | 3/3 |
| Geneve restored | 10120 | 3/3 | 3/3 |

Only the synthetic IPv4 topology above has software forwarding evidence. Check underlay reachability, path MTU, source selection, fragmentation, IPv6, bridge behavior, policy, failure handling and throughput on the actual pair of devices.

## Configuration boundaries

- An interface's `vyos-ethernet-tunnel` container retains explicit tunnel properties. The normal interface configuration owns descriptions, addresses, VRFs, disabled state and MTU. A bridge member must be an Ethernet tunnel with no conflicting routed configuration.
- Geneve retains a unicast remote, a VNI, and an optional explicit MAC and UDP port. The [pinned VyOS CLI](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_geneve.xml.in) includes the MAC leaf and [VNI numeric constraint](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/vni.xml.i) of 0 through 16777214. Those endpoints are parser cases. Only VNI 10120 was configured on the VyOS guest. The renderer leaves an omitted port unspecified.
- GRETAP requires distinct source and remote addresses of the same family. The IPv4 form is `gretap` and the IPv6 form is `ip6gretap`. Closed-world checks flag a source absent from other local interfaces. Routing and next-hop resolution are separate operational checks.
- The [additional cases](../fixtures/research/vyos.json) include bridge membership, dual-stack inner addresses, IPv6 underlays, VRFs, MTU and disabled interfaces. Each has a source and assumptions. The [tests](../tests/opennv/test_vyos_ethernet_tunnels.py) exercise malformed data and unsupported targets.

## Reproduction

Run `python -m pytest tests/opennv/test_transit_labs.py tests/opennv/test_vyos_ethernet_tunnels.py` in the project environment to replay saved data. For the isolated live test follow the [VyOS lab prerequisites](../lab/vyos/README.md) and run `sh lab/vyos/run.sh ethernet-tunnels`. Wait for cleanup before starting another image. Review the new private output before copying any allowlisted record into the repository.
