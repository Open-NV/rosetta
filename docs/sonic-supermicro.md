# Supermicro Enterprise Advanced SONiC VLAN snooping

The [32 synthetic command sets](../fixtures/distribution/sonic-supermicro.json) and [YANG model](../opennv_rosetta/yang/opennv-sonic-snooping.yang) cover selected IPv4 IGMP snooping edits. The [Supermicro CLI reference](https://www.supermicro.com/en/support/manuals/product/network/enterprise-advanced-sonic-cli-reference-guide/Content/cli-reference/commands-i-j.htm) describes this vendor syntax. The [publication page](https://www.supermicro.com/en/support/manuals/product/network/enterprise-advanced-sonic-cli-reference-guide/Content/boilerplate/legal.htm) identifies manual revision 1.0, November 11, 2025. A matching image release and switch SKU remain unconfirmed.

From a checkout run `python tools/explorer.py`. Open `inventory/explorer.html` locally, search for `supermicro` and expand SONiC → Snooping. Vendor examples are separate from the primary community CONFIG_DB cases and lab results. No Supermicro image was used. The commands do not establish MLD snooping, routed multicast behavior, ASIC programming, port eligibility or support in [upstream SONiC](https://github.com/sonic-net/SONiC/issues/2528).

## Offline use

Save a command set such as the following in `igmp.cfg`.

```text
interface Vlan 310
 ip igmp snooping
 ip igmp snooping querier
 ip igmp snooping version 3
 ip igmp snooping query-interval 60
 ip igmp snooping query-max-response-time 8
 ip igmp snooping last-member-query-interval 500
```

```sh
rosetta parse-supermicro-igmp igmp.cfg > igmp.json
rosetta translate-supermicro-igmp igmp.json > regenerated.cfg
```

Both commands operate on local files and write to standard output. The Python functions `parse`, `validate` and `render` live in `opennv_rosetta.sonic_snooping`. Use the ordinary `parse sonic` command for CONFIG_DB JSON.

| Setting | Supported form | Interpretation |
|---|---|---|
| Snooping, querier, fast leave | Explicit setting or `no` | An omitted setting stays absent. A VLAN-wide disable must be the only edit on that VLAN. |
| Query interval | 1–18,000 seconds | The documented default is 125 seconds. |
| Last-member query interval | 100–25,500 milliseconds | The documented default is 1,000 milliseconds. |
| Maximum response time | 1–25 seconds | The documented default is 10 seconds. |
| Version | 1, 2 or 3 | An explicit 2 and a reset have different representations. |
| Router interface | `mrouter interface Ethernet4` | The port must already exist and be eligible for VLAN membership. |
| Static group | IPv4 multicast address and interface | The same group can have several receivers. A removal identifies one group and port. |

The individual static-group examples use the [RFC 5771 documentation block](https://www.rfc-editor.org/rfc/rfc5771#section-9.2) `233.252.0.0/24`. The combined scenarios use synthetic groups in the administratively scoped range.

The ordered model uses one stanza per VLAN and numbers each command from one. It rejects conflicting edits to the same setting, router port or group and port pair. The profile accepts single VLAN IDs 1–4094 and a limited local spelling of Ethernet and PortChannel names. It excludes ranges, global commands, interactive prompts and unrelated interface commands. Supermicro illustrates a PortChannel as a static receiver. The Ethernet receiver variants are assumptions to check on the target.

## Verification

Run `python -m pytest -q tests/opennv/test_sonic_snooping.py` in the development environment. Each case includes its expected model, source, assumptions and a device verification step. Confirm the active querier, router ports and receiver membership on an isolated VLAN. Exercise joins, leaves and aging with a receiver and a nonmember port. Test fast leave only on a suitable single-receiver port. Confirm the two-group example retains the second group when the first is removed. Restore the original VLAN settings after testing.
