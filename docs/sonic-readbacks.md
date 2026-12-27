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
