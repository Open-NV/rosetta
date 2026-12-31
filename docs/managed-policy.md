# Local filters on Cisco IOS XE Catalyst SD-WAN

A router can save a filter without applying it to a port. Rosetta checks the rules and which Ethernet interfaces use them. [Try the offline example](../fixtures/manager/local-acl/README.md) to compare a Manager preview with two saved configurations.

Use `iosxe_sdwan` with Rosetta’s network model. This feature covers local cEdge policies. Centralized data policies, application routing policies and mirror actions are outside this example. A regular IOS XE `ip access-group` cannot satisfy a managed filter reference.

For rules that reference Controller tags, [compare both files offline](controller-policy.md#check-tags-against-a-branch-router). A local prefix list with the same name cannot supply a missing tag.

## What Rosetta preserves

| Setting | What to look for |
|---|---|
| IPv4 and IPv6 lists | Separate lists under `sd-wan.managed-policy`. Both families can use the same name. Rosetta writes sequences in ascending numeric order. |
| Match conditions | Source and destination addresses, named data prefix lists, source and destination ports, packet length, TCP SYN and packet loss priority. IPv4 adds protocol and DSCP. IPv6 adds next header and traffic class. |
| Actions | Accept or drop, optional logging and a named counter. An accept action can also select a class or policer. |
| Fallback | An omitted `default-action` stays omitted. Cisco documents a default drop. Review unmatched traffic even when no default appears in the file. |
| Source and destination tags | Both IPv4 and IPv6 rules preserve the tag name and direction. An application tag belongs to the centralized policy. |
| Ethernet ports | `sd-wan.transport[].local-access-group` identifies the list, address family and direction. A port or tagged subinterface can have one list per family per direction. Attaching a filter alone creates no tunnel. |

Rosetta reads nested and compact forms such as `policy ipv6 access-list NAME`. It renders the IPv6 modes on separate lines. A host address becomes a /32 or /128 prefix. Port and length matches can hold an ordered set of single values or one inclusive range. The [automated examples](../tools/managed_acl_vectors.py) include synthetic boundary values. Exact ranges, IPv6 combinations with TCP or packet loss priority, and combined actions still need confirmation for the target release.

A policer needs rate in bits per second, burst in bytes and an exceed action of `drop` or `remark`. The model accepts rates from 8 to 10,000,000,000 and bursts from 15,000 to 10,000,000. The YANG JSON rate is a decimal string. Some interfaces have a 1 Gbps ceiling. Check the target port before choosing a rate. Include a referenced policer in the same input.

## How to verify a change

1. Include the Ethernet interface, both filters and any referenced data prefix lists in the same review. A fragment can be read and written correctly while still missing required definitions. Check every reference against its own address family.
2. Compare the Manager preview with both saved views. Check the list name, interface and direction, then the sequence, match conditions, counters and default action. A match only confirms the modeled settings.
3. In an isolated lab with an onboarded router, verify the Manager and router releases, template ownership and recovery path. Send matching and unmatched traffic in each direction for both families. Check delivery and counters, then roll back and repeat. The sample files are synthetic. No paired Manager and router test has been recorded here.

## Cisco references

- [Qualified policy commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) and [interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-sdwan-tunnel-interface-cmds.html) describe the base local lists, policers and interface directions beginning with 17.2.1v. Check each additional command against the installed release.
- [17.x localized policy](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/localized-policy.html) describes the Manager match fields and actions. [IPv6 functionality](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/ipv6-functionality.html) shows the nested CLI add-on, prefix objects and inbound Ethernet attachment.
- [26.x policy guide, pages 118–120](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide.pdf#page=118) shows compact examples, actions and default behavior.
