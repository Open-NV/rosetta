# IOS XR Ethernet services

A routed VLAN subinterface and a Layer 2 attachment can use similar VLAN IDs.
Rosetta keeps the `l2transport` qualifier and the Ethernet flow point (EFP)
match in `interfaces/interface/config/xr-efp`. The subinterface number
identifies the attachment. An explicit tag determines the wire match.

The [ASR 9000 carrier Ethernet guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/carrier-ethernet-model.html)
describes VLAN matches and the Layer 2 subinterface syntax. The
[point-to-point service guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-26xx/m-implement-point-to-point-layer-2-services.html)
describes the xconnect, attachment and remote pseudowire.

| [Research case](../fixtures/research/iosxr.json) | Intent preserved | What to verify on a device |
| --- | --- | --- |
| `iosxr-access-vlan-bridge-port` | Untagged match and bridge membership | Native frame classification, MAC learning and isolation |
| `iosxr-trunk-vlan-bridge-efp` | Inclusive VLAN range in one domain | Boundary tags and traffic outside the range |
| `iosxr-qinq-efp-subinterface` | Specific outer and inner VLAN, symmetric two-tag pop | Both tags on egress and payload MTU |
| `iosxr-ethernet-wan-efp-pseudowire` | Single tag, symmetric pop, xconnect, remote IPv4 peer and PW ID | MPLS/LDP transport, remote peer agreement, encapsulation and payload forwarding |

The offline checks require each binding to identify a modeled EFP. They
reject multiple bindings on one attachment, duplicate pseudowire endpoints,
and conflicting matches across EFPs on the same parent. Distinct inner tags
can share an outer tag. Ranges with rewrite, wildcard matches, ambiguous
single and double tagging, raw physical-port xconnects, redundancy and
interworking remain outside this subset. Recheck parent port capabilities,
overlaps with external configuration and hardware scale. The
[tests](../tests/opennv/test_xr_services.py) exercise modeled intent. A
matching configuration still requires live verification on the target line card.

The [ASR 9000 Ethernet guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/interfaces/configuration/guide/b-interfaces-hardware-component-cg-asr9000-74x/b-interfaces-hardware-component-cg-asr9000-71x_chapter_0110.html) also shows subinterface index `.0`. The `iosxr-efp-zero-index` regression keeps index zero distinct from VLAN zero, which this subset rejects.
