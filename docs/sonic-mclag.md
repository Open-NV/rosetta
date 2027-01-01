# SONiC MCLAG peer configuration

`sonic-switching` models the MCLAG domain, members and per-VLAN address exceptions, while `interfaces` models the PortChannel and physical aggregate members. PortChannel configuration includes the documented switchport mode (`routed`, `access` or `trunk`), administrative state, minimum links, and LACP key (`auto` or 1–65535). Physical memberships are represented by each Ethernet interface's `aggregate-id`.

Reference validation checks that the peer-link and MCLAG member PortChannels are declared, every member refers to the configured domain, and an MCLAG member PortChannel has at least one declared physical member. For every PortChannel with an explicit `min_links`, the checker also counts that PortChannel’s own declared members. It can report both a missing MCLAG member and a [minimum link shortfall](aggregation-labs.md#checking-configured-minimums) on the same device. The paired examples use reciprocal `source_ip` and `peer_ip` values, the same domain and PortChannel IDs, and illustrative Ethernet port identities. A single-device model cannot prove peer symmetry, link state, LACP negotiation, MCLAG formation, dual-active protection, ASIC support or forwarding. Review issue `sonic-mclag-peer-and-dual-active-review-required` remains present for device review.

The domain and interface field shapes follow the pinned [SONiC MCLAG YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mclag.yang). PortChannel mode and LACP key follow [SONiC PortChannel YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-portchannel.yang).

## Compare two switches

For a pair of switches sharing the same downstream devices, run `rosetta check-pair sonic left.json right.json` on the two CONFIG_DB inputs. Use the supported tables and include the port, VLAN and PortChannel definitions. The check runs offline. Try the two saved readbacks from the repository root.

```python
import json
from pathlib import Path
from opennv_rosetta.peer_check import check_pair

folder = Path("fixtures/captures/sonic/campaigns/sonic-mclag-lanes-12")

def peer(side):
    record = json.loads((folder / f"sonic-mclag-lanes-peer-{side}.json").read_text())
    return json.dumps(record["sanitized_readback_config"])

result = check_pair("sonic", peer("a"), peer("b"))
print(result.passed_pair_checks, result.issues)
```

The pair prints `True ()`. Use `peer("a")` twice to see the duplicate VLAN address and mismatched peer addresses. A passing result still leaves the live checks listed under `reviews`.

Rosetta compares the domain, reciprocal peer addresses, timers, client PortChannels and VLAN tags. Each VLAN listed under `MCLAG_UNIQUE_IP` needs `{"unique_ip": "enable"}`, a matching VLAN and a domain. The pair check expects the same exceptions on both sides, with distinct addresses on matching subnets. A missing lane map on a participating physical port needs review. Use the actual port assignments for your switch.

Omitting the keepalive interval or session timeout uses one second or 30 seconds respectively for the comparison. Rendering preserves the omission. The timeout must be at least three times the keepalive interval. For example, an 11-second interval with the default timeout fails.

## What the virtual switch verified

We ran the same 12 configurations twice on SONiC VS `master.1318746-cbd805516`. Only the physical port lane assignments changed.

| Port definitions | Saved and read back unchanged | Passed the image's YANG checks |
| --- | --- | --- |
| Without lanes | [12 of 12](../fixtures/captures/sonic/campaigns/sonic-mclag-unique-12/manifest.json) | [0 of 12](../fixtures/captures/sonic/mclag/schema-without-lanes.json) |
| With example lanes | [12 of 12](../fixtures/captures/sonic/campaigns/sonic-mclag-lanes-12/manifest.json) | [12 of 12](../fixtures/captures/sonic/mclag/schema-with-lanes.json) |

With lanes supplied, the image also rejected all six deliberately invalid variants. These removed a domain or VLAN, disabled an exception, added an unknown field, or used two incompatible timer combinations. [Repeat the checks](../lab/sonic/README.md#compare-mclag-port-definitions) on the pinned build.

The peers were checked independently. A connected pair still needs tests of address resolution, peer reachability, traffic after a link failure and recovery when both switches believe they are active. The [MCLAG design](https://github.com/sonic-net/SONiC/blob/master/doc/mclag/MCLAG_Enhancements_HLD.md) describes an internal isolation table for the peer link. It does not establish a user-configurable private VLAN. This build's model lookup found none of the exact names `ISOLATION_GROUP_TABLE`, `PORT_ISOLATION`, `PTP`, `PTP_PORT` or `SYNCE`. Other names and vendor builds remain open.
