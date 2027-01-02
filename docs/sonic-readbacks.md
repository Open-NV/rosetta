# SONiC CONFIG_DB readback normalization

SONiC CONFIG_DB candidates can carry native JSON booleans and numbers, while a
device readback may return the same supported leaves as strings. Rosetta
normalizes only these observed scalar pairs when parsing:

| CONFIG_DB leaf | Accepted values | Typed model value |
| --- | --- | --- |
| `LLDP.GLOBAL.enabled` | `true`, `false`, `"True"`, `"False"` | Boolean |
| `LLDP.GLOBAL.hello_time` | Integer or canonical decimal string, 5 through 254 | Integer |
| `LLDP.GLOBAL.multiplier` | Integer or canonical decimal string, 1 through 10 | Integer |
| `LLDP_PORT.<interface>.enabled` | `true`, `false`, `"True"`, `"False"` | Boolean |
| `SYSLOG_SERVER.<address>.port` | Integer or canonical decimal string, 1 through 65535 | Integer |

Canonical decimal strings contain digits only and have no leading zeroes,
except for the string `"0"` where the field range permits it. Values outside
the listed ranges, booleans in integer fields, alternate boolean spellings,
unknown fields, and incomplete syslog transport/port pairs remain errors.

Parsing the candidate and its observed readback yields the same typed model
when these are the only differences. `translate("sonic", model)` keeps emitting
JSON booleans and numbers from that typed model. `inspect("sonic", native)`
retains the exact input string for callers that need the original readback
representation.

The campaign capture files retain their original readback evidence and status. Normalization does not rewrite those records or mark their campaign result as
passed.

The `FEATURE.has_global_scope` cases retain the original scalar type. A caller
must review this difference before selecting the service scope representation
for a target build.

## Isolated database comparisons

| Isolated run | Exact CONFIG_DB matches | Notes |
|---|---:|---|
| [Baseline](../fixtures/captures/sonic/manifest.json) | 28 of 28 | None |
| [Additional settings](../fixtures/captures/sonic/campaigns/sonic-extra-20/manifest.json) | 18 of 20 | The syslog and LLDP scalar types above |
| [Services and routing](../fixtures/captures/sonic/campaigns/sonic-services-37/manifest.json) | 37 of 37 | None |
| [Access, QoS and provisioning](../fixtures/captures/sonic/campaigns/sonic-access-36/manifest.json) | 36 of 36 | None |
| [Research](../fixtures/captures/sonic/campaigns/sonic-research-21/manifest.json) | 21 of 21 | None |
| [FRR](../fixtures/captures/sonic/campaigns/sonic-frr-26/manifest.json) | 26 of 26 | None at the database layer. Check the [separate routing template findings](sonic-frr.md). |
| [Services](../fixtures/captures/sonic/campaigns/sonic-services-5/manifest.json) | 5 of 5 | None |
| [Gateway](../fixtures/captures/sonic/campaigns/sonic-gateway-9/manifest.json) | 9 of 9 | None |
| [NAT](../fixtures/captures/sonic/campaigns/sonic-nat-4/manifest.json) | 4 of 4 | None |
| [DHCPv6, PAC and scalar retries](../fixtures/captures/sonic/campaigns/sonic-relay-pac-8/manifest.json) | 6 of 8 | Two PAC cases returned strings for both numeric fields |
| [OSPF interface scope](../fixtures/captures/sonic/campaigns/sonic-ospf-scope-8/manifest.json) | 8 of 8 | Two of four [input pairs](sonic-frr.md#interface-scope-comparisons) produced indistinguishable static commands |
| [Portable OSPF templates](../fixtures/captures/sonic/campaigns/sonic-ospf-portable-2/manifest.json) | 2 of 2 | CONFIG_DB storage and portable template rendering only; no daemon or adjacency claim |
| [Flexible counters](../fixtures/captures/sonic/campaigns/sonic-flex-30/manifest.json) | 30 of 30 | 26 groups and four additional cases |
| [Ethernet handoffs](../fixtures/captures/sonic/campaigns/sonic-wan-6/manifest.json) | 6 of 6 | Routed and tagged, /31 and /127, VRFs and admin state |
| [VXLAN mappings](../fixtures/captures/sonic/campaigns/sonic-fabric-6/manifest.json) | 6 of 6 | Explicit VLAN names, TTL modes, IPv6 and NVO references |
| [Fabric globals](../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/manifest.json) | 3 of 3 | Static anycast MAC and EVPN multihoming timers |
| [Dual ToR mux](../fixtures/captures/sonic/campaigns/sonic-mux-10/manifest.json) | 10 of 10 | Heartbeat and link settings |
| [Resource monitoring](../fixtures/captures/sonic/campaigns/sonic-resources-8/manifest.json) | 8 of 8 | CRM thresholds |
| [Password policy](../fixtures/captures/sonic/campaigns/sonic-passwh-9/manifest.json) | 9 of 9 | Expiration, history and complexity settings |
| [Restart and events](../fixtures/captures/sonic/campaigns/sonic-restart-events-14/manifest.json) | 14 of 14 | Timers and event controls |
| [Original DHCP inputs](../fixtures/captures/sonic/campaigns/sonic-dhcp-6/manifest.json) | 6 of 6 | Stored successfully. [Invalid server states and list formats](sonic-dhcp.md) prevent typed conversion. |
| [Corrected DHCP inputs](../fixtures/captures/sonic/campaigns/sonic-dhcp-yang-20/manifest.json) | 20 of 20 | Arrays, active and disabled scopes, class and circuit selection |
| [Chassis](../fixtures/captures/sonic/campaigns/sonic-chassis-9/manifest.json) | 9 of 9 | Thermal and platform settings |
| [Management](../fixtures/captures/sonic/campaigns/sonic-management-9/manifest.json) | 9 of 9 | Management VRF and SSH settings |
| [ECMP and router advertisements](../fixtures/captures/sonic/campaigns/sonic-ecmp-ra-9/manifest.json) | 9 of 9 | Fine-grained paths and IPv6 announcements |
| [Routing](../fixtures/captures/sonic/campaigns/sonic-routing-18/manifest.json) | 18 of 18 | BGP groups and address families |
| [Policy controls](../fixtures/captures/sonic/campaigns/sonic-policy-controls-18/manifest.json) | 18 of 18 | Control-plane policy and related settings |
| [PFC watchdog](../fixtures/captures/sonic/campaigns/sonic-pfcwd-9/manifest.json) | 9 of 9 | Timers and actions |
| [Ethernet variants](../fixtures/captures/sonic/campaigns/sonic-ethernet-22/manifest.json) | 22 of 22 | [Naming and Ethernet cases](sonic-ethernet-variants.md) |
| [Fabric variants](../fixtures/captures/sonic/campaigns/sonic-fabric-30/manifest.json) | 30 of 30 | [Priority maps, scheduling and VXLAN](sonic-fabric-variants.md) |
| [Linked configurations](../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json) | 24 of 24 | [Route dependencies, empty ECMP positions, relay and port QoS](sonic-routes.md) |
| [PortChannel minimums](../fixtures/captures/sonic/campaigns/sonic-lacp-4/manifest.json) | 4 of 4 | [Member rows and a tagged route](sonic-routes.md#portchannel-member-readbacks) |
| [Declared route maps](../fixtures/captures/sonic/campaigns/sonic-route-map-actions-6/manifest.json) | 6 of 6 | [MED, local preference, inline communities and neighbor attachment](route-metrics.md#sonic-declared-policy-sets) |
| [Prefix limits](../fixtures/captures/sonic/campaigns/sonic-prefix-limits-9/manifest.json) | 9 of 9 | [Limit, threshold, explicit booleans and restart bounds](sonic-prefix-limits.md) |
| [Large-community selectors](../fixtures/captures/sonic/campaigns/sonic-large-communities-6/manifest.json) | 6 of 6 | [IPv4 and IPv6 neighbor families](bgp-large-communities.md) |
| [Proxy and gratuitous ARP](../fixtures/captures/sonic/campaigns/sonic-arp-12/manifest.json) | 12 of 12 | [Routed ports, SVIs and VRF assignments](sonic-proxy-arp.md) |
| [IGMP query and join rows](../fixtures/captures/sonic/campaigns/sonic-igmp-12/manifest.json) | 12 of 12 | [Timer bounds and source-specific keys](sonic-frr.md) on Ethernet, aggregate and VLAN interfaces |
| [IPv6 RA MTU](../fixtures/captures/sonic/campaigns/sonic-ra-mtu-6/manifest.json) | 6 of 6 | [Advertised values and omission](sonic-icmp.md) on four routed interface tables |
| [VXLAN map companions](../fixtures/captures/sonic/campaigns/sonic-vxlan-companions-4/manifest.json) | 4 of 4 | [Two numeric values failed YANG loading](sonic-vxlan.md#image-schema-and-storage-comparison) |
| [VXLAN identifiers and boundaries](../fixtures/captures/sonic/campaigns/sonic-vxlan-boundaries-8/manifest.json) | 8 of 8 | [All eight passed model validation](sonic-vxlan.md#image-schema-and-storage-comparison) |
| [Service startup](../fixtures/captures/sonic/campaigns/sonic-feature-24/manifest.json) | 22 of 24 | [Global scope booleans became strings](sonic-feature.md) |
| [Packet exceptions](../fixtures/captures/sonic/campaigns/sonic-copp-traps-16/manifest.json) | 16 of 16 | [Trap assignments, policing groups and MTU and TTL exception rates](sonic-operational-controls.md#packet-exceptions) |
| [Ethernet MTU](../fixtures/captures/sonic/campaigns/sonic-mtu-12/manifest.json) | 12 of 12 | [Ports, bundles, VLANs and inconsistent IPv6 advertisements](ethernet-mtu.md) |
| [Ingress ACL redirects](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/manifest.json) | 14 of 14 | [Twelve next-hop selections and two port redirects](sonic-redirect.md). No ACL forwarding test. |
| [OpenConfig VLANs](../fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/manifest.json) | 8 of 8 | [Translated access and trunk settings](openconfig.md#move-a-switched-trunk-from-eos-to-sonic) |
| [PortChannel modes](../fixtures/captures/sonic/campaigns/sonic-lag-modes-6/manifest.json) | 6 of 6 | [Stored modes and timers](../lab/sonic/lag/README.md). The virtual host could not create the bundles. |
| [DHCP lease inputs](../fixtures/captures/sonic/campaigns/sonic-dhcp-lease-16/manifest.json) | 16 of 16 | Server and interface masks, option values and port selection |
| [LLDP](../fixtures/captures/sonic/campaigns/sonic-lldp-10/manifest.json) | 10 of 10 | Global and per-port discovery settings |
| [LLDP identity](../fixtures/captures/sonic/campaigns/sonic-lldp-identity-12/manifest.json) | 12 of 12 | Advertised aliases and local identity settings |
| [Port rates](../fixtures/captures/sonic/campaigns/sonic-port-rates-7/manifest.json) | 7 of 7 | Fixed rates, negotiation and disabled ports |
| [Multichassis link aggregation](../fixtures/captures/sonic/campaigns/sonic-mclag-unique-12/manifest.json) | 12 of 12 | Peer addressing, unique IP settings and timers |
| [Multichassis port layouts](../fixtures/captures/sonic/campaigns/sonic-mclag-lanes-12/manifest.json) | 12 of 12 | Peer links, lane assignments and timers |
| [NETCONF startup](../fixtures/captures/sonic/campaigns/sonic-netconf-startup-6/manifest.json) | 6 of 6 | Service enablement and local settings |
| [MAC learning](../fixtures/captures/sonic/campaigns/sonic-learning-7/manifest.json) | 7 of 7 | Learning actions and mixed port settings |
| [Route reflection](../fixtures/captures/sonic/campaigns/sonic-reflector-6/manifest.json) | 6 of 6 | [Two clients, mixed roles, IPv6, both families, prefix limits and explicit false](openconfig-bgp-reflection.md) |
| [Sensor polling boundaries](../fixtures/captures/sonic/campaigns/sonic-thermal-4/manifest.json) | 4 of 4 | Interval alone or paired with the administrative setting. [Hardware checks](environmental-controls.md) remain open. |
| [Outbound telemetry and client settings](../fixtures/captures/sonic/campaigns/sonic-telemetry-20/manifest.json) | 20 of 20 | Collector order, timers, certificate references and high-frequency counter groups |
| [NTP servers and pools](../fixtures/captures/sonic/campaigns/sonic-ntp-8/manifest.json) | 8 of 8 | Named and numeric sources, explicit and omitted association types, pool membership and burst settings |
| [DNS search order](../fixtures/captures/sonic/campaigns/sonic-dns-order-5/manifest.json) | 5 of 5 | Ordered multi-suffix and singleton lists, including nonalphabetical order; resolver addresses and option string types |
| [Spanning tree](../fixtures/captures/sonic/campaigns/sonic-stp-5/manifest.json) | 5 of 5 | MST mode, edge and shared links, root guard and PVST PortFast with BPDU shutdown. Database fields only. |
| [Per-VLAN spanning tree](../fixtures/captures/sonic/campaigns/sonic-stp-vlan-10/manifest.json) | 10 of 10 | VLAN priorities, port costs, timers, disabled parents and tagged aggregates. [Service check](openconfig-stp.md#what-sonic-stored) |
| Total | 745 of 751 | Six distinct input cases with type changes |

All manifests record the same SONiC VS build, `master.1318746-cbd805516`, and the same local image digest. The totals count each case ID once. A retry with different input types has its own ID. The suite compares each supplied row against an isolated CONFIG_DB write and read. It checks the serialized input digest, each observed field and its JSON type. The public projection omits unrelated rows. A matching port-channel reference, for instance, does not prove the port exists or that the switch can apply that queue map. This test covers database representation only. No MACsec profile, production configuration or key material was used.

## Database test ledger

[Campaign regression tests](../tests/opennv/test_sonic_capture.py) reconcile every manifest and reject repeated case IDs. [Captured rows and image identities](../fixtures/captures/sonic/) remain available for replay.

Replay all stored cases offline from the repository root. This checks the original mismatches too.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_capture.py
```

A database match is one stage. The [OSPF rendering checks](sonic-frr.md) found two independent cases in which exact storage did not preserve the intended generated FRR configuration. Review those results separately before relying on the affected templates.

In the relay and access trial, both DHCPv6 Interface-ID choices matched. Using the
originally observed strings for Syslog and LLDP also gave exact matches.
Both [PAC](sonic-pac.md) spellings stored the 900-second reauthentication
period and four-client limit as strings. Sending those fields as strings
gave two exact matches. Redis can store both spellings, so these results
cannot tell us which the authentication service accepts. PAC database
configuration remains inspection-only.
