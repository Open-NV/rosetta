# Route selected SONiC traffic to a next hop

An ingress access list can select traffic from an Ethernet partner and direct it to a particular IP neighbor. In this example a packet arriving on Ethernet0 from `198.51.100.0/24` selects `192.0.2.1` through Ethernet4. This is a configuration fragment. The interfaces and neighbor must exist.

```json
{
  "ACL_TABLE": {
    "EXTRANET4": {
      "type": "L3",
      "stage": "INGRESS",
      "ports": ["Ethernet0"]
    }
  },
  "ACL_RULE": {
    "EXTRANET4|PARTNER": {
      "priority": "2020",
      "REDIRECT_ACTION": "192.0.2.1@Ethernet4",
      "SRC_IP": "198.51.100.0/24"
    }
  }
}
```

Save the fragment as `partner.json`. From a [Rosetta checkout](../README.md), run the following offline.

```sh
.venv/bin/rosetta parse sonic partner.json > partner-model.json
.venv/bin/rosetta translate sonic partner-model.json
```

Under `packet-filters`, the rule has action `redirect`. Its `sonic-redirect` object records the original action format and either a port or an ordered list of IP next hops. The parser assigns sequence numbers by descending priority so JSON key order cannot change rule evaluation. The native table name, rule name and priority survive the conversion.

## What the virtual switch saved

One isolated SONiC VS guest running `master.1318746-cbd805516` returned all supplied fields in [14 trials](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/manifest.json). Each trial started with an empty CONFIG_DB. The [original input fragments](../fixtures/research/sonic.json) and [replay tests](../tests/opennv/test_sonic_redirect.py) cover both IPv4 and IPv6.

| Example | What to check |
|---|---|
| [Single next hop](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-single.json) or [address alone](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-resolved.json) | Keep the interface when present. An address alone requires the switch to resolve it. |
| [TCP service on a bundle](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-service.json) | Two ingress ports share the policy. The selected service has higher priority than the drop rule. |
| [Group of neighbors](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-group.json) | Preserve each neighbor and its outgoing interface. Verify behavior when one neighbor fails. |
| [Compatibility syntax](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-compat.json) | Preserve `PACKET_ACTION` with the `REDIRECT:` prefix. Never combine it with `REDIRECT_ACTION`. |
| [VLAN interface](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-svi.json) or [IPv6 link-local address](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-link-local.json) | Check VLAN membership. A link-local address needs an outgoing interface. |
| [Ethernet port](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v4-port.json) or [port channel](../fixtures/captures/sonic/campaigns/sonic-acl-redirect-14/sonic-redirect-v6-port.json) | These two cases specify only a port. They count toward ACL coverage. The other twelve select an IP next hop and count toward policy-based routing. |

## Check a saved observation

In [two consecutive trials on the same virtual switch image](../lab/sonic/acl_redirect/README.md), saving a rule before its next hop existed left it inactive. Four seconds after the neighbors appeared, both rules were still inactive. After reapplication they became active. Removing the neighbors later left both rules active at the three-second check.

Run these comparisons offline. The first two should exit with status 1. The third should exit with status 0.

```sh
.venv/bin/rosetta check-sonic-redirect examples/sonic-redirect-neighbors-learned.json
.venv/bin/rosetta check-sonic-redirect examples/sonic-redirect-neighbors-removed.json
.venv/bin/rosetta check-sonic-redirect examples/sonic-redirect-rules-reapplied.json
```

| Saved observation | What Rosetta reports |
|---|---|
| [Neighbors appeared](../examples/sonic-redirect-neighbors-learned.json) | `rule-not-confirmed-active` for both rules |
| [Neighbors disappeared](../examples/sonic-redirect-neighbors-removed.json) | `next-hop-not-confirmed` for both active rules |
| [Rules reapplied in the lab](../examples/sonic-redirect-rules-reapplied.json) | Both checks pass. Packet delivery is still unverified. |

Use observations from the same switch, time and routing context. The input is a Rosetta JSON file with five fields. Keep it private. The command reads the file without contacting a switch.

| Field | Contents |
|---|---|
| `readback` | Saved CONFIG_DB `ACL_TABLE` and `ACL_RULE` rows for the selected ingress tables. Include all rules in each table. |
| `table_status`, `rule_status` | Map each table and rule name to its STATE_DB status. Remove the leading `ACL_TABLE_TABLE` or `ACL_RULE_TABLE` and the first vertical bar from the key. A rule name includes the table and rule separated by a vertical bar. |
| `oper` | Interface names and their `oper_status` from APPL_DB port rows. Include ingress and egress ports. |
| `neighbors` | List of APPL_DB `NEIGH_TABLE:interface:address` keys. Include all possible interfaces for an unqualified next hop. |

The check flags missing or inactive rules, down ports, ambiguous neighbor matches and incomplete groups. It cannot detect stale snapshots, confirm physical programming or measure traffic. Exit status 2 means Rosetta could not read or validate the observation.

For a standard L3V6 table prefer `NEXT_HEADER` for the protocol number, such as `"NEXT_HEADER": "6"` for TCP. [The switch software](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L1334-L1341) warns about the older `IP_PROTOCOL` spelling. Rosetta preserves the spelling and rejects both fields in one rule. The linked trial confirmed both spellings produced the same IPv6 TCP match.

## What still needs a switch

Rosetta flags both ACL tables as unverified in the pinned SONiC schema. A database match confirms storage. The [separate FRR traffic trial](../lab/sonic/split/pbr/) used the routing daemon directly. It supplies no evidence that these ACLs forwarded packets.

1. On an isolated switch, verify ingress redirect support, port assignments, IP interfaces, neighbor resolution and a known normal route. Check the ACL rule status and hardware counters.
2. Send matching traffic and a control flow that misses the rule. Check the actual output interface and destination MAC address. For the service example, verify that a lower priority rule drops the other selected traffic.
3. Remove and restore one neighbor, then restart the switch with the saved configuration. Verify which rules return and where both flows go. Remove the rules and confirm normal routing resumes.

## Evidence and assumptions

The [SONiC build](https://github.com/sonic-net/sonic-buildimage/tree/cbd805516d447590cbfaa934ee0a444a66673b2f/src) pins the switch software used for these examples. The [upstream test](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/tests/test_acl.py#L729-L773) and [its rule builder](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/tests/dvslib/dvs_acl.py#L413-L443) show direct and IP-based redirection. The [action parser](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L2219-L2279) handles both spellings. [Next-hop parsing](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/nexthopkey.h#L18-L88) and [group parsing](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/nexthopgroupkey.h#L15-L27) describe the separators.

The [PortChannel schema](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-portchannel.yang#L79-L82) allows one to four digits. Rosetta preserves leading zeros, including in `PortChannel0001`.

These synthetic variations assume standard ingress L3 or L3V6 tables. The [SONiC ACL design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/Extend-L3V6ACLs.md) describes capability differences. IPv6 selectors, bundles, VLAN interfaces and groups still require release-specific testing. A [reported failure with unresolved ARP](https://github.com/sonic-net/sonic-buildimage/issues/4457) is a reason to check neighbor state. Rosetta rejects egress redirects, custom packet-only table types, mixed families and ambiguous actions in this profile.
