# SONiC CRM thresholds

Rosetta maps the switch resources in the [pinned community CRM schema](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-crm.yang).
The [schema regression](../tests/opennv/test_sonic_ops.py) compares the
set of non-DPU threshold fields with the command-path snapshot, and
checks that the campaign covers each of them. DASH resources are
conditional on DPU device metadata and remain outside this switch profile.

| Monitoring area | Resource names |
| --- | --- |
| ACLs and switching | ACL counters, entries, groups and tables, FDB entries |
| Routing | IPv4 and IPv6 neighbors, next hops and routes, next-hop groups and members |
| Services | Destination and source NAT entries, multicast entries |
| Transport | MPLS ingress segments and next hops, SRv6 local SIDs and next hops |

The model keeps IPv4 routes in the original `crm-route` object. Other
resources occupy `crm-threshold` rows keyed by resource. An optional
`crm-polling-interval` records seconds. The renderer preserves numeric
fields as decimal strings in CONFIG_DB. It retains both allowed
capitalizations of percentage, used and free. Threshold values are uint16.
Supply the high and low settings together with high greater than low.
Percentage thresholds must each be below 100.

The [eight-case campaign](../lab/sonic/campaign-resources-8.json) covers
the thresholds and two reciprocal MCLAG configurations. Database matches
only establish field storage. A threshold measures resource usage and
does not allocate entries. Check ASIC accounting, available resources,
threshold events and clearing behavior with controlled load.
