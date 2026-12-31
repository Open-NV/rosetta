# IPv6 filters on SONiC host ports

The virtual switch saved **13 configurations** and installed **19 rules** on the intended Ethernet ports. Eleven configurations filter router advertisements or DHCPv6 messages. Two use echo requests to check the IPv4 and IPv6 fields independently.

**We haven’t tested packet delivery.** These static rules cover selected message patterns. Full RA Guard, DHCPv6-Shield, neighbor inspection and source validation remain open. The [AsterNOS guard commands](../../../docs/sonic-asternos-raguard.md) belong to a separate product.

## Try one example offline

The [combined example](../../../examples/sonic-host-filters.json) filters incoming traffic on Ethernet0 and Ethernet8 when the outer VLAN is 220. From the repository root, run

```sh
.venv/bin/rosetta check-device sonic examples/sonic-host-filters.json
```

Rosetta can recreate the supplied commands. The check still returns exit code 1 and lists items that require review. In particular, confirm which ports face hosts, which lead to routers or relays, and how the switch treats tagged frames. The pinned schema index leaves these ACL tables unverified.

| Match in this example | What to check |
|---|---|
| ICMPv6 type 134, code 0 | [Router advertisements](https://www.rfc-editor.org/rfc/rfc4861.html#section-4.2) can use multicast or unicast. A destination filter limited to all nodes would miss unicast replies. |
| UDP from 547 to 546 | This covers common server replies. [DHCPv6 allows other source ports](https://www.rfc-editor.org/rfc/rfc9915.html#section-7.2). |
| UDP from 547 to 547 | A legitimate relay may use the same pair. Check the port role before applying any filter. |

Rosetta also warns when a higher-priority forward or redirect in the same table covers a drop rule using the same or fewer matching conditions. This check treats the two IPv6 protocol spellings alike. Review overlapping ranges, prefixes, other tables and implicit actions separately.

## What the switch reported

The [test plan](plan.json) selects [synthetic configurations with sources and assumptions](../../../fixtures/research/sonic.json) by ID. They use the [community switch agent’s L3V6 fields](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L4088-L4103), including [ICMPv6 type and code](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/tests/test_acl.py#L708-L720) and [outer VLAN ID](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/tests/test_acl.py#L555-L581). One case exercises the older [IP_PROTOCOL spelling](https://github.com/sonic-net/sonic-swss/blob/7bccf36f21bad27895f52c6872675f07a3640fb5/orchagent/aclorch.cpp#L1334-L1341).

The [saved trial](../../../fixtures/captures/sonic/first-hop/trial.json) used SONiC VS `master.1318746-cbd805516` with four virtual links up. Each case started with the previous test rules and bindings cleared. CONFIG_DB returned every supplied field. STATE_DB marked each rule active. The [offline tests](../../../tests/opennv/test_sonic_first_hop.py) trace each port through its ingress group to the simulated table and compare priorities, actions, values and masks. The guest logged a reboot backend warning. Restart remains untested.

## Replay or reproduce

Replay the saved observations locally without Docker.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_first_hop.py tests/opennv/test_sonic_filter_fields.py
```

For a live run, stop other network OS labs and load the [pinned image](../README.md#artifact-and-image-provenance). Choose a new output directory. The runner starts and removes one isolated guest with one CPU, 3 GiB of memory, NET_ADMIN and read/write access to `/dev/net/tun` for its private links. No ports or host directories are shared.

```sh
.venv/bin/python -m lab.sonic.first_hop.run ../sonic-host-port-trial
```

## What still needs hardware

On an isolated switch, compare host, router and relay ports. Check untagged traffic and other VLANs, unicast and multicast replies, normal neighbor discovery, client requests and permitted relay traffic. Check extension headers and fragments against [RA Guard guidance](https://www.rfc-editor.org/rfc/rfc7113.html#section-3) and [DHCPv6-Shield](https://www.rfc-editor.org/rfc/rfc7610.html). Compare counters with packet delivery before and after restart and after removing the rules.

[Share a short sanitized configuration and your observations](../../../CONTRIBUTING.md#share-a-production-example). Include the switch family, software build, port role and whether you checked the saved settings or observed traffic.
