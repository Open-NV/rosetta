# IOS and autonomous IOS XE Ethernet pseudowires

Use `cisco-l2vpn` for the local end of a static Ethernet service. The
profile distinguishes classic IOS from autonomous IOS XE. A complete
candidate normally includes the attachment and all referenced local
definitions. Inspect `check_device(...).candidate.unresolved` when
importing a fragment that omits them.

| Service | Typed intent | Additional verification |
| --- | --- | --- |
| Port-mode VPWS | Physical Ethernet attachment, remote IPv4 PE, VC ID, inline MPLS encapsulation or named MPLS pseudowire class | Exclusive port, transport LSP, MTU and control-word negotiation |
| VLAN VPWS | Ethernet subinterface with an explicit VLAN classifier and xconnect | Verify both attachment policies and tag disposition |
| Manual VPLS | Static VFI, numeric VPN ID, IPv4 neighbors with optional explicit VC IDs | Validate mesh, peer capabilities, flood behavior and split horizon |
| Bridge domains | Direct VFI binding or bridge with VFI and service-instance members | Verify membership, EFP classification, spanning-tree design and platform scale |

The model rejects duplicate remote endpoint and VC pairs, including a VC
inherited from the VFI. A VFI cannot claim different bridge domains via
two syntax forms. A whole-port xconnect excludes competing child interfaces
and service instances. An [Ethernet service instance](ios-ethernet-services.md)
can be referenced by port and local ID. The profile does not infer missing
local definitions from a remote address.

The older `iosxe-vpls` example remains a negative case because its
ASN-style identifier does not meet the manual VFI numeric grammar.
Compare `iosxe-manual-vfi-bridge-efp` in the [XE examples](../fixtures/research/iosxe.json).
The [regression suite](../tests/opennv/test_cisco_l2vpn.py) also exercises
class lookup, subinterface ownership and conflicting local memberships.
These cases have offline evidence only. Vendor image support, signaling,
interoperability and customer traffic still require an appropriate PE lab.

The implementation follows the [IOS VPLS guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/mp_l2_vpns/configuration/15-s/mp-l2-vpns-15-s-book/mp-vpls.pdf),
[IOS XE VPLS guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-mp-vpls.html),
[IOS XE AToM chapter](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-any-transport-xe.html)
and [IOS port-mode restrictions](https://www.cisco.com/en/US/docs/ios-xml/ios/mp_l2_vpns/configuration/15-1s/mp-any-transport.html).
Check the [managed XE model](sdwan-coverage.md#ethernet-l2vpn) separately.
