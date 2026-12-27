# Classic IOS management and OSPF repair

These [synthetic fragments](../fixtures/research/ios.json) use classic IOS command references. The [independent model examples](../fixtures/typed/ios.json) and [negative tests](../tests/opennv/test_classic_ios.py) run offline. Target the exact train, image feature set and hardware. The database has no local IOSv or physical readback for either feature.

## NETCONF over SSHv2

Cisco's [IOS 15S guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/15-s/cns-15-s-book/netconf-sshv2.html) describes the legacy service. An empty `system/config/ios-netconf` presence container represents `netconf ssh`. The separate SSH version leaf preserves explicit version selection. The service can reference a numbered standard IPv4 ACL. Optional limits follow activation in this profile.

| Setting | Modeled range |
|---|---|
| Numbered standard ACL | 1 through 99 |
| Lock time in seconds | 1 through 300 |
| Session limit | 4 through 16 |
| Message size limit | 1 through 2,147,483 |

Rosetta renders ACL definitions before enabling the service. A fragment may have external dependencies. `check-device` requires the ACL definition if referenced and explicit SSHv2. It always flags service access for review. Confirm host keys, VTY capacity, AAA, recovery access, actual capabilities and RPC authorization on the target. The examples include boundary values unsuitable for normal management. The legacy service and the autonomous IOS XE `netconf-yang` switch have separate models. Rosetta does not issue any RPCs.

## OSPF per-prefix loop-free alternates

The [process command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-a1.html) describes per-prefix repair and the remote MPLS-LDP tunnel option. Each `ospfv2-process/ios-lfa` has independent process-wide controls and a list of area overrides keyed by the numeric area ID. Decimal and dotted forms of an area share the same key. Area zero is explicit and distinct from a process-wide selection.

The [interface commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_ospf/command/iro-cr-book/m_ospf-i1.html) have separate roles. Candidate controls whether a port can serve as an alternate next hop. Protection controls repair of traffic using that port. Omitted roles remain unspecified. Explicit defaults may disappear from a running configuration.

For qualification, verify the computed alternate and its installation for representative protected and unprotected prefixes. For remote repairs validate targeted LDP, labels and endpoint reachability. Measure loss and recovery under link and node failures. A syntax round trip establishes none of these behaviors.
