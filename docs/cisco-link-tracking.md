# What happens when an Ethernet uplink fails?

A router can use several signals to decide whether to keep a route or remain the active gateway. Rosetta reads those settings, follows the references between them and writes the configuration back for the same operating system. To find out whether traffic actually changes paths, test the failure and recovery with a peer.

## Try one case offline

This IOS XE example keeps the primary route eligible while the Ethernet link and the IP SLA check are both up. The backup has an administrative distance of 230. The two timers belong to the SLA tracking object.

```text
interface GigabitEthernet1
 ip address 192.0.2.1 255.255.255.252
interface GigabitEthernet2
 ip address 198.51.100.1 255.255.255.252
track 11 interface GigabitEthernet1 line-protocol
ip sla 101
 icmp-echo 192.0.2.2 source-interface GigabitEthernet1
 frequency 10
 timeout 1000
ip sla schedule 101 life forever start-time now
track 31 ip sla 101 reachability
 delay up 10 down 5
track 91 list boolean and
 object 11
 object 31
ip route 203.0.113.0 255.255.255.0 192.0.2.2 track 91
ip route 203.0.113.0 255.255.255.0 198.51.100.2 230
```

Run from a [development checkout](project-guide.md#try-it-offline).

```sh
python -m tools.replay_snippets --case-id iosxe-links-sla-reachability
python -m tools.replay_snippets --feature ethernet-tracking
```

The second command checks 62 saved examples across [IOS](../fixtures/research/ios.json), [standalone IOS XE](../fixtures/research/iosxe.json) and [managed IOS XE](../fixtures/research/iosxe_sdwan.json). Each includes a source and an assumption. Look for IDs containing `-links-`. The examples are independent of the [Catalyst trial](../lab/c8000v/README.md#ethernet-link-tracking).

## What Rosetta checks

| Setting | What to look for |
| --- | --- |
| Ethernet carrier timer | Preserve seconds or milliseconds. On standalone XE an interface can have different up and down timers. Hardware support varies. |
| Tracked interface | Distinguish line protocol, IPv4 routing and IPv6 routing. The bare `carrier-delay` under a tracker waits on the interface timer. A tracker’s own `delay` controls when it notifies clients. |
| Groups | Keep AND, OR, inverted members, weights and percentages distinct. Reject repeated members and cycles. Flag missing members, missing thresholds, unspecified weights and an up threshold higher than all explicit weights combined. |
| IP SLA and route sources | On IOS and standalone XE, keep operation IDs separate from tracking IDs. An omitted mode stays unspecified. Preserve the exact IPv4 or IPv6 prefix, routing table and metric thresholds. A lower route metric is better. |
| Consumers | Follow nested groups used by static routes. Flag possible routing table mismatches. For XE VRRPv3, distinguish the implicit priority reduction, an explicit decrement and shutdown. |

The [Rosetta YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) stores these extensions in `system/config`, `cisco-carrier`, `active-probes` and the interface’s `gateway-group`. Profiles prevent a managed service or a platform-specific list from silently becoming another vendor’s command. Use [device checks](../opennv_rosetta/device_check.py) to see unresolved references and review warnings on partial files.

## Managed IOS XE

The 14 managed examples follow Cisco’s [VRRP interface tracking guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/vrrp-interface-tracking.html) and [qualified CLI reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=986). Check the release, controller preview and running configuration on an onboarded edge before use. Test VRRP in a service VPN with a physical uplink or a supported tunnel. The subinterface example deliberately triggers a review. An IP prefix cannot serve as a managed VRRP tracking object.

The [managed tracking model](https://github.com/YangModels/yang/blob/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/cedge/1721/Cisco-IOS-XE-track.yang) describes how a tracker responds to a carrier timer. Confirm the port's actual debounce and recovery behavior with a timed interruption and a traffic test.

Rosetta limits managed lists to 16 members. A single VRRP group can request an increase in transport preference. Check site policy and secure Internet gateway service status independently. A numeric track and a named SD-WAN endpoint tracker have separate meanings.

## Standalone IOS and IOS XE

Cisco documents [object tracking on IOS](https://www.cisco.com/en/US/docs/ios-xml/ios/ipapp/configuration/15-0s/iap-eot.html) and [IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iap-eot-xe.html), [track commands](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-t1.html), [carrier timers](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-cr-book/ir-c1.html), [notification delays](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp/command/iap-cr-book/iap-a1.html), [IPv6 route tracking](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-addressing/ip-addressing/m_iap-ipv6-route-track.html) and [VRRP actions](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipapp_fhrp/command/fhp-cr-book.pdf#page=130). Verify per-release limits, default values and interface support. The [tests](../tests/opennv/test_object_tracking.py) exercise omissions, missing references and conflicting settings.

## What the Catalyst returned

On [Catalyst 8000V 17.18.5](../fixtures/captures/iosxe/c8000v-links/trial-1/provenance.json) one standalone router tried [42 settings](../fixtures/captures/iosxe/c8000v-links/trial-1/candidate.cfg) in one boot. The two Ethernet port headers already existed. We excluded them from the totals.

| Result | Settings | What we saw |
| --- | ---: | --- |
| Present twice | 33 | Both addresses, the 250 ms carrier timer, interface trackers, Boolean logic, an inverted member, nested checks and both static routes were among the matches. |
| Rejected | 2 | GigabitEthernet2 rejected `carrier-delay up 5` and `carrier-delay down msec 50`. |
| Absent from both filtered reads | 3 | The third weight and both threshold commands were accepted at entry. Their exact spellings were missing on readback. |
| Present only once | 4 | The percentage list and the list referencing object 1000 each lost both member matches on the second read. |

The [per-command record](../fixtures/captures/iosxe/c8000v-links/trial-1/projection.txt) distinguishes rejection from a missing match. Filtering can miss a different spelling. The [stable lines](../fixtures/captures/iosxe/c8000v-links/trial-1/readback.cfg) show three incomplete groups, including two empty lists. Rosetta rejects this as a complete configuration. The [separate subset](../fixtures/captures/iosxe/c8000v-links/trial-1/complete-subset.cfg) leaves out all three groups so the remaining settings can be checked offline. Neither file should be deployed.

Repeat the [offline comparison](../tests/opennv/test_c8000v_links_observations.py) with `python -m pytest -q tests/opennv/test_c8000v_links_observations.py`. A live follow-up should isolate the three groups and compare the running configuration with each object's operational status. This run did not change link state, elect a gateway, test a controller or measure traffic.

## Check a real network

Use an isolated pair of routers and a copy of the relevant configuration. Record each member’s state, the active route, the elected gateway and traffic loss before failure, after each uplink fails and after recovery. Repeat with the probe target unreachable while Ethernet stays up. [Contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the release, device type and expected result. Keep private configurations, topology identifiers and console logs out of the repository.
