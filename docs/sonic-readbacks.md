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

The campaign capture files retain their original readback evidence and status;
normalization does not rewrite those records or mark their campaign result as
passed.

## Scope of the four runs

| Isolated run | Exact CONFIG_DB matches | Differences |
|---|---:|---|
| [Baseline](../fixtures/captures/sonic/manifest.json) | 28 of 28 | None |
| [Additional settings](../fixtures/captures/sonic/campaigns/sonic-extra-20/manifest.json) | 18 of 20 | The syslog and LLDP scalar types above |
| [Services and routing](../fixtures/captures/sonic/campaigns/sonic-services-37/manifest.json) | 37 of 37 | None |
| [Access, QoS and provisioning](../fixtures/captures/sonic/campaigns/sonic-access-36/manifest.json) | 36 of 36 | None |

These 121 cases use the same Docker VS image. The suite compares each supplied row against an isolated CONFIG_DB write and read. It checks the serialized input digest, each observed field and its JSON type. The public projection omits unrelated rows. A matching port-channel reference, for instance, does not prove the port exists or that the switch can apply that queue map. This test covers database representation only. No MACsec profile, production configuration or key material was used.

## Database test ledger

Across eight isolated runs of the same VS build, 180 of 182 distinct synthetic inputs exactly matched the projected CONFIG_DB values and JSON types. The two differences were LLDP and the syslog port. [Campaign regression tests](../tests/opennv/test_sonic_capture.py) reconcile every manifest and reject repeated case IDs. [Captured rows and image identities](../fixtures/captures/sonic/) remain available for replay.

A database match is one stage. The [OSPF rendering checks](sonic-frr.md) found two independent cases in which exact storage did not preserve the intended generated FRR configuration. Review those results separately before relying on the affected templates.
