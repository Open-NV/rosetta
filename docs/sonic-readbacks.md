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

## Isolated database comparisons

| Isolated run | Exact CONFIG_DB matches | Differences |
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
| [Flexible counters](sonic-flex.md) | 30 of 30 | 26 groups and four additional cases |
| [Ethernet handoffs](../fixtures/captures/sonic/campaigns/sonic-wan-6/manifest.json) | 6 of 6 | Routed and tagged, /31 and /127, VRFs and admin state |
| [VXLAN mappings](../fixtures/captures/sonic/campaigns/sonic-fabric-6/manifest.json) | 6 of 6 | Explicit VLAN names, TTL modes, IPv6 and NVO references |
| [Fabric globals](../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/manifest.json) | 3 of 3 | Static anycast MAC and EVPN multihoming timers |
| Total | 243 of 247 | Four distinct input cases with type changes |

These 247 cases use the same Docker VS image. The suite compares each supplied row against an isolated CONFIG_DB write and read. It checks the serialized input digest, each observed field and its JSON type. The public projection omits unrelated rows. A matching port-channel reference, for instance, does not prove the port exists or that the switch can apply that queue map. This test covers database representation only. No MACsec profile, production configuration or key material was used.

## Database test ledger

[Campaign regression tests](../tests/opennv/test_sonic_capture.py) reconcile every manifest and reject repeated case IDs. [Captured rows and image identities](../fixtures/captures/sonic/) remain available for replay.

A database match is one stage. The [OSPF rendering checks](sonic-frr.md) found two independent cases in which exact storage did not preserve the intended generated FRR configuration. Review those results separately before relying on the affected templates.

In the relay and access trial, both DHCPv6 Interface-ID choices matched. Using the
originally observed strings for Syslog and LLDP also gave exact matches.
Both [PAC](sonic-pac.md) spellings stored the 900-second reauthentication
period and four-client limit as strings. Sending those fields as strings
gave two exact matches. Redis can store both spellings, so these results
cannot tell us which the authentication service accepts. PAC database
configuration remains inspection-only.
