# BGP peer groups and templates

Rosetta stores native definitions in `routing/bgp/peer-templates`. A neighbor
uses either a local remote AS or a named `inherit-session` reference. An
address family can separately attach an IOS XE `inherit-policy`. Rendering
keeps the definitions and their references. Changing an inherited setting
can affect every member, so `merge()` rejects edits to existing definitions
or the reassignment of an existing binding.

| Platform and source | Modeled subset | What to verify |
|---|---|---|
| [IOS 15](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/irg-basic-net-0.pdf#page=64) | Named peer group, remote AS, description and numbered member | Default family activation, AF-specific overrides and effective attributes on each peer |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html) | Peer groups, session templates, policy templates and one ordered parent per policy | Inherited and local policy order. A single neighbor cannot mix peer groups with peer templates |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) | A session group or a neighbor group with up to one unicast family | Effective session, active families and eBGP import and export policy |
| [Nexus NX-OS](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/9-x/unicast/configuration/guide/l3_cli_nxos/l3_advbgp.html) | Peer template with remote AS and a neighbor inheriting that peer | Effective peer settings, update source and additional AF activation |
| [EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) | Peer group, source and member assignment | Transport reachability and inherited AF policy |
| [VyOS rolling](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) | Named peer group, remote AS and numbered member | Validate the resulting FRR configuration and membership after commit |

The [regressions](../tests/opennv/test_bgp_templates.py) exercise explicit
references, cross-platform refusal, duplicate names, missing parents and
cycles. Policy parents must appear before their children. The profile retains
up to eight inherited policy levels with one parent per level. Multi-parent
inheritance, per-neighbor session overrides and flattening are outside this
subset. Referenced route maps must be reviewed separately.

The [managed XE examples](../fixtures/research/iosxe_sdwan.json) include
one rejected global group limit and one AF-scoped reference to an external
group. Cisco's [qualified syntax](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)
permits a group token. The [managed IPv4 group limit](managed-bgp-limits.md)
round-trips as a reference. The group remains an unresolved dependency.
SONiC CONFIG_DB group syntax is outside this implementation. No template test proves policy behavior on a
running peer.

## EOS community attributes on a group

[Arista's BGP reference](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) documents `neighbor send-community` in router mode for peer addresses and group names. `neighbor activate` belongs to the selected address family. Rosetta keeps the group definition, membership and each explicit IPv4 or IPv6 activation separate. It does not expand inherited settings onto group members.

The [EOS inputs](../fixtures/research/eos.json) include the following distinctions.

* Absence means the input leaves transmission unspecified. The bare command requests all community types. An explicit list of standard, extended and large types remains a list even when it includes all three.
* Rosetta retains the supplied order. Incremental `add` or `remove`, link-bandwidth, and member overrides require more context and remain outside this subset.
* Explicit IPv4 activation may be affected by defaults. Confirm transport family compatibility before using a group with mixed member addresses. Verify the effective export policy and attributes received by another speaker.

[Tests](../tests/opennv/test_eos_bgp_communities.py) exercise each ordering of the supported selectors, missing definitions and incorrect scope. The [fixed campaign](../lab/eos/campaign/communities-v1.json) uses one owner per CLI case. Run `bash lab/eos/run.sh campaign-communities` on an isolated licensed guest. A configuration match alone gives no evidence about BGP UPDATE contents.

On cEOSarm 4.35.8M, [12 selected-line comparisons](../fixtures/captures/eos/community-selection/trial-1.json) matched, including the explicit three-type spelling and the bare spelling on separate neighbors. A group with an IPv4 member and a group with an IPv6 member each retained the corresponding family activation. An internal group retained its extended selector without an explicit activation in the candidate. These checks say nothing about inherited policy precedence or mixed-family peers.

### What the isolated eBGP peer received

On two fresh guests, the same [route policy](../fixtures/captures/eos/policy-standard/communities.cfg) admitted one documentation prefix and set MED 75 and standard community `64512:120` at the final permit. Only the neighbor selector changed. The [worker](../lab/eos/policy/peer_worker.py) checked every IPv4 announcement, including updates received while waiting for the inbound withdrawal.

| Peer selector | Accepted outbound prefix | Observed MED | Observed standard community |
|---|---|---:|---|
| [standard](../fixtures/captures/eos/policy-standard/exchange.json) | 198.51.100.0/25 | 75 | 64512:120 |
| [extended](../fixtures/captures/eos/policy-extended/exchange.json) | 198.51.100.0/25 | 75 | Absent |

The denied half of the /24 never arrived at the peer during either trial. Both local candidates remained selected. The extended-only control tested suppression of a standard tag. Neither trial originated large or extended communities, used peer groups or measured forwarding. [Repeat the comparison](../lab/eos/policy/README.md#standard-community-export) in an isolated environment. [Tests](../tests/opennv/test_eos_community_peer.py) verify the recorded controls, line scope and worker assembly.
