# SONiC basic Ethernet and routing variants

This note collects variants from `fixtures/typed/sonic.json` and the new [22-case campaign](../lab/sonic/campaign-ethernet-22.json). The offline test [test_sonic_ethernet_variants.py](../tests/opennv/test_sonic_ethernet_variants.py) reads the synthetic inputs, asserts expected fields independently, and checks parse/render/reparse for representative rows. [test_sonic_capture.py](../tests/opennv/test_sonic_capture.py) checks every exported campaign payload against its observed readback and pinned provenance.

## Variants and readback boundaries

| Feature | Tables and synthetic variations | Fields checked offline | Readback / operational concern |
| --- | --- | --- | --- |
| Hostname | `DEVICE_METADATA\|localhost`; campaign uses three hostname values | hostname string | All 3 of 3 selected fields matched readback. This does not prove that daemons, prompt, DNS, or persistent startup state adopted the value. |
| Ethernet identity | `PORT\|Ethernet0` and `PORT\|Ethernet2`; aliases, indices, lanes, speeds and descriptions | interface name, index, alias, lanes, speed, description | The campaign matched all selected fields on both ports. The lane map and alias are platform inventory claims; compare against actual port wiring. The examples do not set a port MAC address, and DB readback does not prove physical breakout. |
| VLAN database | `VLAN` rows for low/middle/high IDs and lab aliases; typed fixtures also include VLAN 4094 admin up/down | row key, numeric ID, alias/name, enabled boolean in typed variants | All 3 campaign VLAN rows matched. A row readback does not prove ASIC installation or active membership. |
| Trunk VLAN membership | `VLAN_MEMBER` tagged, hybrid, priority-tagged and two-port variants | VLAN ID, Ethernet member and exact tagging mode | All 4 campaign cases matched. SONiC stores membership per VLAN row; no single port-level allowed-VLAN list is inferred. Readback does not prove tagged or untagged packet forwarding. |
| IPv4 addressing | `INTERFACE` subnet, point-to-point and host prefixes, plus dual-stack case | interface key, normalized name and IPv4/IPv6 prefixes | All 4 campaign cases matched. Address keys are composite `interface\|prefix` rows alongside base interface rows. Check FRR/zebra ownership, address installation, neighbor resolution and packet reachability separately. |
| ICMP and path discovery | `LLDP\|GLOBAL.enabled` on/off is a configuration variant. Linux sysctl `net.ipv4.conf.all.send_redirects=0` is a separate host-side fragment. | LLDP boolean; exact sysctl key and disabled state | LLDP is link-layer neighbor discovery, not ICMP. Ping and traceroute are operational commands, not typed CONFIG_DB rows. The host sysctl fixture is not imported into CONFIG_DB and does not prove SONiC startup persistence. |
| BGP session protection / multihop | `BGP_NEIGHBOR` with multihop TTL minimum, maximum, IPv6 peer and dual-peer variants | local/remote AS, peer, multihop flag/TTL, description, keepalive and hold time | All 4 campaign cases matched. `ebgp_multihop_ttl` permits multihop eBGP; it is not GTSM/TTL-security protection. This does not establish a BGP session or route exchange. |

## Concrete table forms

The fixture examples are deliberately small and use documentation prefixes and lab-only names. A VLAN definition and a tagged member are represented in separate CONFIG_DB tables:

```json
{
  "VLAN": {"Vlan20": {"vlanid": "20", "alias": "LAB_20"}},
  "VLAN_MEMBER": {"Vlan20|Ethernet0": {"tagging_mode": "tagged"}}
}
```

The `VLAN_INTERFACE` base row and address row are separate keys. Physical and PortChannel interfaces use the same composite key pattern in their respective tables:

```json
{
  "VLAN_INTERFACE": {
    "Vlan23": {},
    "Vlan23|192.0.2.1/31": {}
  }
}
```

The BGP fixture represents multihop eBGP as neighbor fields, not as a separate process setting:

```json
{
  "BGP_NEIGHBOR": {
    "default|192.0.2.18": {
      "asn": "64513",
      "ebgp_multihop": "true",
      "ebgp_multihop_ttl": "2"
    }
  }
}
```

The current isolated SONiC database campaign stages each JSON payload with `sonic-cfggen -j <file> --write-to-db`, then reads it using `sonic-cfggen -d --print-data`. The verifier compares supplied fields and JSON types; extra rows may remain. The exported [campaign manifest and per-case captures](../fixtures/captures/sonic/campaigns/sonic-ethernet-22/manifest.json) report **22 passed, 0 failed** on VS `master.1318746-cbd805516` (artifact `70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15`). This confirms immediate CONFIG_DB readback for the supplied fields in that image. Reboot persistence is untested. It does not test daemon application, ASIC programming, physical ports, packet behavior, or session establishment. The tests run with:

```sh
.venv/bin/python -m pytest tests/opennv/test_sonic_ethernet_variants.py tests/opennv/test_sonic_capture.py
```

## Upstream sources

The repository's [pinned SONiC schema index](../inventory/schema/sonic.json) records the YANG snapshot at `07b0b1a0c25ee58a97959932c46ac11afcce4982`. The directly relevant upstream model files are [device metadata](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-device_metadata.yang), [physical port](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-port.yang), [VLAN and VLAN interface](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan.yang), [L3 interface](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang), [BGP common neighbor/session fields](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-common.yang), and [BGP neighbor rows](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang).

The upstream [CONFIG_DB reference](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md) documents the localhost metadata row, VLAN/member tables, L3 interface table and composite prefix keys. The [SONiC YANG guidelines](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/SONiC_YANG_Model_Guidelines.md) explain that these models define and validate CONFIG_DB shapes. For host forwarding controls, see the separate [sysctl fixture](../fixtures/host/sonic/redirects.json), [host parser documentation](sonic-host.md#forwarding-sysctls), and [Linux IP sysctl reference](https://docs.kernel.org/networking/ip-sysctl.html).

The campaign provenance pins source revision `cbd805516d447590cbfaa934ee0a444a66673b2f`, CONFIG_DB database 4 and a network-isolated container. The LLDP, ICMP/sysctl and path-discovery distinctions above are not covered by this 22-case campaign. No daemon, ASIC, link, packet, or BGP session qualification is claimed.
