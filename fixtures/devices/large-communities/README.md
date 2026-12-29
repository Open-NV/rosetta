# Extranet export with BGP large communities

These offline fixtures attach one outbound policy to 192.0.2.2 in AS 64513. The local AS is 64512. Each policy accepts only the exact prefix `198.51.100.0/24`, adds `4200000001:120:7` and `64512:0:4294967295`, and rejects all other exports. The second value exercises the full width of the local data fields. The addresses and ASNs are for a disposable lab.

| Configuration | What to check in the native input |
|---|---|
| [Autonomous IOS XE](iosxe.cfg) | Explicit standard export selector on the IPv4 family. Check standard communities for unintended disclosure too. |
| [Nexus NX-OS](nxos.cfg) | Per-neighbor IPv4 unicast policy and both selector. Verify which attributes the release actually sends. |
| [IOS XR](iosxr.cfg) | NCS example with a prefix-set, RPL pass and drop, and explicit external-neighbor transmission. Check platform and release before use. |
| [Arista EOS](eos.cfg) | A global neighbor route map and an explicit large-only selector. |
| [VyOS](vyos.set) | Two values under one additive action and a per-family export attachment. Verify FRR's send defaults on the target. |

These are policy fragments. Ethernet addressing, a route source, neighbor authorization and import policy must be supplied separately. Test the exact /24, both /25s and an unrelated prefix. Repeat with an existing third value to check preservation. Inspect type 32 on the receiving peer and confirm that removal of the permitted route withdraws it. Check for unintended ordinary and extended communities independently.

[Scope and source notes](../../../docs/bgp-large-communities.md) explain the remaining platforms and separate CLI, database and peer evidence. The [regression checks](../../../tests/opennv/test_large_community.py) verify local policy structure. They do not establish the behavior of these five attachments on devices.
