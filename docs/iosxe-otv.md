# Ethernet OTV on autonomous IOS XE

Rosetta owns the `xe-otv` container only on the standalone IOS XE profile. The examples are synthetic. Cisco documents the adjacency-server feature on ASR 1000 and CSR 1000V. Check release, licensing, platform and hypervisor before testing. Neither the Catalyst 8000V captures nor a successful parser round trip establish OTV operation.

## What the model preserves

- The [Cisco IOS XE OTV chapter](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-confg.html) describes site identity, a local site bridge domain, the join port, IS-IS controls and Ethernet services. This projection admits a nonzero 32-bit site number in dotted or prefixed hex form, site domains 1–4096, overlay numbers 0–512 and overlay service identifiers 1–8000. The fixture subset uses single-tag services and bridge domains through 4094. A service fragment can omit the control plane. Missing joins, services and site details leave the candidate unqualified.
- A multicast overlay declares one ASM control group and one to eight nonoverlapping SSM ranges inside 232/8. Verify multicast reachability, PIM, IGMP and group allocation. A single device can contain overlays using different transports.
- A unicast-only overlay has a server role, an ordered primary and optional secondary address, or both. The [XE adjacency-server chapter](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/lan-wan/b-lan-wan/m_wan-otv-adj-server.html) describes server-only and client forms. The [ASR and CSR application example](https://www.cisco.com/c/en/us/support/docs/routers/asr-1000-series-aggregation-services-routers/117158-configure-otv-00.html) includes a server that references its own join address. Rosetta preserves both spellings. Duplicate addresses, group commands on a unicast overlay and non-IPv4 registrations are rejected. A client order change changes the modeled intent.
- The join can reference a supported Ethernet interface, Ethernet subinterface or port channel. Service instances on the local physical interface and on the overlay have separate ownership. Keep the site-hello domain local.

## Exercise the examples

The [source rows](../fixtures/research/iosxe.json) use IDs beginning with `iosxe-otv-unicast-`. Pair `server-self` with `client-single` for two extended VLANs. For one extended VLAN, combine `server-primary`, `server-secondary`, `client-redundant` and `client-alternate-site`. The counts and roles are specific to these examples.

```python
import json
from pathlib import Path
from opennv_rosetta.otv_overlay import check_unicast_overlay

rows = json.loads(Path("fixtures/research/iosxe.json").read_text())
edges = {row["id"]: row["native"] for row in rows}
result = check_unicast_overlay(
    edges["iosxe-otv-unicast-server-self"],
    edges["iosxe-otv-unicast-client-single"],
)
assert result.passed_overlay_checks
print(result.reviews)
```

This check deliberately assumes one enabled edge at each distinct site, one overlay per edge and a directly connected IPv4 core. Each join needs an explicit MTU of at least 1542 for the example's 1500-byte payload plus 42 bytes of overhead. A larger encapsulation stack requires its own budget. The check compares the VLAN set across sites and VLAN/bridge-domain pairs within each site. Local service IDs may differ. It verifies explicit join addressing, role coverage, client preferences, a separate internal link and a local hello attachment. A different valid design can fail these conservative checks. Results contain reason codes only.

## Live qualification outstanding

On eligible isolated routers, verify end-to-end DF path MTU and reachability before enabling overlays. Record image, entitlement and topology, collect running configuration and inspect `show otv`, adjacency and replication-list state. Check site hellos, remote MAC learning and bidirectional packet delivery per VLAN. Confirm the local site VLAN stays local. Exercise server loss, secondary registration and restoration, then repeat with blocked multicast and undersized paths as negative controls. Separately test multiple edges per site, AED election and split-brain prevention.

The [offline tests](../tests/opennv/test_otv_overlay.py) cover conflicts and incomplete inputs. They cannot qualify any live adjacency, MTU, failure recovery or forwarding.
