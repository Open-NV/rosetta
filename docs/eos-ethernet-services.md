# EOS Ethernet pseudowires and VPLS signaling

The [Arista LDP pseudowire guide](https://www.arista.com/en/um-eos/eos-ldp-pseudowire)
describes the named endpoint and two-connector patch. The local Ethernet
connector must be routed with IP routing enabled. A tag selects a type 4
Ethernet VLAN service. The whole-port form selects type 5. The model also
supports two local Ethernet connectors including explicit tag translation.
No tag, VC identifier or endpoint is inferred from a patch name.

| Configuration fragment | Model location | Local evidence |
| --- | --- | --- |
| LDP peer, ID and MTU | `mpls/eos-pseudowire` | Named endpoint stored |
| Numbered interface and LDP connectors | `mpls/eos-patch` | Type 4 on Ethernet3, VLAN 430 stored |
| Untagged connector or two local connectors | `mpls/eos-patch` | Offline parser and renderer |
| BGP VPLS family and IPv4 neighbor activation | `routing/bgp/eos-vpls` | Family and activation stored |

[Carrier trial 4](../fixtures/captures/eos/carrier/trial-4.json) included
all five configuration steps. The parser accepts the singular shorthand
for the LDP collection but writes `pseudowires`, as observed in cEOSarm
4.35.8M. Unnumbered connectors receive labels in input order. Explicit
labels remain in the model. BGP VPLS activation follows the
[EOS routing control guide](https://www.arista.com/en/um-eos/eos-routing-control-functions).
It does not create a VFI, prove an established BGP session or demonstrate
remote label signaling.

Check the [campaign history](../lab/eos/qinq/README.md) before using a
capture as evidence. Prompt mismatches and rejected commands stay visible.
The separate frame check exercises a local QinQ tunnel and trunk only.
A second PE, active LDP session and traffic across a signaled service are
still required to verify the pseudowire data path.

## Device checks

The [tests](../tests/opennv/test_eos_carrier.py) cover missing neighbors,
routing prerequisites, duplicate VC endpoints, reused connectors, and
collisions between patch VLANs and routed subinterfaces. The offline
profile declines a whole-port patch sharing a configured IP address.
Check unmodeled attachments on the target too.

Arista documents tag handling limitations when other ports use a dot1q
tunnel, VLAN mapping, Layer 2 subinterfaces or VXLAN. The device checker
marks recognized combinations for a switch-wide review. Validate platform,
release, MTU, tag order and packet contents on the intended forwarding
hardware. A successful configuration readback cannot establish those properties.
