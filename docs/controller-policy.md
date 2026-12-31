# Offline Catalyst SD-WAN Controller policy review

`opennv_rosetta.controller` reads a deliberately small subset of Cisco Catalyst
SD-WAN Controller policy CLI. It is an offline syntax, projection, and reference
review tool. It does not connect to Cisco SD-WAN Manager or a Controller, push
configuration, activate policy, or prove that an edge accepted or is enforcing
the policy.

The Controller model has its own YANG namespace and root,
`opennv-sdwan-controller:controller` in `urn:opennv:sdwan-controller`. It is
separate from the local edge device model `opennv-rosetta:device`. Keep
Controller policy input in its own file and workflow. Do not paste this policy
fragment into an IOS XE edge configuration or treat it as interface
configuration.

## Review command

Use a saved Controller configuration as input.

```sh
rosetta audit-controller fixtures/controller/aar.cfg
```

A readable, supported document always returns review items. The exit status distinguishes unresolved references from invalid input.

| Exit | Meaning |
| --- | --- |
| `0` | The selected subset parsed and round-tripped, with no unresolved references |
| `1` | The subset parsed and round-tripped, but the offline input has unresolved references |
| `2` | Input is invalid or outside the supported subset |

Exit `0` is not deployment approval. The report is intentionally limited to
counts, review codes, and dependency classes. It does not print policy values.
The review list remains present at exit `0`, including controller release,
site scope and activation checks. A round trip confirms only that this parser
can read and render its bounded model.

The [AAR](../fixtures/controller/aar.cfg), [OMP preference](../fixtures/controller/omp.cfg) and [SIG](../fixtures/controller/sig.cfg) cases define their local list references. The [tag counter](../fixtures/controller/tags.cfg) intentionally leaves its VPN list and tag definitions external. The reader rejects overlapping attachments even when two singleton site lists use different names for the same site ID.

## Check tags against a branch router

A policy can keep the same name while its list of customer networks changes. The [Controller example](../fixtures/controller/scenarios/central-tags.cfg) groups two IPv4 ranges and two IPv6 ranges under `PARTNERS`. The [branch router](../fixtures/devices/managed/partner-tags.cfg) uses that tag in both inbound access lists on GigabitEthernet5.

```sh
rosetta audit-controller fixtures/controller/scenarios/central-tags.cfg \
  --data-edge fixtures/devices/managed/partner-tags.cfg
```

Expect three tags, two local access rules with tag references, one matching site and VPN attachment, and no unresolved references. The report omits customer names and addresses. The [application routing example](../fixtures/controller/scenarios/aar-tags.cfg) checks the same partner networks against an application tag and an SLA.

**Try a change.** Copy the Controller example to `candidate.cfg`. In the copy, change `192.0.2.0/25` to `192.0.2.0/26`. Half of that range will fall outside the list. Run the comparison from the repository root.

```sh
rosetta audit-controller candidate.cfg \
  --previous-tags fixtures/controller/scenarios/central-tags.cfg \
  --data-edge fixtures/devices/managed/partner-tags.cfg
```

Look for `membership_changed` equal to 1. This counts tags whose list references or contents changed. Reordering members leaves the count unchanged. Added and removed tags have separate counts. Use two complete tag inventories for this comparison. An ID change for an existing name or reuse of an ID under a different name returns exit code 1. Check the affected flows before approval, even if the comparison exits 0.

### Which names have to agree?

- Define the tags under `tag-instances` on the Controller. Their list names resolve under `tag-instances lists`. A same-named object under `policy lists` cannot satisfy that reference.
- Source and destination matches require network lists. A local IPv6 rule needs IPv6 members. The directionless `tag-instance` match selects applications in centralized data and application routing policies.
- A router file alone leaves these references external. Pair it with a Controller file using `--data-edge`. A standalone `tag-instances` block can check local tag references alone. For site and VPN scope include the data policy and its attachment as well.
- Review missing IDs or member lists. Cisco's [policy command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html) specifies unique IDs from 1 through 4294967295 and requires recreating a tag to change its ID. The examples use both `id` and `tag-id`. Rosetta preserves the supplied form and flags `tag-id` for release verification.

[Cisco's 17.x guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/policy-config-tagging.html) lists IOS XE Catalyst SD-WAN 17.9.1a, Manager 20.9.1 and Controller components 20.9.x. It limits a configuration to 255 tags and each tag to 64 objects. Rosetta counts the named member lists across both address families. Application lists must be in a separate tag. The guide excludes multi-tenancy.

The [26.x CLI guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide/c-policy-configuration-tagging/c-configure-packet-tagging-using-the-cli.html) shows the Controller and local commands. These examples were checked offline. On an enrolled lab fabric, compare the assigned IDs and list membership on the Controller and each edge, then test matching and excluded traffic in both address families. Check ACL counters, application recognition and the selected path after distribution and rollback.

## Check the target sites

A site list can mix single IDs and inclusive ranges such as `site-id 100-199`.
Rosetta checks the endpoints without expanding the range. It rejects overlapping
members within a list and conflicting attachments across lists, including a
shared endpoint. For data policies, `all` covers both `from-service` and
`from-tunnel`. Separate directions can use the same sites.

Use [the branch example](managed-sig.md#check-a-branch-against-its-policy)
to compare site membership and declared VPNs with `--data-edge`. This option
also checks local tag references. It never activates the policy. The
[central policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide/sd-wan-centralized-policy/config-centralized-policies.html)
documents site ranges and the default treatment of unmatched traffic. When
a data policy omits its default action, the audit warns about an implicit drop
and the renderer preserves the omission.

## Supported policy subset

Use an optional `tag-instances` block, one `policy` block and an optional `apply-policy` block. The reader accepts
both compact single-member definitions and indented definitions. A list may
contain multiple distinct site IDs, service VPNs, IPv4 prefixes, applications or application families. The model
keys each membership by name and value. Keep entries with the same name
together. The writer emits nested list and attachment blocks.

| Example | Checks |
| --- | --- |
| [Application routing](../fixtures/controller/variants/applications.cfg) | Multiple VPNs and sites, data prefixes, UDP port range, DSCP, packet loss priority, log and count, strict SLA and a default SLA class |
| [Central data](../fixtures/controller/variants/services.cfg) | A TCP SYN match, several destination ports, two packet-length forms, default accept and an explicit drop |
| [Combined control and data](../fixtures/controller/variants/joint.cfg) | Independent outbound control and tunnel-side data attachments to one site, OMP preference, default reject and default drop |

The [managed policy scenarios](../fixtures/controller/scenarios/README.md) add
application and family membership, DNS request and response selection, strict
and preferred color actions, backup colors, transport NAT, logged drops,
DSCP rewriting and SIG fallback. A missing application list is an unresolved
dependency. Signature availability, split DNS behavior, color availability
and traffic treatment require a release-specific lab. An explicit SIG
fallback can send traffic along the routing table when inspection tunnels
are down. The audit flags that risk even with all local references resolved.

The [Cisco qualified policy commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)
show nested site and VPN membership, application actions and match forms.
The [central policy examples in Cisco's 26.x policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide.pdf#page=86)
describe default actions and policy direction. The examples use synthetic
values. No Manager activation, live Controller readback, tunnel measurement
or site forwarding test was available.

A port selector can contain one number, a space-separated list of distinct
numbers or one ascending inclusive range. Packet length accepts a single
value or one range. Both use 0–65535. DSCP uses 0–63. The parser rejects
mixed range/list expressions, overlapping sites in the same direction,
invalid action combinations and TCP SYN with an explicit non-TCP protocol.
An unresolved data prefix or default SLA class appears in the audit even
when the remaining objects are complete.

Sequences must be numbered in increasing order. The parser rejects duplicate
sequence numbers and duplicate fields. Named site, VPN, application, prefix and SLA
references are checked against the supplied input. Missing tag definitions
remain unresolved until you supply them in the Controller file.

Remaining gaps include application groups,
fallback-best-tunnel, IPv6
policy matches, TLOC and community-based control policy, and many data-policy
actions. The reader also excludes Manager-generated policy wrappers, topology,
VPN membership policy, policy ordering across feature blocks, or device
capability limits. Unsupported constructs return invalid status instead of
being passed through as opaque text.

For SLA thresholds, the YANG model accepts latency and jitter from 1 through
1000 ms and loss from 1 through 100 percent. Cisco's IOS XE Catalyst SD-WAN
17.x policy guide documents those ranges. Its qualified command reference and
Cisco's [Manager workflow guidance](https://www.cisco.com/c/en/us/customer-success/cisco-catalyst-sd-wan/getting-started-guide/configure-and-apply-application-aware-routing--aar--policies-for.html)
describe loss as 0 through 100 percent. This parser intentionally keeps the
conservative 1–100 bound; check the exact release's Manager preview and
qualified command reference if zero loss is required. These values are policy
limits, not measured path results.

Policy defaults differ by kind. Cisco documents nonmatching AAR traffic as
forwarded without SLA consideration unless a default SLA action is configured.
Control policy defaults to rejecting a route when no sequence matches, and
centralized data policy defaults to dropping a packet when no sequence
matches. Rosetta records explicit defaults and leaves omitted ones absent.
Review the effective Manager preview for the intended fallback. The audit
flags explicit data-policy default drops for an unmatched-traffic review.

## VPN, site and Ethernet scope

An AAR policy uses a VPN list to select service VPNs and an `apply-policy`
site list to select overlay sites. Cisco documents AAR as affecting traffic
from the service side toward the tunnel side; the application policy has no
in/out direction keyword. It evaluates ordered match-action sequences and
uses BFD tunnel measurements for loss, latency and jitter. A strict SLA action
can drop matching traffic when no tunnel satisfies the SLA. Nonmatching AAR
traffic is normally forwarded without SLA consideration. See Cisco's
[IOS XE Catalyst SD-WAN 17.x AAR guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/application-aware-routing.html).

Within a policy, sequences are evaluated from the lowest number upward. For
service-to-tunnel traffic, Cisco documents the order as LAN input access list,
AAR, centralized data policy, then WAN output access list. For
tunnel-to-service traffic, AAR is not evaluated; data policy and local access
lists still matter. Data-policy actions such as SIG redirection can override a
matching AAR rule. Review the combined path and rule ordering, not only each
policy block in isolation.

Centralized data policy has an explicit service-to-tunnel, tunnel-to-service,
or both-direction attachment. Centralized control policy changes OMP route
handling. Cisco states that control policy remains on the Controller and is
not pushed to local devices, while data policy is pushed to selected IOS XE
edges. Cisco Manager requires policy application to selected sites and VPNs
and activation for the policy to take effect. See the
[centralized policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/policies/ios-xe-17/policies-book-xe/centralized-policy.html).

The Ethernet tenant interface is a separate edge configuration concern. Check
that the physical service-side Ethernet interface belongs to the intended
service VPN and that local routing and any interface ACLs agree with the
central policy. The Controller model does not inspect that interface or infer
its VPN from an IP address. For a data policy, check both its VPN list and its
site/direction attachment. For AAR, check the service VPN and site attachment.
Do not attach a centralized policy directly to an Ethernet interface.

An `action accept` with `sig` is only the modeled policy action. Cisco's
qualified command reference describes `sig` as enabling VPN multiplexing and
demultiplexing for the SIG tunnel. Provision and qualify the appropriate SIG
tunnel separately before applying a matching policy. Verify the edge tunnel,
VPN and failover behavior; this model does not validate them. A data-policy
rule that redirects traffic to SIG can also take precedence over matching AAR
behavior, so review the combined policy sequence and intended traffic path.

Site overlap and multiple attachments require particular care. Cisco warns
that a site must not receive multiple policies of the same type through
overlapping site lists. Rosetta checks every supplied site ID across lists,
including data-policy direction overlap when one attachment specifies both
directions. It cannot see memberships behind unresolved list names or other
documents already active on Manager or the Controller.

## Qualification and release checks

Use this order before deployment:

1. Identify the intended Controller, Manager and IOS XE edge releases, device
   models, tenant VPNs, site IDs and interface roles. Check each release's
   qualified policy command reference and feature limits.
2. Run `audit-controller` on the exact candidate. Resolve the reported named
   references. For `external-tag-instance`, verify the corresponding
   tag-instance definitions and their own lists separately.
3. In Manager, build or import the policy using supported objects, inspect its
   preview, confirm site/VPN selection and direction, and review overlap with
   other centralized policies. Confirm the policy is activated on the intended
   Controller cluster.
4. On the Controller, verify stored policy definitions, attachments, and
   effective OMP route changes for control policy. Do not expect centralized
   control policy itself to appear in local edge configuration.
5. On each affected edge, verify the policy receipt and effective local
   configuration. Use `show policy from-vsmart` for received policy. For AAR,
   check `show sdwan policy app-route-policy-filter` and tunnel SLA/BFD state;
   for control policy, check the expected OMP route with `show sdwan omp
   routes`. For SIG, check tunnel state and fallback; for Ethernet service
   traffic, verify the correct VPN, interface path, and representative traffic.
6. Compare the result with the approved change and rollback plan. Confirm
   actual forwarding and failure behavior in a qualified lab or controlled
   deployment. A clean offline audit does not replace these checks.

The [qualified IOS XE SD-WAN policy command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)
documents policy command modes and release qualification for AAR, control and
data policy, tag-instance matching, SLA classes and SIG actions. Qualification
can vary across IOS XE, Manager and Controller releases; use the documentation
matching the intended deployment rather than assuming this subset is
universally accepted.
