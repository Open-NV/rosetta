# OpenNV Rosetta project guide

[Quick start and supported systems](../README.md) · [Plan a lab](#build-a-lab-plan) · [Feature guides](#coverage) · [Offline examples](#try-it-offline) · [API behavior](#what-the-api-guarantees)

This guide collects configuration details, test evidence and developer instructions for the [OpenNV fork](../README.md) of [NTC Rosetta](NTC-README.md).

## Start here

- [Start with everyday network changes](../inventory/common.md). The [eight combined configurations](../fixtures/common/README.md) and [per-port notification examples](interface-logging.md) are the first checks for a change.
- [Check BGP policies in separate routing tables](nxos-bgp-vrf.md) and [check which address NAT overload uses](nat44.md#check-the-address-used-for-overload).
- [Compare features and lab requirements](../inventory/README.md). Choose [IOS](../inventory/platforms/ios.md), [autonomous IOS XE](../inventory/platforms/iosxe.md), [managed IOS XE](../inventory/platforms/iosxe_sdwan.md), [NX-OS](../inventory/platforms/nxos.md), [IOS XR](../inventory/platforms/iosxr.md), [EOS](../inventory/platforms/eos.md), [SONiC](../inventory/platforms/sonic.md) or [VyOS](../inventory/platforms/vyos.md).
- [Check the evidence](../inventory/qualification.md) for the specific feature and release. Run `make explorer` and open `inventory/explorer.html` locally to filter the matrix. The [research notes](../inventory/research-notes.psv) explain open questions. The [untyped review register](../inventory/untyped-review.csv) ties the next check to the original configuration and its hash. A virtual test plan alone makes no claim of device acceptance.
- [Install and run the offline tests](#try-it-offline). Try the [partner WAN configurations](../fixtures/devices/wan-tracking/README.md) to see how the model separates identical prefixes in two VRFs.
- [Test a feature across operating systems](snippet-replay.md), [replay stored results](recorded-readbacks.md) or [run parallel lab batches](../lab/README.md#parallel-lab-batches). The [VyOS BGP warning](vyos-bgp-redistribution.md#what-the-rolling-iso-retained) illustrates why successful readback and deployment readiness are separate checks.

Use the [image inventory](../lab/images.json) to identify the required OS or service. The [local file check](../lab/README.md#identify-a-local-image) compares a downloaded artifact with a saved trial without booting it.

## Build a lab plan

From the checkout, select all eight profiles or name just the ones in a change.
The following commands require only Python and never start a guest.

```sh
python3 -I tools/lab_plan.py --ethernet-wan > ethernet-wan.json
python3 -I tools/lab_plan.py --platform iosxe --platform iosxe_sdwan \
  --feature 'RIP and RIPng' --feature 'MACsec forwarding' > handoff.json
```

The [plan generator](../tools/lab_plan.py) joins each selected feature with its
lab requirement, open checks, configuration IDs and image-specific evidence.
It preserves rejections alongside successful observations. Use exact feature
names from the [matrix](../inventory/matrix.csv). Repeat `--feature` to extend
the Ethernet plan or build a custom list.

The Ethernet selection covers port identity, routed handoffs, VLAN tagging,
LACP, IPv4, static routes, active probes, RIP and MACsec. It keeps policy
readback separate from testing encrypted frames. A successfully generated
plan can contain unresolved features and failed tests. It grants no deployment
approval.

### Prepare a field test register

Export a blank CSV for hardware and controller tests from the same checkout.

```sh
python3 -m tools.field_checks field-checks.csv
python3 -m tools.field_checks macsec-ports.csv --platform iosxe --feature 'MACsec forwarding'
```

The [exporter](../tools/field_checks.py) checks fixture identities and input
hashes before creating a new file. Each row includes the source, assumptions,
verification steps and offline review status. Use the fixture path and ID
to find the exact configuration. Record the tested release, SKU, result,
sanitized evidence reference, rollback check and date only after testing.
Keep completed registers and private lab details outside the public checkout.

[Check a private register](field-results.md) with the same filters after a lab
run or fixture update. The checker flags stale inputs, missing cases, unsuccessful
tests and unverified rollbacks. It leaves the public inventory unchanged.

## Ethernet scope

Rosetta targets [Ethernet LAN and WAN handoffs](ethernet-wan.md), including routed ports, tags, bundles and services carried over Ethernet. A virtual port can exercise configuration and selected software behavior. Confirm physical media, MTU, link failure and forwarding on the intended platform. Management console settings are separate from network connectivity. Imported standards and raw vendor schema extracts keep their original definitions for reference.

## Coverage

- [Ethernet RIP export trials](rip.md#active-static-export-across-an-ethernet-handoff) check allowed and excluded routes, policy changes and metric-16 withdrawals on cEOS and VyOS.
- [IOS XE Ethernet service instances](ios-ethernet-services.md#autonomous-ios-xe-handoffs) keep port and service policies separate. Check [policing defaults](qos.md#autonomous-ios-xe-ethernet-service-policies) on the target.
- [EOS MACsec frame transit](eos-l2-forwarding.md) covers Ethernet port and subinterface profiles. Verify TCAM resources and packet handling separately from MACsec endpoint security.

- [Ethernet port modes](ethernet-port-modes.md) connects the EOS speed choices and Nexus FEC modes to physical verification steps.
- [EOS management transport tests](eos-management-transports.md) distinguish stored settings from status reported by the server.
- [VyOS flow exports and banners](../lab/vyos/observability/README.md) and [SONiC advertised MTU](sonic-icmp.md) include isolated readback tests.
- [Managed C8000V upgrade planning](managed-upgrade.md) checks an offline plan against a limited set of workflow rules.

[Compare BGP large-community policies](bgp-large-communities.md) across the eight profiles. The [five export examples](../fixtures/devices/large-communities/README.md) use the same prefix, two large communities and a final deny. The [three cEOS peer tests](bgp-large-communities.md#observed-exports-on-ceosarm-4358m) exercised replacement, addition and suppression on a separately originated route.

[IPv6 PREF64 advertisements](pref64.md) cover EOS, Catalyst hardware examples and VyOS. The [managed IOS XE BFD examples](sdwan-bfd.md) distinguish transport liveness, ordinary and enhanced application measurements and SLA recovery.

[Compare BGP export metrics on all eight profiles](route-metrics.md). The [device examples](../fixtures/devices/route-metrics/README.md) include route filters, direction, named dependencies and drift checks. The SONiC example is an unfiltered CONFIG_DB test for an isolated lab. A [cEOS peer received MED 75](route-metrics.md#eos-syntax-and-peer-observation) after outbound continuation. Both ambiguous signed inputs remain visible beside the five matching forms.

[VyOS static BFD](bfd.md#vyos-route-clients-and-floating-paths) withdrew two primary routes on peer silence. During withdrawal, all 16 probes to the destination with a backup returned through the alternate gateway. Both primary paths recovered. A separate [dual-stack configuration trial](../fixtures/captures/vyos/staticpaths/) retained all 31 settings, including a VRF lookup through the default table.

[Static route failover on EOS](bfd.md#eos-static-neighbors-and-route-tracking) compares a manually declared BFD peer with explicit route tracking. In the cEOSarm lab, the session alone left both routes forwarding after expiry. Adding `track bfd` to the primary routes withdrew the single-path destination and moved the other prefix to the backup. The [replay tests](../tests/opennv/test_eos_bfd_replay.py) retain both outcomes.

[Autonomous IOS XE route tracking](tracked-static-routes.md#catalyst-8000v-readback) matched all 13 lines on Catalyst 8000V. The probe was unscheduled. [Paired partner inputs](../fixtures/devices/wan-tracking/README.md) exercise the separate offline models for VRFs and managed XE.

For [Supermicro Enterprise Advanced SONiC](sonic-supermicro.md), the inventory includes 32 IGMP snooping command sets with independent YANG expectations. The vendor parser preserves VLAN scope, explicit resets, multicast groups and timer units. These examples have offline coverage only.

The [SONiC fabric trials](sonic-fabric-variants.md) preserved all 30 CONFIG_DB inputs, including priority maps, empty masks, scheduler bindings and VXLAN tunnel selection. The [Nexus QoS profiles](nxos-queue-classes.md) cover queue classification, network policy, PFC and system attachments. Physical pause, buffer capacity and ASIC scheduling remain open.

The [SONiC Ethernet and eBGP trials](sonic-ethernet-variants.md) cover 22 CONFIG_DB inputs, from priority-tagged VLAN membership to dual-stack addressing. The [VyOS bridge lab](../lab/vyos/bridgevlans/README.md) checks tagged and untagged members and gateway addresses. The [cEOS lab](eos-access-edge.md) tests neighbor discovery timers, a GRE tunnel and SNMP metadata.

The [capture plans](capture-plan.md) retain Ethernet filters and setup parameters without starting a capture. The [session and checkpoint examples](change-marker.md) preserve change boundaries. [VyOS queue policies](vyos-qos-variants.md) include CAKE, Fair Queue and Priority Queue variations.

For startup and system settings, see [Cisco provisioning](cisco-provisioning.md), [application hosting](cisco-app-hosting.md), [IOS XR and EOS event registration](event-registration.md) and [EOS NFS targets](eos-file-systems.md). The [EOS IS-IS lab](nexus-isis.md) covers separate IPv4 and IPv6 costs on Ethernet. [XR segment identifiers](xr-sid.md) require release and allocation checks. [EOS MACsec templates](eos-macsec-templates.md) are for offline review only. [Tagged MACsec frame transit](eos-l2-forwarding.md) has separate TCAM and forwarding checks.

For subscriber and security settings, see [FlexVPN pools](flexvpn.md), [XR DHCP snooping](xr-snoop.md), [NCS 540 IKEv2 policies](xr-ike.md), [VyOS IPoE](vyos-ipoe.md), [VyOS proxy and IKEv2](vyos-edge-services.md), [IOS and IOS XE protocol discovery](nbar.md) and [IOS XE threat inspection](utd-policy.md). [Nexus 7000 traffic engineering](nx-te.md), [EOS VPN multicast and EVPN interconnect](eos-interconnect.md) and [EOS package repositories and guest declarations](eos-packages.md) have separate platform requirements.

Review [tracked static routes on IOS and IOS XE](tracked-static-routes.md), [managed reverse-path validation limits](managed-urpf.md), [VyOS BGP redistribution](vyos-bgp-redistribution.md), [BGP timers and graceful restart](bgp-process.md), [IS-IS paths and Ethernet adjacency](nexus-isis.md) and [VRRP tracking behavior](eos-tracking.md) for platform-specific examples and lab limits.

[Deployment qualification gaps](../inventory/qualification.md) shows missing examples, native-only cases, typed coverage, actual readbacks and negative evidence separately.

- [Replay 23 incomplete examples](fragment-context.md) across eight profiles with the referenced settings supplied.
- [Configuration variations by platform](../inventory/case-review.md) separates stable round trips, unresolved references, manual reviews and examples requiring a separate parser. [Filter the individual results](../inventory/case-review.csv) by platform, feature or case ID.
- [Compare the stored lab inputs and readbacks](recorded-readbacks.md) and review [known differences](../inventory/readback-exceptions.psv) or [cEOS trial outcomes](../inventory/eos-campaigns.psv).
- [Feature inventory and lab requirements](../inventory/README.md) compares IOS, autonomous IOS XE, managed Catalyst SD-WAN IOS XE, Nexus NX-OS, IOS XR, Arista EOS, community SONiC and VyOS.
- [IOS XR subscriber templates](xr-ipoe.md), [ASR 9000 slice administration](xr-slice.md), [Nexus GENEVE hardware setting](nxos-geneve.md), [Nexus 7000 OTV](nxos-otv.md) and [LISP ingress roles](lisp-itr.md) spell out hardware dependencies and traffic risks.
- [Autonomous IOS XE OTV](iosxe-otv.md) includes two-site and redundant-server checks. [Nexus fabric extenders](nxos-fex.md) covers parent-specific activation and physical qualification.
- [WireGuard and OpenVPN](vyos-vpn-templates.md) covers VyOS Ethernet underlays, peer checks and external credentials. [NTP over PTP](../lab/vyos/ntpptp/) keeps encapsulated time service separate from native PTP.
- [VyOS Ethernet offload](vyos-offload.md) compares committed settings with the driver's effective flags. [Ethernet supplicant references](vyos-ethernet-eapol.md) covers certificate and trust-chain dependencies.
- [Ethernet tunnels](ethernet-overlays.md) include Geneve and GRETAP packet checks with a negative control. [DMVPN and NHRP](nhrp.md) covers Ethernet hub and spoke examples.
- [FlowSpec and BGP monitoring](flowspec.md) and [IS-IS on NX-OS and EOS](nexus-isis.md) distinguish native configuration from observed behavior.
- [Translate IPv4 VRRP](openconfig-vrrp.md) across eight profiles. [Virtual gateway testing](virtual-gateways.md) includes two Arista routers, a shared client and separate single-router checks on EOS and VyOS.
- [Campus switching](campus-switching.md), [IOS XR gateway and relay profiles](xr-gateways.md) and [managed XE LAN IP services](managed-gateways.md) document the supported command forms and remaining checks.
- [Managed IOS XE LAN switching](managed-lan-switching.md) covers Ethernet bundles, VLANs, trunks, SVIs and spanning-tree controls on supported cEdge modules.
- [cEOS Ethernet and routing trials](../lab/eos/campaign/README.md#ethernet-and-routing) cover port settings, LACP, OSPFv3 area notation, BGP and system logging.
- [EOS management services](eos-management-services.md) covers SSH limits, service ACLs and HTTP Commands API scope.
- [Ethernet queue controls](ios-queues.md) cover IOS and both XE profiles, with separate guides for [NX-OS and EOS](dc-queues.md) and [IOS XR and VyOS](edge-queues.md). Compare [SONiC buffer readbacks](../lab/sonic/README.md).
- [SONiC password policy](sonic-passwh.md) models global complexity and expiration fields without user credentials.
- [SONiC management](sonic-management.md) and [switching](sonic-switching.md) cover CONFIG_DB management services, STP, MCLAG, FDB synchronization and fine-grained ECMP.
- [VyOS management routing](vyos-management.md) covers SSH binding, dual-stack VRF routes, forwarding and IPv6 discovery settings.
- [Fleet comparison](fleet.md) checks pairs of complete configurations serially and reports drift and missing coverage.
- [Standalone IOS XE security test](iosxe-security.md) checks firewall direction, drop logging and VPN profile dependencies on one isolated router.
- [Standalone IOS XE routing over Ethernet](iosxe-transport.md) checks how the router keeps VPN routes, monitoring settings and topology export separate.
- [Autonomous IOS XE Ethernet handoff](iosxe-handoff.md) combines 54 settings, including first-hop redundancy, multicast, OSPF, policy routing and multipoint GRE. The regression tests change 45 values and remove each setting in turn.
- [IOS XE Ethernet over GRE](iosxe-eogre.md) covers 16 independent autonomous tunnel examples with explicit transport, source, key and VLAN.
- [EOS role and login tests](eos-roles.md) compare ordered rules, console and default lists and an [NFS diagnostic](eos-file-systems.md) across two fresh guests.
- [VyOS monitoring procedures](vyos-monitor-traffic.md) model foreground and file output independently of persistent configuration.
- [EOS named session tests](../lab/eos/transactions/README.md) show when a stale commit can remove a later edit to another port. Review the [offline session marker](change-marker.md) separately.
- [Configuration history, notifications and file services](configuration-services.md) covers local Cisco archives, syslog applets, SCP settings and selected TFTP controls.
- [NETCONF and management APIs](netconf.md) distinguish service configuration, transport bindings and accounting policies.
- [Standalone IOS XE management checks](iosxe-management.md) show which settings the virtual router kept, which commands it rejected and why packet capture remains unconfirmed.
- [Telemetry and gNMI](telemetry.md) covers subscription and service settings across autonomous IOS XE, IOS XR, NX-OS and EOS. See the [Arista change and rollback test](telemetry.md#what-the-switch-reported) for live client results.
- [IPv6 first-hop security](ipv6-first-hop-security.md) covers Cisco RA Guard, IOS XR advertisement filtering and EOS IPv6 address locking on Ethernet ports.
- [Managed Ethernet L2VPN](sdwan-coverage.md#ethernet-l2vpn) covers point-to-point and multipoint services, tagged bridge membership and packet handling.
- [Manager Cyber Vision](cybervision.md) checks documented SD-WAN Ethernet monitoring profiles and device-specific variables.
- [Traffic mirroring](mirroring.md) covers selected SPAN, ERSPAN and VyOS port bindings. [TLS and trust profiles](trust-profiles.md) cover declarative settings and certificate review checks.
- [Traffic engineering for IOS and autonomous IOS XE](ios-te.md) and [IOS XR](xr-te.md) covers selected RSVP-TE paths, reservation settings and OSPF repairs.
- Segment routing examples for [EOS](eos-segment.md), [NX-OS](nxos-segment.md), [IOS XR](xr-segment.md) and [VyOS](vyos-segment.md) distinguish supported configuration from connected forwarding tests.
- [BGP Link-State](cisco-link-state.md) covers topology distribution and peer activation. The [SONiC packaged FRR probe](../lab/sonic/segment/) checks experimental IS-IS SR-MPLS syntax separately.
- [OSPFv2 area and timer settings](ospfv2-convergence.md) cover ABR controls, managed startup metrics, interface overrides and XR scheduling.
- [Route redistribution](redistribution.md) covers selected OSPF, IS-IS and RIP export policies and [SONiC exports into BGP](sonic-redistribution.md).
- [RPKI cache clients](rpki.md) cover endpoint settings and dependencies for five profiles.
- [SONiC chassis](sonic-chassis.md) covers internal thermal polling, module settings and distributed Ethernet system ports.
- [SONiC DHCP tables](sonic-dhcp.md) distinguish relay targets from server scopes. [Pool checks](sonic-dhcp.md#how-rosetta-checks-allocation) flag unusable assignments and conflicting rules.
- [DNS forwarding and proxy controls](dns.md) distinguish resolver clients, local mappings and exposed services.
- [Cisco DHCP servers](cisco-dhcp.md) and [EOS and VyOS address pools](dhcp-scopes.md) keep server settings separate from relay behavior.
- [VPN route target check](vpn-pair.md) compares explicit export and import directions, including one-way partner agreements. [VyOS VPN policy](vyos-vpn.md) covers its VRF-specific settings.
- [Ethernet pair checks](ethernet-controls.md#compare-two-handoff-configurations) compare the configured rate, duplex, negotiation, FEC and pause directions at opposite ends.
- [RIPv2 lab results](../lab/eos/rip/README.md#observed-filter-behavior-on-ceosarm-lab-4358m) flag a cEOS interface-filter mismatch. The [VyOS passive port trial](../lab/vyos/rip_guard/) checked local imports before and after adding explicit filters.
- [Partner route checks](ethernet-wan.md#checking-an-extranet-agreement) compare both sides of a RIPv2 extranet against an independent exchange agreement. Examples cover [IOS with autonomous XE](../fixtures/devices/extranet/), [IOS with IOS XR](examples/extranet-xr/), [two Nexus switches](examples/extranet-nxos/), [IOS with EOS](examples/extranet-eos/) and autonomous XE with VyOS on [untagged](examples/extranet-vyos/) or [single-tagged Ethernet](examples/extranet-vyos-tagged/).
- [Managed XE application visibility](sdwan-coverage.md) covers Cloud OnRamp telemetry and documented limits.
- [SONiC distribution scope](sonic-coverage.md) distinguishes community CONFIG_DB from vendor MAC ACLs and [Dell, Micas and AsterNOS CLI profiles](sonic-distribution.md). The [SONiC application startup tests](sonic-feature.md) compare database storage with the image’s installed YANG model.
- [Cisco TrustSec](trustsec-adapter.md) covers manual Ethernet security group tags and selected monitoring settings.
- [Private VLANs](private-vlan.md) cover selected Cisco and EOS domain and port configurations. [Protected ports](port-isolation.md) cover local isolation and unknown-destination flooding. [IOS XR E-Tree](xr-etree.md) covers local bridge and remote leaf isolation.
- [Priority flow control](pfc.md) and [SNMP notifications](snmp-notifications.md) cover selected physical Ethernet and chassis settings.
- [Ethernet breakout](ethernet-breakout.md) maps selected Catalyst, Nexus, IOS XR, managed XE and Arista port settings, including both directions of classic Catalyst adapter conversion.
- [IOS XR satellite ports](xr-satellite.md) covers ASR 9000 host associations and the 8011 MACsec restriction.
- [Instant Access](ios-instant-access.md) covers Catalyst VSS parent associations and static Ethernet members.
- [Autonomous IOS XE interconnect](iosxe-dci.md) separates ordinary VPN route targets from EVPN stitching targets on ASR1000.
- [IOS XR Linux traffic protection](xr-linux-protection.md) limits access to hosted applications.
- [Ethernet port power](poe.md) and [PTP and SyncE](ethernet-timing.md) cover offline settings and the measurements that require physical ports.
- [Hardware and controller qualification cases](../inventory/hardware.md) give platform dependencies, documentation, candidate configurations and outstanding checks.
- [Release-specific model index](../inventory/schema/README.md) records source links, configuration branches, path counts and unresolved schema diagnostics. Classic IOS uses platform documentation.
- [Source audit](source-audit.md) lists the documentation behind each research and hardware fixture.
- [Configuration variations](fixture-variants.md) replay different line endings, indentation, quoting and CONFIG_DB object order against stored expectations.
- [Offline fixture coverage](../inventory/coverage.md) lists typed vectors and individual documentation examples, including cases that still require a translator.
- [Features with separate configuration or operational interfaces](non-native-coverage.md) explains open questions about diagnostics, host files and product-specific features.
- [Operational command examples](../inventory/operations.md) separate diagnostics and capture commands from configuration input.
- [Combined device configurations](../fixtures/devices/) test interactions across system, interface, routing and policy settings on all eight profiles.
- [Access lists and packet filters](access-lists.md) describes same-platform policy parsing and interface bindings.
- [SONiC PFC watchdog](sonic-pfc-watchdog.md) covers mitigation actions, polling, timer boundaries and nine virtual switch readbacks.
- [SONiC buffer pools and WRED](sonic-buffers.md) checks profile, queue and priority group references and ranges.
- [SONiC counter polling](sonic-flex.md) covers polling intervals, enable and delay settings, bulk reads and 30 database comparisons.
- [SONiC port access control](sonic-pac.md) covers CLI replay, two CONFIG_DB encodings and MAC move guard.
- [Ethernet MAC ACLs](mac-acl.md) covers ordered rules and ingress bindings, including IOS XR Ethernet services.
- [802.1X and MAB](dot1x.md) covers Catalyst wired AAA, phone VLANs, authentication failures and recovery, method order and priority, host modes, timers, six cEOS configuration readbacks and Cisco 8000 IOS XR standalone MAB.
- [IOS and XE pseudowires](cisco-l2vpn.md), [Ethernet service instances](ios-ethernet-services.md) and [NX-OS L2VPN](nxos-l2vpn.md) cover profile-specific attachments and bridge membership.
- [EOS pseudowires and BGP VPLS](eos-ethernet-services.md) include [guest readbacks and QinQ frame tests](../lab/eos/qinq/README.md).
- [QinQ switchports](qinq-switchports.md) and [VyOS stacked Ethernet](vyos-qinq.md) describe tag selection and [a dual-stack forwarding test](../lab/vyos/qinq/README.md).
- [IOS XR Ethernet interfaces](xr-ethernet-interfaces.md) documents bridge virtual interfaces, full-port attachments, bundle LACP controls and static forwarding entries.
- [VyOS traffic policies](vyos-qos.md) covers CAKE, Fair Queue, Priority Queue and ingress policing on Ethernet ports.
- [SONiC CRM](sonic-crm.md) and [MCLAG](sonic-mclag.md) cover threshold units, aggregation dependencies and [checks across two peers](sonic-mclag.md#compare-two-switches).
- [IOS XR Ethernet services](xr-ethernet-services.md) covers EFPs, symmetric tag removal, bridge domains, attachment security, spanning-tree regions and Ethernet pseudowires.
- [VyOS bridges and anycast](vyos-bridge.md) covers VLAN membership, port guards, spanning tree and pseudo-Ethernet gateways.
- [VyOS bridge filters](vyos-bridge-filter.md) and [SONiC MAC matches](sonic-mac.md) cover platform-specific filtering.
- [Port security](port-security.md) covers limits, learning and violation actions. [VyOS interface controls](vyos-ethernet-protection-limits.md) have different scopes.
- [Cisco Embedded Packet Capture](cisco-ethernet-capture.md) includes offline classic IOS and autonomous XE procedure models and cleanup checks.
- [Policy-based routing](pbr-policy.md) covers Cisco route maps, EOS and XR policies and VyOS table selection.
- [Global routing commands](global-routing.md) distinguish device-wide settings from routed Ethernet interfaces and Linux host controls.
- [ICMP controls](icmp.md) cover global rate limits and selected Ethernet interface settings for redirects and unreachable messages.
- [Ethernet OAM](ethernet-oam.md) covers link discovery, CFM and EOS link fault signaling.
- [NetFlow and IPFIX](flow-export.md) describes source-specific exporters and managed traffic visibility.
- [sFlow](sflow.md) covers collectors, sampling and export settings on six profiles.
- [Cisco REP](cisco-rep.md) compares segment membership, timers and administrative VLANs across two Ethernet ports. Ring failover needs physical testing.
- [Ethernet controls](ethernet-controls.md) covers speed, duplex, negotiation, pause, FEC, optical monitoring and link detection.
- [Storm control](storm-control.md) covers interface rates and bridge attachments.
- [Reverse-path validation](urpf.md) covers exception ACLs, the [dual-stack VyOS receiver results](../fixtures/captures/vyos/urpf/trial.json) and [AsterNOS distribution commands](sonic-asternos-urpf.md).
- [SONiC proxy and gratuitous ARP](sonic-proxy-arp.md) covers routed port and SVI settings. The [SM-X local SPAN profiles](../fixtures/supplements/iosxe-smx-span.json) preserve implicit and explicit source directions and destination encapsulation.
- [VyOS MAC learning](vyos-mac-learning.md) separates bridge timers from global VPP capacity. The [SONiC VLAN stacking examples](../fixtures/proposals/sonic/vlan-stacking/README.md) are proposal-only rejection tests.
- [Service VPN integration example](../fixtures/devices/managed/README.md) combines [route targets](iosxe-sdwan-l3vpn.md), [multicast](sdwan-multicast.md) and [prefix translation](managed-iosxe-nat.md) on a synthetic managed Ethernet edge.
- [Service VPN BGP redistribution](managed-bgp-service.md), [static route tracking](managed-tracker-variants.md) and [DHCPv6 server pools](dhcpv6.md) describe the managed IOS XE constraints and unresolved references.
- [IOS XE SD-Routing TLS proxy](xe-sd-routing-scope.md) checks enrollment settings, the signing trustpoint and failure actions on Manager-enrolled autonomous routers.
- [AsterNOS Routing & Gateway RIP](sonic-asternos-rip.md) covers a distribution CLI on Ethernet. Verify the product and release separately from community SONiC and its packaged FRR daemons.
- [Managed C-NIM DHCP snooping](managed-cnim-snooping.md) keeps switch module examples separate from Manager qualification and hardware testing.
- [Managed C-NIM storm control](managed-cnim-storm-control.md) has a separate candidate parser, YANG module and offline rejection cases. Manager eligibility and physical thresholds remain open.
- [Managed IOS XE applicability](managed-applicability.md) identifies seven release-specific controller and hardware test plans.
- [MPLS and LDP](mpls.md) covers forwarding commands, discovery, targeted neighbors and label distribution settings.
- [EOS banner editing](eos-banners.md), [link triggers](event-registration.md) and [package repository syntax](eos-packages.md) include isolated readbacks and diagnostics.
- [VyOS Ethernet QoS](../lab/vyos/qos/README.md) covers MAC and DSCP matches, CAKE and fair queues with guest readbacks.
- [Active probes](active-probes.md) and [EOS tracking](eos-tracking.md) distinguish a declaration from an operating probe or client.
- [Ethernet link notifications](interface-logging.md), [Nexus resolver fallback and syslog](nexus-mgmt-vrf.md) and [XR RSVP bandwidth](xr-rsvp.md) document the release assumptions behind the examples.
- [Static MAC entries](static-fdb.md) cover unicast forwarding, discard and multicast output sets. The [cEOS Ethernet tests](../lab/eos/fdb/README.md) show additive changes and two mapped group exceptions. [MAC aging](mac-aging.md) covers explicit global, VLAN and routed timers.
- [DHCPv6 relay and server pools](dhcpv6.md) covers all eight relay profiles, selected Cisco server bindings, and [EOS global and subnet DNS readbacks](../lab/eos/campaign-dhcpv6.md).
- [IPv6 eBGP on EOS](../lab/eos/ipv6/README.md) checks permitted and denied prefixes in both directions and explicit withdrawals. [VyOS BGP policy](vyos-bgp-policy.md) covers family-specific filters and session settings.
- The [VyOS forwarding test](../lab/vyos/forwarding/README.md) checks UDP filtering, established replies and DSCP rewriting over two isolated Ethernet segments.
- [DHCP snooping and ARP inspection](l2-protection.md) covers VLAN scope and trusted uplinks. See [static client protection](static-source-protection.md) for bindings, ARP filters, guarded trunks and cEOS readbacks.
- [IOS XE global SRv6 locators](iosxe-srv6.md) and [NAT mode, port blocks and logging](ios-cgn.md) identify settings that require platform and forwarding checks.
- [Managed BGP group limits](managed-bgp-limits.md) keeps limits on an existing group separate from peer membership and inheritance.
- [IPv4 BGP neighbor policy](bgp-session-policy.md) covers conditional defaults, inbound update retention and TTL security.
- [BGP path selection](bgp-paths.md) covers MED, weight, multipath limits and Add-Path controls.
- [BGP templates](bgp-templates.md) covers peer groups, inherited sessions and address-family policy references.
- [BGP neighbor controls](bgp-controls.md) cover route reflection and policy bindings. [Prefix limits](bgp-prefix-limits.md) compare overflow actions, warning units, restart timers and outbound limits across eight profiles.
- [Multicast](multicast.md) describes PIM, RP selection, membership, snooping, MSDP and selected multicast VPN configuration.
- [RIP and RIPng](rip.md) covers process state, timers, partner filters, external authentication references, metrics and default export.
- [Recovery settings](recovery.md) covers VyOS history, unconfirmed commits and watchdogs alongside switch hardware cases.
- [EOS MLAG and NX-OS vPC pairs](ethernet-pairs.md) explains the offline `check-pair` command and the two-sided Ethernet cases.
- [Cisco BPDU Guard](ios-bpdu-guard.md) covers explicit physical access and trunk overrides on IOS and autonomous XE.
- [EOS spanning tree](eos-spanning-tree.md) covers MST priorities, port types and BPDU Guard.
- [Aggregation across eight profiles](aggregation-labs.md) explains the generated configurations, changed readbacks and field checks for Ethernet bundles.
- [Ethernet LACP](lacp.md) covers Catalyst, Nexus and EOS controls and a [two-member failover trial](../lab/eos/lacp/README.md) with a Linux bond.
- [VyOS LACP trial](../lab/vyos/lacp/README.md) covers a two-member bond and a Linux peer on private virtual links.
- [IOS XR Ethernet bundles](xr-bundles.md) and [VyOS bonding](vyos-bonds.md) cover member links and thresholds.
- [NX-OS management routes](nxos-vrf-routes.md) covers IPv4 next hops inside the management VRF.
- [Hardware profiles and capacity alerts](resource-controls.md) cover SDM, egress TCAM budgets, XR classifier keys, routing scale, EOS slice alerts, QFP loads and VyOS connection limits.
- [EOS switch hardware](eos-chassis.md) covers redundancy and CPU mirroring.
- [SONiC mirror sessions](sonic-mirror.md) describes the supported CONFIG_DB fields and outstanding hardware checks.
- [QoS](qos.md) covers classification, policy actions, trust, shaping and attachments.
- [Console and management lines](console.md) covers serial settings, timeouts, access controls and offline review.
- [BFD](bfd.md) distinguishes timer settings, protocol bindings and explicit peers.
- [IS-IS](isis.md) covers NETs, native levels, interface membership and metrics across six profiles.
- [EIGRP profiles](eigrp.md) cover Cisco process, family, VRF, interface and topology forms.
- [OSPFv3 for IPv6](ospfv3.md) covers process and interface syntax on seven profiles, including timer overrides, DR priority and IOS XR inheritance.
- [IPv6 neighbor discovery](neighbor-discovery.md) covers router lifetimes, advertisement intervals, IOS XR replies, flags and timer units.
- [GRE and NVGRE](gre-tunnels.md) cover native encapsulation, outer endpoints, identifiers and VLAN mappings.
- [Routing policy](routing-policy.md) describes prefix lists, [route-map continuation](routing-policy.md#route-map-continuation), XR prefix sets and managed policy objects.
- [Voice and SIP](voice.md) covers dial peers, ranked codec classes and profile-specific SIP targets.
- [Classic IOS NETCONF and OSPF repair](classic-ios.md) covers legacy SSHv2 access, area overrides, remote LFA and independent interface roles.
- [Management services](management.md) covers DNS, time, banners, SNMP metadata, syslog and LLDP.
- [Offline scale checks](scale.md) generate larger configurations and check each rendered statement.
- [Local authorization](local-access.md) covers offline privilege, role, task and operator-group fragments.
- [SNMP views](snmp-views.md) preserve numeric and symbolic subtree rules on IOS, autonomous and managed IOS XE, and EOS. [Eight cEOS phases](snmp-views.md#what-the-isolated-eos-guest-returned) cover action spelling, exclusions and cleanup. Review effective access separately.
- [AAA method lists](aaa-method-lists.md#privilege-levels-and-accounting) distinguish all 16 Cisco privilege levels and preserve group order. [Two Catalyst 8000V captures](aaa-method-lists.md#autonomous-catalyst-8000v-observations) expose differences in command accounting with RADIUS and disabled command accounting.
- [Managed DHCP smart relay](managed-smart-relay.md) verifies primary and secondary addresses on service VPN helper interfaces. [Managed firewall HA](redundancy.md#managed-ios-xe-firewall-ha) records parent-only configurations and flags missing groups.
- [IOS XR firmware and chassis settings](xr-hardware.md) covers automatic firmware upgrades, line card restarts, processor power profiles and power limits.
- [Boot and provisioning settings](boot-settings.md) covers local Cisco and EOS image selectors, console rates and Cisco 8000 Bootz configuration.
- [AAA server configuration](aaa-servers.md) covers RADIUS and TACACS+ endpoint identity, ordered groups, managed XE private members and VyOS commit checks. See the [isolated readbacks](aaa-servers.md#reproduce-the-observations).
- [VyOS NAT64 and CGNAT](vyos-nat64-cgnat.md) cover translation pools and subscriber capacity. [VyOS base firewall filters](vyos-firewall-base.md) cover IPv4 and IPv6 input and forwarding rules.
- [Physical timing and IOS XR tag propagation](timing-and-trustsec.md) cover managed PTP, EOS SyncE and ASR 9000 TrustSec activation.
- [SONiC dual-ToR link probes](sonic-mux.md) cover heartbeat settings, signal thresholds and MUX cable endpoints.
- [Counters, thresholds and events](counters-and-events.md) describe RMON, IP SLA reactions, memory alarms, hardware counters and telemetry collection.
- [Cisco zone-based firewall](cisco-zones.md) covers ordered inspection policies, directional pairs and Ethernet membership.
- [Cisco stateful NAT64](cisco-nat64.md) covers Ethernet attachments, pool mappings and IOS XR service bindings. [Managed IOS XE](managed-iosxe-nat.md) has separate service VPN and NAT66 settings.
- [NAT44 profiles](nat44.md) preserve the native match and translation settings of static, pool, interface and selected service mappings. [Check VyOS exemptions](nat44.md#check-vyos-nat-rules) before changing a broader source NAT rule.
- [VyOS EVPN multihoming](vyos-evpn-bond.md) covers Ethernet segment IDs, designated forwarder preference and uplink tracking on a bond.
- [MACsec peer checks](macsec-pair.md) and the [offline pair table](../inventory/macsec-pairs.csv) compare explicit link settings on autonomous and managed XE, NX-OS, XR, EOS, VyOS and [redacted SONiC templates](sonic-macsec.md).
- [MACsec variants](macsec-variants.md) include two offline examples for each of the eight profiles. The [configuration corpus](../fixtures/macsec-variants/variants.json) keeps platform limits and sources with the inputs.
- [Classic IOS FlowSpec](ios-flowspec-rr.md) covers the IOS 15S route-reflector role. Each client activation remains scoped to one address family.
- [MACsec support](macsec.md) separates named policies, port bindings and physical acceptance checks.
- [SONiC warm restart](sonic-warm.md) and [event-driven diagnostic settings](sonic-techsupport.md) cover process timers, collection triggers and storage limits.
- [Standalone FRR configuration](frr-split.md) covers OSPFv3, IS-IS and policy-based routing files separately from CONFIG_DB. [Peer checks](frr-split.md#check-both-ends-of-a-link) compare timers, area, level and passive settings before a change. [Ethernet link failure and recovery](../lab/sonic/split/interior/) checks OSPFv3 and dual-stack IS-IS routes and reachability.
- [FRR RIP and RIPng files](frr-rip.md) replay fourteen packaged-parser cases. [Two Ethernet partner policies](../lab/sonic/rip/partner/) also verify dual-stack import, export and withdrawal with FRR started directly inside SONiC VS.
- [SONiC OSPFv2, PIM and IGMP](sonic-frr.md) separates database storage, template checks and direct IGMP daemon state.
- [VyOS cloud-init](vyos-cloud.md) preserves ordered provisioning commands and validates their paths offline.
- [EOS USB provisioning files](eos-host.md) cover bootstrap selection and references to trust and enrollment files outside the switch configuration.
- [SONiC host files](sonic-host.md) cover RADIUS privilege mappings, in-band provisioning and Linux forwarding settings in separate formats.
- [SONiC static routes](sonic-routes.md) covers positional next hops, empty ECMP slots, VRF lookups, tags, distances, BFD and advertisement flags. The [24 saved readbacks](../fixtures/captures/sonic/campaigns/sonic-linked-24/manifest.json) include routes with their interface and VRF definitions, DHCP relay and port QoS.
- [Ethernet fabric qualification](fabric.md) covers EVPN neighbor families, Ethernet segments, VXLAN mappings, anycast gateways and guest readbacks.
- [SONiC BGP](sonic-bgp.md) covers scoped sessions, peer groups, policy declarations, origination, listen ranges and reference checks.
- [SONiC operational controls](sonic-operational-controls.md) covers packet traps, policing groups, route thresholds, warm restart, provisioning mode and SRv6 locators.
- [Cisco and EOS IPsec policy](ipsec-policy.md) and [VyOS VPNs](vyos-ipsec.md) cover selected IKEv2 proposals, policy references, selectors and tunnel configuration without key material.
- [SONiC VXLAN and EVPN](sonic-vxlan.md) covers tunnel, VLAN, VNI, NVO and VRF mapping.
- [SONiC path checker](sonic-paths.md) compares CONFIG_DB table and field names with a pinned model extract.
- [VyOS path checker](vyos-paths.md) checks 8,876 in-scope paths and argument counts, including 571 paths with explicit literal choices. The [VyOS lab](../lab/vyos/README-extra.md) records why this matters for ICMPv6 filters.
- [Physical Catalyst stacks](stack-members.md) covers member reservations and separate election audits for the 3750-X and 9300.
- [Chassis redundancy and power](redundancy.md) covers supervisor and module controls, StackWise Virtual ports, IOS XR mLACP pairs and managed XE firewall HA pairs.
- [First-hop redundancy](first-hop.md) documents the HSRP, VRRP and GLBP profiles, timer units and outstanding failover checks.
- [SONiC readback differences](sonic-readbacks.md) separate exact CONFIG_DB comparisons from typed model equivalence.
- [Managed IOS XE transport and probes](sdwan-transport.md) covers tunnel limits, BFD, OMP, endpoint trackers and CLI add-on bodies.
- [BGP neighbor address families](bgp-neighbor-af.md) covers nested activation and import and export attachments on IOS XR and NX-OS.
- [BGP monitoring](bmp.md) covers BMP collectors, monitored peers and table settings.
- [IOS XR provider and customer BGP](iosxr-l3vpn.md) separates per-family VRF targets, provider VPN sessions and overlapping customer addresses. The [EOS routed VRF trial](eos-routed-vrf.md) checks a dual-stack Ethernet handoff and a separate BGP VPNv4 instance.
- [Ethernet DHCP clients](address-clients.md) compares address requests across profiles. The [dual-stack relay](../lab/vyos/relaydual/README.md) includes a two-server IPv4 configuration and an IPv6 listener with a selected address.
- [VyOS DHCP relay](../lab/vyos/relayedge/README.md) includes an isolated two-port commit, raw-input checks and the recorded verifier correction. The [relay packet trial](../lab/vyos/relayprobe/README.md) places the client and server on separate Ethernet segments. The [Option 82 test](../lab/vyos/relayguard/README.md) compares forward, discard and restoration.
- [BGP in VRFs](bgp-vrf.md) covers scoped routing policies and managed service VPNs. The [cEOS peer trial](../fixtures/captures/eos/peer/) covers default-VRF eBGP exchange and withdrawal.
- [Image qualification](../lab/README.md) records lab boundaries and actual evidence. [Contributing](../CONTRIBUTING.md) describes the regression workflow.
- [IOS and IOS XE LISP](lisp-itr.md), [ASR 9000 LISP mappings and filters](xr-lisp.md), [IR800 application hosting](ios-ir800.md), [IOS XE IOx](iox.md), [IOS XR and EOS control-plane rates](control-plane-rates.md) and [managed QoS](qos.md) describe model boundaries and release-specific checks.
- [Managed edge access](managed-edge.md), [TrustSec](managed-trustsec.md), [local policy](managed-policy.md) and [managed services](managed-services.md) cover selected Catalyst SD-WAN commands. Validate template ownership, dependencies and policy effects in Manager.
- [Cisco licensing controls](cisco-licensing.md) preserve release-specific transport settings and IOS boot levels. They do not verify entitlement.
- [VyOS platform settings](vyos-platform.md) cover update checks, REST strict mode and container logging. The [isolated trials](../lab/vyos/platform.md) separate commit results from runtime behavior.

## Try it offline

Use Python 3.11 or newer in an isolated environment. From the repository root run

```sh
python3 -m venv .venv
. .venv/bin/activate
.venv/bin/python -m pip install -e '.[dev]'
make check
make explorer
```

The [offline regression workflow](../.github/workflows/ci.yml) defines suite and installed-wheel checks for Python 3.11, 3.12 and 3.13. Hosted Actions are suspended on the Open-NV fork. Use the local commands here to reproduce the checks. They use synthetic consoles and saved evidence, with no guest image downloads or device access.

The [installed-wheel replay](../tools/test_wheel.py) checks every primary example and compares all research and hardware inputs against the checked-in baselines. It reports primary cases separately. It distinguishes typed round trips, separate checks for transactions, administrative commands, capture plans, change markers and placeholder templates, and native-only examples. Native-only means the source text and syntax fingerprint can be reproduced while translation is still open.

To repeat the package check, install the built wheel in a fresh environment and run the script with that environment’s Python from the checkout. The script changes to an empty temporary directory and refuses an editable source import.

```sh
python -m build --wheel
python -m venv .lab-cache/wheel-venv
.lab-cache/wheel-venv/bin/python -m pip install dist/*.whl
.lab-cache/wheel-venv/bin/python -I tools/test_wheel.py
.lab-cache/wheel-venv/bin/python -I tools/hostname_composition.py
.lab-cache/wheel-venv/bin/python -I tools/tracking_scale.py
```

The [hostname check](../tools/hostname_composition.py) runs two changes per typed
example across all eight profiles. It adds the hostname before and after the
original commands, or renames an existing hostname in place using two different
values. Each result must preserve every other field in the checked-in model,
including on a second parse after rendering. The [Ethernet route check](scale.md#overlapping-ethernet-handoffs)
verifies that identical prefixes on different partner links remain distinct.

Open `inventory/explorer.html` in your browser. This local report works offline. Combine platform and lab evidence filters with offline checks. Search by feature, case ID, review code or missing dependency. The mixed filter finds families with both typed and untyped variations. The typed, native-only and missing filters cover the working set in the [qualification report](../inventory/qualification.md). Open a row to see the test objective, open checks, examples, related files and sources. Run `make explorer` again after updating cases.

### Translate with Python

This example translates the [sample IOS XE loopback](../examples/iosxe-loopback.cfg) into IOS XR syntax. The interface name is carried across verbatim. Check the target port map before use.

```python
from opennv_rosetta import parse, translate

model = parse("iosxe", """interface Loopback10
 description Lab router ID
 ip address 192.0.2.10 255.255.255.255
!
""")
print(translate("iosxr", model))
```

```text
interface Loopback10
 description Lab router ID
 ipv4 address 192.0.2.10 255.255.255.255
!
```

The `rosetta` CLI accepts UTF-8 files. Both inspection and parsing may expose private configuration in stdout. Use synthetic inputs.

```sh
rosetta check-device iosxr fixtures/devices/fleet/iosxr.cfg
rosetta audit eos examples/leaf.cfg
rosetta audit-preview fixtures/manager/service-vpn.json
rosetta inspect eos examples/leaf.cfg
rosetta parse eos examples/leaf.cfg > candidate.json
rosetta validate candidate.json
rosetta translate nxos candidate.json
rosetta merge candidate.json examples/running.json
```

### What the API guarantees

- [Controller policy audit](controller-policy.md) checks standalone application-aware routing, data policy and OMP control policy files in their own YANG schema. [Managed policy scenarios](../fixtures/controller/scenarios/README.md) cover application selection, preferred and backup colors, transport NAT and the inspection risk of SIG fallback.
- [Manager previews](../fixtures/manager/) flag unsupported features and controller errors. [Compare a proposed change with both saved device views](../fixtures/manager/README.md#compare-a-preview-with-both-device-views) to spot a missed change.
- [Reference checks](references.md) can flag missing local policies, ACLs, interfaces and VRFs once all configuration sources are combined.
- [Whole-device checks](device-check.md) combine strict parsing, local references, selected release checks and optional comparison with a saved native readback. A pass is limited to offline checks.
- [Audit](audit.md) checks a whole input and its independent sections. The report contains positions and statuses without raw configuration. Use this first to locate gaps.
- `inspect(platform, text)` returns ordered CLI contexts, VyOS tokens or SONiC CONFIG_DB rows. The snapshot keeps the exact input, including formatting. Inspection cannot certify device syntax.
- `parse(platform, text)` accepts a bounded native subset and returns RFC 7951-style JSON for the [OpenNV YANG module](../opennv_rosetta/yang/opennv-rosetta.yang). Unknown commands and ambiguous values raise `ConfigError`. Input should be a configuration fragment without prompts, interactive commands or operational output.
- [Managed IOS XE sessions](managed-bootstrap.md) preserve configuration stages in order. Use `parse_sdwan_session(text)` and `render_sdwan_session(session)` to keep pending changes separate from recorded commits. The `audit-sdwan-session` command reports the boundaries without printing the configuration.
- `parse_xr_session(text)` reads a single IOS XR candidate followed by a plain final `commit`. It returns the candidate and exact transaction boundary separately. Multiple commits, rollback and commit options are rejected.
- `translate(platform, model)` validates the candidate and reparses its output to detect loss. The result is an offline configuration fragment. It does not apply, commit, roll back, negotiate features, allocate addresses or rename ports.
- `merge(candidate, running)` is an offline keyed overlay. Omitted keys remain, supplied leaf lists replace whole leaf lists and object lists merge by YANG keys. For user-ordered keyed lists, new keys append and the requested relative order must be preserved. Conflicting reorder requests fail. It rejects edits to an existing ordered access list or native packet filter. Changes within a platform-specific feature subtree such as application hosting or event registration require review as a unit. It returns a new model and does not compute destructive CLI deltas.
- Use `ntc_rosetta.get_driver("nxos", "opennv")()` for the same extension through NTC’s factory. Its merge method renders the complete overlay, with no destructive replace mode. The original `ntc_rosetta.get_driver` retains the NTC OpenConfig and NTC model interfaces for IOS and Junos. The new module is a separate, explicitly named extension. Existing legacy parsers may ignore unmodeled fields.

The [DHCP relay profile](dhcp-relay.md) preserves helper, VRF and source-selection behavior. [First-hop redundancy](first-hop.md) covers selected HSRP, VRRP and GLBP syntax with distinct release and platform limits.

The typed profile covers selected hostname and NTP forms, interface description, administrative state, MTU, VRF, addressing, switching, VLANs, selected MACsec policy settings and bindings, global and VRF static routes, VRF declarations, OSPFv2 processes and selected interface settings, BGP peers, selected unicast address families and policy references, and [cEdge identity, transports and OMP](managed-xe.md). The [case matrix](../inventory/matrix.csv) connects every primary test objective to its fixture IDs. The OSPFv2 profile keeps interface attachments, network selectors and explicit area hierarchies separate. It distinguishes wildcard masks from route netmasks and rejects non-contiguous selectors. Switch profiles include trunk VLAN intervals and relative edits against an explicit base, native VLANs and channel membership. NX-OS feature activation is platform-specific. BGP network origination does not establish that the corresponding RIB entry exists. Check route maps, MACsec dependencies and separately provisioned key chains before use. The VLAN model covers IDs 1 through 4094. Check device reservations before using a range. VyOS uses `set` commands. SONiC uses CONFIG_DB JSON fragments, which may require base tables and other dependencies. Controller-managed XE output needs Manager validation. A model that passes an offline round trip can still be rejected by the target image.

## Release boundary

This fork has no device write path. Broad production rollout requires release and SKU-specific compatibility tests, sanitized field samples, operational and forwarding checks, negative cases, rollback drills, scale tests and review of every unmodeled feature. CI runs offline tests only. There is no automated publishing step.
