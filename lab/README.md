# Isolated image qualification

[The Arista restart trial](eos/vlan_restart/README.md) checked 192 unicast frames before and after unsaved changes and a restart. It includes a running and startup configuration pair you can compare offline.

[The Arista VLAN trial](eos/vlan_path/README.md) tracked 256 Ethernet broadcasts across six private links, including a change of native VLAN and a return to the original settings.

The [Arista Ethernet tests](eos/ethernet_security/README.md) measured traffic at two address limits and after removal. A separate port accepted a physical MACsec binding. The tagged attachment was unavailable on this image.

The [VyOS configuration comparison](vyos/brace/) returned matching nested and command views. The [standalone Catalyst UTD trial](c8000v/README.md#utd-service-insertion) recorded rejected inspection commands. Each ran in its own disposable guest.

The [Catalyst routing trial](../docs/iosxe-routing.md) checks template
inheritance, both unicast families, prefix limits and redistribution.

[Route metric checks](../docs/route-metrics.md) cover the [Catalyst dual-stack policy](c8000v/README.md#dual-stack-policy-readback), [EOS configuration](eos/campaign/README.md#unattached-route-metrics) and [peer checks](eos/policy/README.md#exported-med-after-continuation), [SONiC declared policy sets](sonic/README.md#route-map-med-and-policy-actions) and [VyOS numeric and RTT operands](vyos/metric/README.md).

Standalone trials include [SONiC fabric](sonic/README.md#priority-maps-scheduling-and-vxlan), [SONiC CONFIG_DB](sonic/README.md#ethernet-and-multihop-ebgp), [VyOS bridge VLAN](vyos/bridgevlans/README.md) and [cEOS interface and SNMP](../docs/eos-access-edge.md) checks.

The [two-router IS-IS lab](extranet/isis/) runs Arista and SONiC FRR together. A single pair of guests covers route learning, cost changes, withdrawal and recovery. Run `bash lab/eos/run.sh isis-exchange` with a fresh private cache as described in the guide.

## Parallel lab batches

The [DNS order trial](../docs/dns.md#what-the-virtual-devices-returned) ran cEOS and SONiC together. Use `python -m lab.batch --eos dns-order --sonic campaign-dns-order-5.json`. Both guests preserved search order. Arista reordered two static host address lists.

[Time service and recovery](../docs/vyos-ntp.md) runs a VyOS router alongside eight SONiC database checks. Use `python -m lab.batch --vyos ntp-recovery --sonic campaign-ntp-8.json`. Two saved configurations left chrony unresponsive in the virtual router. The test checks that removing each setting restores it.

[Static MAC translation](../docs/openconfig-fdb.md) checks the EOS port status, MAC table and traffic after adding and removing IOS XE access and NX-OS trunk entries. Run `python -m lab.batch --eos fdb-openconfig`. The [recording](../fixtures/captures/eos/fdb/openconfig/) includes both Cisco inputs, the OpenConfig data and EOS commands.

[MACsec policy checks](../docs/openconfig-macsec.md) run seven Cisco translations on one cEOS switch alongside four SONiC database comparisons. Run `python -m lab.batch --eos macsec-portable --sonic-macsec`. Add `--plan` to check capacity without starting guests.

[The route reflector test](../docs/openconfig-bgp-reflection.md) ran two local BGP clients on cEOS alongside six SONiC database checks in 60.5 seconds. Preview it with `python -m lab.batch --eos bgp-reflector --sonic campaign-reflector-6.json --plan`.

[Arista and SONiC ran together](eos/learning/README.md) for a MAC learning test. One switch sent and received Ethernet frames while the other returned seven database examples. Both guests were removed in under three minutes.

For parser changes, [replay saved snippets](../docs/snippet-replay.md) across all eight platforms without starting Docker. For live checks, run the following from a development checkout with the [cEOS](eos/README.md) and [SONiC](sonic/README.md) images already verified and cached.

```sh
python -m lab.batch --eos campaign-link-openconfig \
  --sonic campaign-netconf-startup-6.json --sonic campaign-port-rates-7.json --plan
```

Remove `--plan` to start the guests. Docker runs independent systems together when memory permits. The guests have no external network or links to each other. Each runs its own fixed checks and removes its own container when done. The [recorded run](../fixtures/captures/batch/ethernet-and-netconf.json) took 94.8 seconds. Four EOS CLI reads and thirteen SONiC database reads matched. Both containers ran at the same time. The SONiC runner combined two campaigns in one boot and cleared CONFIG_DB between examples.

| Option | Example | Memory limit per guest |
| --- | --- | ---: |
| `--eos` | [Cooling controls](../docs/environmental-controls.md) with `environment`, `campaign-link-openconfig`, [learning](eos/learning/README.md) or [lldp](eos/lldp/README.md) | 3 GiB |
| `--eos-access` | [All 13 access switch groups in one boot](#reuse-one-arista-switch-for-several-checks) | 3 GiB |
| `--sonic` | `campaign-thermal-4.json`, `campaign-port-rates-7.json` or `campaign-lldp-10.json` | 3 GiB |
| `--sonic-ospf-paths` | [Two Ethernet links with changing OSPF costs](../docs/ospf-paths.md) | 512 MiB |
| `--vyos` | [Time service](../docs/vyos-ntp.md) with `ntp-review` or `ntp-recovery`, `extra`, `bridgeisolation`, `bridgeproxy`, [packet capture](../docs/vyos-monitor-traffic.md) with `packet-directions` or [CDP and LLDP](discovery/README.md) with `cdp-wire` | 3 GiB |
| `--iosxe` | [DHCPv6 prefix delegation](c8000v/README.md#dhcpv6-prefix-delegation) with `dhcpv6-pd`, [EoGRE](c8000v/README.md#eogre-serial-evidence) with `eogre`, [Ethernet uplink tracking](c8000v/README.md#ethernet-link-tracking) with `links`, `handoff` or [software package checks](c8000v/README.md#check-the-reported-software-levels) with `levels` on standalone Catalyst 8000V | 6 GiB |
| `--nxos` | Experimental Nexus 9300v boot attempt | 6 GiB |

Each guest uses at most one CPU. The planner subtracts current container memory use and reserves 1 GiB for Docker. The plan shows which jobs fit together at startup. Among jobs with equal memory limits, VyOS starts first because it has to boot a full virtual machine. This lets shorter checks finish during that boot. When a job ends, the runner checks that its guest was removed and refreshes the available memory. The next job that fits can start while other guests continue. Each active job reserves its full memory limit, including during boot. A single guest that cannot fit stops the plan. Use `python -m lab.batch --help` for the available VM checks. Repeat `--sonic` for non-overlapping CONFIG_DB campaigns on the same image. FRR template checks have their own runner.

For batches that include VyOS, use an interactive terminal. The runner asks for the live ISO console password once before booting any guest and sends it through a private pipe to the VyOS launcher. The other runners get no console input. The `--plan` option skips this prompt.

Each run prints its private directory under the lab cache. Check `summary.json` for observed overlap, elapsed time, runner exit codes and validated counts for EOS, SONiC, the IOS XE EoGRE check and the VyOS bridge tests. EoGRE report validation replays the fixed capture and counts exact settings present in both reads. The [local proxy ARP test](vyos/bridgeproxy/README.md) repeats the pings in both orders and compares the clients' neighbor entries. A completed traffic trial with a mismatch shows the counts and retains its failing exit code. For other VM tests, check the phase report for the actual outcome. A completed VM process alone says nothing about which commands worked. Keep raw logs, credentials and images private.

### Preview a mixed lab

To see which guests fit together on your machine, run the planner. This reads Docker capacity and starts no guests. The example includes an experimental Nexus boot, so a scheduled slot alone cannot establish a successful device check.

```sh
python -m lab.batch --plan --vyos ntp-recovery --sonic campaign-ntp-8.json \
  --eos campaign-link-openconfig --iosxe ethernet --nxos
```

The [offline replay](../docs/snippet-replay.md) includes all eight profiles. The batch runner has no local guest for classic IOS, IOS XR or controller-managed IOS XE. A standalone IOS XE router cannot verify controller behavior.

### Reuse one Arista switch for several checks

Repeat `--eos` to select [compatible access switch tests](eos/campaign/reuse.py). The following command ran seven Arista configuration checks and eight SONiC database checks in two guests. All 15 passed in 58.9 seconds.

```sh
python -m lab.batch --eos campaign-standard-acl --eos campaign-pvlan \
  --sonic campaign-oc-vlan-8.json
```

To repeat all 13 Arista groups alongside 20 SONiC examples, use the command below. Add `--plan` to see which guests can start together.

```sh
python -m lab.batch --eos-access \
  --sonic campaign-route-map-actions-6.json --sonic campaign-acl-redirect-14.json
```

**Expect a nonzero exit on cEOSarm 4.35.8M.** This set includes deliberately invalid and alternative spellings. In the [recorded run](../fixtures/captures/batch/access-readbacks.json), all 75 Arista results matched the earlier tests on fresh guests. Of those, 67 matched the requested settings, three commands were rejected and five returned different configuration text. The rejections cover a separate plus or minus sign in a route metric and a zero percentage for a BGP warning. The different readbacks cover a zero route count and ICMPv6 message names. All 20 SONiC examples matched CONFIG_DB. This checks storage only.

Read `changed_cases` in the EOS result in `summary.json` to see which outcomes differ from the [earlier tests](eos/campaign/compare.py). An empty list means even the rejections repeated. The comparison checks each command, its status, the selected running configuration and any missing lines. It ignores retry counts. The runner also reports how many times the switch returned to its initial configuration.

The runner saves the starting configuration on the disposable guest. After each group it [restores that configuration](https://www.arista.com/en/um-eos/eos-session-management-commands) and compares the complete running configuration to the original. A failed restore or interrupted CLI session stops the run. A rejected test command remains a failure and the next group can proceed after a verified restore. A restored configuration does not guarantee that all dynamic state has reset. Traffic tests and tests with different links use separate guests.

The first attempt stopped on the third group's rejected metric. The repeat ran all 13 groups in one Arista boot and checked all 13 restores. Arista took 80.4 seconds, SONiC took 124.5 seconds, and the complete run including report checks took 131 seconds. Both guests were removed.

### Reproduce the three-system check

```sh
python -m lab.batch --eos campaign-pvlan \
  --sonic campaign-mclag-lanes-12.json --vyos bridgeisolation
```

The [first attempt](../fixtures/captures/batch/isolation-and-mclag-1.json) ran both SONiC variants. Six Arista configuration checks and 24 SONiC database reads matched. The background VyOS process could not read its console input and exited before boot. The runner now asks up front and sends the input only to that process. See `observed_overlaps` in the report for the groups that actually ran together. The Arista traffic test has its [own separate results](../docs/private-vlan.md#ceosarm-4358m-traffic).

The [repeat run](../fixtures/captures/batch/isolation-and-mclag-2.json) checked six Arista configurations, twelve SONiC database inputs with port lanes and all four [VyOS bridge isolation stages](../fixtures/captures/vyos/bridgeisolation/trial-2.json). Arista and SONiC ran together. When Arista exited, VyOS started while SONiC was still running. Elapsed time was 348.8 seconds compared with 418.7 seconds of individual runner time. The difference measures overlap. We did not run a separate sequential benchmark. The scheduler now starts VyOS first among these three jobs to cover more of the boot time.

Instructions elsewhere to wait between individual runs apply to standalone commands that share a container name. Standalone commands still use `opennv-rosetta-lab`. The batch runner adds an OS suffix to that name and refuses to remove a guest it does not own. These runs do not attach to production interfaces. Classic IOS, IOS XR and managed IOS XE still require a suitable image or controller lab.

Preview the [OSPFv2 path tests](../docs/ospf-paths.md) with `python -m lab.batch --eos ospf-paths --vyos ospfpaths --sonic-ospf-paths --plan`. All three guests fit together with 6.5 GiB available after Docker's reserve and three CPU slots. The VyOS check reports a mismatch if removing OSPF leaves an extra line.

## Individual lab checks

For [Arista licensing and MACsec status](../docs/eos-licensing.md), `--eos license-help` checks command help and the hardware entropy setting. A separate `--eos macsec-status` run samples an unused guest before adding and removing a detached profile. Neither trial changes licenses.

[VyOS bridge isolation](vyos/bridgeisolation/README.md) checks traffic in both directions before, during and after protection. The [saved trial](../fixtures/captures/vyos/bridgeisolation/trial-1.json) includes the one-port control and the two-port block.

The [Catalyst Ethernet handoff](../docs/iosxe-handoff.md) links a combined model and 99 individual configuration changes to an [isolated serial plan](c8000v/README.md#ethernet-handoff). [Two fresh guests](../docs/iosxe-handoff.md#catalyst-8000v-171805-results) matched 29 of 54 settings across all four post-change reads and rejected the same two commands.

[VyOS staged changes](vyos/commit_review/README.md) separate discarded edits from committed configuration, preserve a failed console observation and cover the limits of a zero-packet monitor check.

[EOS access declarations](../docs/eos-roles.md) link the five-phase [probe](eos/management/probe.py) to both sanitized trials. No user was created or assigned to the role.

[EOS named sessions](eos/transactions/README.md) reproduced loss of an intervening change in two fresh cEOS guests. The tests cover staging, abort, commit and cleanup on private Ethernet ports.

[Ethernet partner checks](../docs/ethernet-wan.md#checking-an-extranet-agreement) include [VyOS passive port controls](vyos/rip_guard/) and the [cEOS interface filter mismatch](eos/rip/README.md#observed-filter-behavior-on-ceosarm-lab-4358m). Review the observed routes separately from configuration readback.

See the [Ethernet tunnel probes](../docs/ethernet-overlays.md) and [FlowSpec and BGP monitoring trials](../docs/flowspec.md) for the saved configurations, rejected commands, and reproduction steps.

The [single-switch MLAG trial](../fixtures/captures/eos/mlag/trial-1.json) reproduced 16 configuration lines in five separate checks. See the [peer and dependency limits](../docs/ethernet-pairs.md#independent-eos-heartbeat-and-reload-behavior).

[Three Catalyst AAA attempts](c8000v/README.md#aaa-endpoint-only-probe) distinguish an incomplete console test, six rejected declarations and a complete readback after explicit AAA activation on a fresh boot. The [AAA configuration checks](../docs/aaa-servers.md#reproduce-the-observations) compare host and group selections on cEOS and independent TACACS+ and RADIUS commits on VyOS. No remote login was attempted.

The [Catalyst NAT64 trial](c8000v/README.md#stateful-nat64-readback) retained an ACL mismatch and a rejected pool form. Both [cEOS routed IP counter commands](../fixtures/captures/eos/counters/trial-1.json) were unavailable on the tested image. [VyOS monitoring](vyos/README.md#local-monitoring) returned all three settings after commit. A separate [VyOS connection tracking trial](vyos/README.md#connection-tracking-sizes) retained three sizing settings. These are configuration checks only.

See the [isolated VRRP runs](../docs/virtual-gateways.md) for a two-router election and the single-router checks. The paired run starts two private cEOS guests concurrently and tests one client through takeover and recovery.

Recent Ethernet evidence includes [cEOS pseudowire and VPLS readback and QinQ frames](eos/qinq/README.md),
[VyOS stacked VLAN routing](vyos/qinq/README.md), [VyOS queue disciplines](vyos/qos/README.md)
and [SONiC resource and MCLAG database checks](sonic/README.md#resource-and-mclag-settings).
Each record applies only to the named build, interface type and measured operation.

| Profile | Image or service | Current evidence |
|---|---|---|
| IOS | [CML IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/) and [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/) | External CML tests only |
| IOS XE | [Catalyst 8000V 17.18.5](https://software.cisco.com/download/home/286327102/type/282046477/release/IOSXE-17.18.5) | 8 GB serial QCOW2 verified against Cisco SHA-512. [Trial 5](../fixtures/captures/iosxe/c8000v-trial-5/result.json) matched eight selected running-config lines after 13 inputs. [Trial 7](../fixtures/captures/iosxe/c8000v-trial-7/) matched 19 selected Ethernet and RIPv2 lines after 25 inputs. Administrative state and forwarding remain open. [Earlier trials](c8000v/) retain three unsuccessful hostname checks. [Trial 9](../fixtures/captures/iosxe/c8000v-trial-9/) confirmed strict uRPF configuration. See [DHCP and RPKI checkpoints](../docs/c8000v-servers.md) for partial and combined readbacks. |
| Managed IOS XE | [Catalyst SD-WAN](https://software.cisco.com/download/home/286327102/type) | Needs cEdge identity, Manager, controller, validator and a compatible lab |
| NX-OS | [Nexus 9300v Lite 10.7(1)](https://software.cisco.com/download/home/286312239/type/282088129/release/10.7%281%29) | QCOW2 verified against Cisco SHA-512. Both [local TCG trials](nxos/) reached Linux startup and exited before CLI access. [KVM required by Cisco](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9000v-deployment/n9000v-deployment-workflow-for-kvm-qemu.html) |
| IOS XR | [XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed [XRd](https://software.cisco.com/download/home/286331236/type/280805694/release/25.4.2) | XRd access requires additional entitlement. XRv 9000 [26.2.2 requires at least 24 GB for vRR](https://www.cisco.com/c/en/us/td/docs/routers/iosxr/release-notes/26xx/cisco-xrv9000-routers-release-notes-2622.html), above the local memory budget |
| EOS | [cEOSarm Lab 4.35.8M](https://www.arista.com/en/support/software-download) | [Five running configuration lines confirmed](../fixtures/captures/eos/). [16 routing lines confirmed](../fixtures/captures/eos/routing/) after troubleshooting. [IPv4 eBGP exchange and withdrawal](../fixtures/captures/eos/peer/) confirmed. [Private VLAN probes](../fixtures/captures/eos/pvlan/) matched the six expected settings. [Management](../fixtures/captures/eos/management/) matched seven cases after separating SSH limits. |
| SONiC | [Upstream Docker VS](https://github.com/sonic-net/sonic-buildimage/blob/master/platform/vs/README.vsdocker.md) | The [CONFIG_DB ledger](../docs/sonic-readbacks.md#isolated-database-comparisons) indexes every campaign and the four scalar type differences. It includes [Ethernet handoffs](../docs/ethernet-wan.md), [fabric mappings](../docs/sonic-fabric-variants.md) and [static route paths](../docs/sonic-routes.md). [Static OSPF output](../docs/sonic-frr.md) matched 18 of 20. The image has a local SHA-256 digest. No independent checksum was established. |
| VyOS | [2026.12.24 rolling generic amd64](https://vyos.io/vyos-rolling-release) | [Eight statements confirmed after commit](../fixtures/captures/vyos/) under QEMU TCG. [32 more statements](../fixtures/captures/vyos/routing/) and one [rejected ICMPv6 condition](vyos/README-extra.md) were recorded on the same build. The [corrected replay](../fixtures/captures/vyos/services/) matched all 36 services statements. A fresh [routing policy run](../fixtures/captures/vyos/policy/) matched all 34 statements. A separate [OSPFv3 trial](../fixtures/captures/vyos/ospfv3/) confirmed five more. Later isolated checks include [DHCP allocation](../fixtures/captures/vyos/dhcp-lease/), [tagged RIP](../fixtures/captures/vyos/rip-tagged/), [software MACsec recovery](../fixtures/captures/vyos/macsec-recovery/) [edge services](../fixtures/captures/vyos/edge-services/) and [restricted DNS forwarding](vyos/dns_probe/). [Management VRF](../fixtures/captures/vyos/mgmt/) matched 17 settings and seven local kernel checks. Separate [NAT64, CGNAT and firewall trials](vyos/README.md#ethernet-edge-controls) matched 28 settings. |

These facts describe one local campaign. They are not software support statements. A reference platform supplied by Cisco Modeling Labs is [restricted to its licensed environment](https://developer.cisco.com/docs/modeling-labs/vm-images-for-cml-labs/) unless independent rights are available. Keep all images and credentials outside this repository. Local lab runs are opt-in and separate from CI.

The [BGP prefix limit tests](../docs/bgp-prefix-limits.md), [VyOS limit checks](vyos/bgp_limits/) and [community checks](../docs/bgp-templates.md) share a [serial run ledger](bgp-guest-runs.json). Select the exact image and observation before comparing a local result.

## Identify a local image

The [target list](images.json) covers all eight profiles. Separate entries
track classic IOS routing and switching, XRd and XRv, and the two XE
management modes. List targets or compare one local file without starting
a guest, importing an image or using the network.

```sh
python3 -I tools/lab_images.py
python3 -I tools/lab_images.py --json
python3 -I tools/lab_images.py --verify ceosarm "$EOS_ARCHIVE_PATH"
python3 -I tools/lab_images.py --json --verify c8000v "$C8000V_IMAGE_PATH"
```

Set each path to the original file outside the checkout. The [checker](../tools/lab_images.py)
reads one regular file and compares its size and digest with the selected
record. Exit codes are 0 for a match, 1 for different bytes and 2 for an
unreadable file or unavailable target. A match identifies the same bytes
used for a recorded trial. The Nexus status remains `boot-incomplete`
even if the file matches. The [SONiC endpoint](sonic/README.md) tracks a
moving branch. Its local digest alone cannot establish publisher identity.
Continue to use the licensed source, vendor verification procedure and
runner checks, including the VyOS detached signature.

## Confirmed local observations

The [VyOS static BFD lab](vyos/bfd_static/README.md) records the configuration, FRR and kernel decisions, and Ethernet replies during withdrawal and recovery. The independent dual-stack guest checks scoped configuration readback. Both guests ran serially with one virtual CPU each.

The [large-community experiments](../docs/bgp-large-communities.md) separate
Catalyst policy readback, SONiC database and parser results, a VyOS value
rejection followed by a successful commit, and cEOS configuration checks
from three eBGP exchanges. The [EOS controls](../fixtures/captures/eos/largecomm/peer/)
vary the policy operation and send selector independently. Each guest was
stopped before the next boot.

The [dual-stack relay candidate](vyos/relaydual/README.md) and the
[cEOS DHCP client](../docs/address-clients.md) run in separate guests. Their
readbacks establish request and relay configuration without a DHCP server.
A [separate cEOS trial](../docs/address-clients.md#verify-address-acquisition-and-withdrawal) used a private DHCP server to check two different leases and connected route withdrawal.

The [VyOS relay packet trial](vyos/relayprobe/README.md) retains each attempt to exchange DHCP messages across two guest-only Ethernet segments. The [Option 82 trial](vyos/relayguard/README.md) adds an existing relay address, controls and a policy restore.

The [VyOS DHCP relay trial](vyos/relayedge/README.md) compares six statements
after commit on two isolated Ethernet ports. The [EOS routed VRF trial](../docs/eos-routed-vrf.md)
checks Ethernet and BGP/MPLS in separate VRFs using the
[fixed campaign](eos/campaign/routed-vrf-v1.json). Select
`campaign-routed-vrf` with the cEOS launcher. Neither trial sends customer traffic.

VyOS 2026.12.24-0014 committed the [proxy listener and block list](vyos/webproxy/)
and [local Ethernet IPoE settings](vyos/ipoe/) in separate boots. The
readbacks differed in spelling and parent-node expansion. Neither run sent
application traffic or started a subscriber session.

The [autonomous hosting trial](c8000v/README.md#management-interface-for-a-hosted-application) checks only the management vNIC declaration. The first attempt timed out. The retry returned to global configuration after the app ID without a recognized parser verdict. The management interface command was skipped. The runner could not verify the running configuration. Neither acceptance nor rejection was established. The runner sent no IOx enable, installation or start command.

The [autonomous FlexVPN trial](c8000v/README.md#dual-stack-flexvpn-address-pools)
matched both address pools and rejected the IKEv2 authorization policy on
17.18.5. The two bindings could not be tested in their intended submode.

[SONiC VS dual-ToR](sonic/README.md#dual-tor-link-probes) matched all ten probe and cable configurations in CONFIG_DB. Heartbeats, link state changes and packet flow still need a peer topology.

[Catalyst stateful NAT64](c8000v/README.md#stateful-nat64-readback) produced ten new scoped matches on the first trial. The permit entry remained unresolved. Two later attempts stopped during configuration and earned no readback credit.

[Arista cEOSarm](eos/) ran with a private cgroup namespace and container-local cgroup2 mount. The guest needed extra capabilities to initialize its services. The [successful command stream](../fixtures/captures/eos/candidate.txt) is also available as an [indented candidate](../fixtures/captures/eos/candidate.cfg). The [filtered running configuration](../fixtures/captures/eos/running-readback.cfg) confirmed the hostname, loopback, description, /32 and NTP server. Explicit `no shutdown` was omitted. The test keeps this difference and makes no operational state assertion. A separate [BGP attempt](../fixtures/captures/eos/bgp-unavailable.txt) returned an unavailable-command error before a process could be created. The [follow-up trial](../fixtures/captures/eos/routing/) reached the routing agents and confirmed 16 selected lines including BGP configuration after guest-local networking changes. A [third configuration trial](eos/peer/) added an isolated IPv4 BGP peer. Both sides exchanged prefixes. EOS selected the peer path, then removed it after withdrawal while retaining its own route. Forwarding, time sync and reboot remain untested.

The [cEOS switching trials](../fixtures/captures/eos/switching-features/) verified selected DHCPv6 relay, snooping and static MAC readbacks. DAI and IP source guard returned unavailable. The earlier access-mode and static entry mismatches are retained.

The [Ethernet and routing campaign](eos/campaign/README.md#ethernet-and-routing) includes four isolated runs with their original failures. Run the fourth plan for the corrected OSPFv3 and logging forms.

Run `bash lab/eos/run.sh campaign-isis-mt` for the [multi-topology IS-IS campaign](eos/campaign/isis-mt-v1.json). The [five captured checks](../fixtures/captures/eos/isis-mt/trial-1.json) cover global address families, dual-stack Ethernet, per-family metrics and interface topology selection. See the [combined readback and its limits](../docs/nexus-isis.md).

The [cEOS BFD experiments](eos/README.md#static-ipv4-bfd-over-ethernet) compare session state, static route selection and actual Ethernet forwarding before, during and after a peer interruption. Run each mode with an empty lab. The [recorded results](../docs/bfd.md#eos-static-neighbors-and-route-tracking) distinguish an untracked peer from explicit route tracking.

The [cEOS routing trials](../fixtures/captures/eos/routing-features/) confirmed BFD timers and passive IS-IS twice. The second run identified an unavailable NAT profile command on cEOSarm 4.35.8M. The overload child was never sent.

[VyOS](vyos/) booted from a verified live ISO. The candidate changed the hostname, Ethernet description, IPv4 and IPv6 addresses, IPv6 loopback, two static routes and NTP server. All eight survived commit in the same running session. The [candidate](../fixtures/captures/vyos/candidate.set) and [readback](../fixtures/captures/vyos/running-readback.set) retain their separate quoting. Readback includes only the allowlisted commands, arranged in candidate order. The [expected model](../fixtures/captures/vyos/expected.json) is an independent offline assertion. The [two-commit campaign](vyos/README-extra.md) added a routing and management trial and exposed an ICMPv6 selector rejection. No external peer, packet forwarding, time synchronization, restart or persistent installation was tested.

The [VyOS BGP forwarding test](vyos/bgp_transit/README.md) checked paired import and export policies translated from IOS XE. Withdrawing and restoring IPv4 and IPv6 routes stopped and restored traffic to the permitted destinations. The blocked destinations received no packets.

The [VyOS BGP controls run](vyos/README-bgp.md) matched all 15 allowlisted statements after commit. The candidate includes dual-stack limits for two eBGP neighbors and two iBGP reflector clients. No live BGP neighbor was present in this trial.

The [VyOS IGP run](../fixtures/captures/vyos/igp/) matched all 21 settings after the first candidate failed commit. Supplying the IPv6 peer's local address fixed the BFD validation error. IS-IS was passive on both interfaces. No live adjacency was measured.

The [VyOS VXLAN packet trial](vyos/vxlan/#captured-trial-1) matched all six committed settings and delivered all three echo replies each way on VNI 10120. Both tunnel packet counters agreed with their counterparts. The peer was a Linux namespace in the same isolated guest.

The [SONiC timer and diagnostics trial](sonic/README.md#warm-restart-and-automatic-diagnostics) matched 14 CONFIG_DB examples. No services were restarted and no diagnostic archives were collected.

[SONiC split-mode FRR](sonic/split/) accepted six OSPFv3, IS-IS and policy routing fragments and rejected the three deliberate errors. These parser checks left the daemons stopped.

The [VyOS GRE trial](vyos/gre/#captured-trial-1) matched all five statements and returned three echo replies in each direction over an isolated link to a Linux namespace peer. Both endpoints shared the guest kernel.

The [VyOS NAT44 trial](vyos/nat44/) matched all 11 committed settings. Three TCP exchanges verified the intended masquerade, the unchanged neighboring client and inbound address and port translation on two isolated links.

The [VyOS software MACsec trial](vyos/macsec/#verified-software-traffic) used an isolated two-port link and a Linux namespace peer inside a single guest. It recorded three replies and rising encrypted transmit and decrypted receive counters on both endpoints. [Trial nine](../fixtures/captures/vyos/macsec/trial-9.json) stores only the guest and probe identities, outcome and counters. No physical MACsec port was exercised.

[SONiC VS](sonic/) used the isolated image’s own `sonic-cfggen` and Redis instance. Each of the 28 non-MACsec research cases in the original batch began with an empty CONFIG_DB and its initialization marker restored. The [captures](../fixtures/captures/sonic/) contain the supplied synthetic rows and the same fields projected from the actual readbacks. This includes both ACL cases. Persistence, schema conformance, service acceptance, forwarding and ASIC programming remain untested. The two MACsec examples contain key placeholders and were excluded. A separate [MACsec storage campaign](sonic/macsec/) matched four of four profile and port combinations with disposable fields created in the guest. It checked neither MKA nor forwarding. The [second campaign](../fixtures/captures/sonic/campaigns/sonic-extra-20/) compared 20 more fixtures. The syslog port and four LLDP fields returned as strings. All other cases matched exactly. The binary build label `master.1318746-cbd805516` differs from the revision of the offline YANG snapshot.

## Capture requirements

1. Record the source, exact build, architecture, artifact digest, resource limits, mode and interface map. Boot an isolated disposable instance and establish a clean baseline.
2. Send each synthetic line separately. Check CLI errors, commit status and canonical readback. Verify the feature behavior with a separate operational assertion when possible. Record every skipped dependency and rejected line.
3. Keep raw console logs outside the repository. Export only allowlisted lab commands, synthetic addressing, expected model and observed outcome. Exclude password material, usernames, certificates, image download tokens, serial numbers, identifiers and account details. Review the staged diff.
4. Confirm shutdown and container removal by the owned ID before allocating the next guest. If cleanup fails, resolve the leftover container before proceeding.
5. Keep virtual acceptance, control-plane convergence, traffic forwarding and physical testing distinct. A successful commit cannot establish interoperability, scale, hitless upgrade or behavior under faults.

## Hardware qualification

For MACsec record SKU, line card, port, license, peer, supported cipher, key-chain references, SCI, replay policy, MKA role and failure policy. Check encrypted packet counters on both ends, wrong-key behavior, rollover, link recovery and traffic under load in an isolated hardware lab. Never publish CAKs, SAKs or usable secrets. Run similar hardware-specific checks for optics, FEC, speed, PFC, queue scheduling, TCAM, line-card failure, power and timestamp precision.

## EOS switching and routing cases

The [static route trials](../docs/static-routes.md#what-the-switch-installed) translated two overlapping SONiC prefixes into EOS. After correcting the guest’s network permissions and peer initialization, the switch installed and withdrew the expected IPv4 and IPv6 paths in both tables through all seven changes. The [five-port test](../docs/static-routes.md#which-network-received-the-packets) then verified which gateway received each packet when both networks used identical addresses. Separate [RIPv2 tests](../fixtures/captures/eos/rip-tagged/) checked traffic with process-wide filters in the default and PARTNER tables.

The [seven EOS campaigns](../fixtures/captures/eos/campaign/) compare VLAN and trunk configuration, dual-stack SVIs, routing policies, ACLs, VRFs, relay, passive OSPF and VRRP. The first expanded trial matched nine of 13 cases. Both SVI ACL bindings and the named standard community command were rejected. The AS-path rule did not match its expected line. Trial 6 matched 11 of 13 after changes to both BGP filters. Both SVI bindings still failed. Trial 7 matched 13 of 16. Both routed-port ACL bindings matched on Ethernet2, while the same requests on Vlan110 remained unavailable. The routed setup omitted an explicit `no shutdown` in the readback. CI checks each successful readback and preserves the specific misses, prompt mismatches, rejected commands and skipped steps.

The [cEOS policy experiment](eos/policy/) adds an isolated eBGP peer and different IPv4 prefix filters for import and export. [Observed results](../fixtures/captures/eos/policy/readback.json) include the exact outbound prefix set and both local routes remaining selected after withdrawal. This is a control-plane test.

## Multicast, RIP, console and QoS trials

These standalone commands share the same container name. Wait for cleanup before reusing that name. Credentials, archives, identity values and unfiltered console output stay outside Git.

| Command | Scope and retained evidence |
| --- | --- |
| [SONiC VS OSPFv3 and IS-IS](sonic/split/interior/) | A private endpoint pair learned routes, lost them during an Ethernet outage and exchanged 36 successful echo probes across initial and restored states. Manual IPv6 restoration was required. |
| [SONiC VS packaged FRR](sonic/rip/partner/) | Two isolated starts verified RIPv2 and RIPng import, export and withdrawal under opposite Ethernet permit lists. Normal startup and CONFIG_DB remain open. |
| `lab/eos/run.sh extranet` | [Arista and SONiC FRR](extranet/README.md) run together on an isolated Ethernet link. Check advertised prefixes, both route tables, echo replies, loss of updates and recovery. |
| `lab/eos/run.sh rip-peer` | [Isolated RIPv2 exchange](../fixtures/captures/eos/rip/) verified route selection, advertisement and withdrawal on the third trial. |
| [Catalyst 8000V Ethernet probes](c8000v/README.md) | [Trial 9](../fixtures/captures/iosxe/c8000v-trial-9/result.json) confirmed strict IPv4 uRPF on the /31 handoff and separately rejected interface MPLS and the LDP router identifier. |
| [cEOS policy trials](eos/campaign/README.md#ceosarm-4358m-trials) | [Trials 4 and 5](../fixtures/captures/eos/pbr/) matched IPv4 and IPv6 ingress policies with automatic and explicit sequences. The first three trials preserve prompt and readback mismatches. |
| `lab/vyos/run.sh pbr` | [VyOS policy readback](../fixtures/captures/vyos/pbr/) matched 12 committed IPv4 and IPv6 statements. No table creation or traffic. |
| `lab/eos/run.sh campaign-access` | [cEOS access](../fixtures/captures/eos/access/) retained sFlow, a MAC ACL and its binding, and global 802.1X. Two access-mode projections were incomplete. |
| `lab/vyos/run.sh access` | [VyOS bridge access](../fixtures/captures/vyos/access/) retained 14 interface, bridge, MAC filtering and sampling statements. |
| `lab/eos/run.sh rip-static` | [Both RIPv2 candidates](eos/rip/README.md#static-redistribution-readbacks) retained all settings plus a process shutdown. Both original models differ from the projected readbacks. |
| `lab/eos/run.sh campaign-wan` | [cEOS Ethernet and RIP](../fixtures/captures/eos/wan/) matched all four cases. |
| `lab/sonic/run.sh campaign lab/sonic/campaign-wan-6.json` | [SONiC WAN handoffs](../fixtures/captures/sonic/campaigns/sonic-wan-6/) matched all six CONFIG_DB cases. |
| `lab/vyos/run.sh failover` | [VyOS active-backup](vyos/failover/) switched to the other member. All three pings succeeded at each of three checkpoints on a guest-only link. |
| `lab/vyos/run.sh lacp` | [VyOS 802.3ad](vyos/lacp/) returned 30 of 30 replies over five checkpoints, including each surviving Ethernet member and both restorations. |
| `lab/vyos/run.sh bond` | [Two-port VyOS bond](vyos/bond/) matched all seven committed commands. No failover or recovery was attempted. |
| `lab/vyos/run.sh rip-static` | [Two successive RIP policies](vyos/rip_static/README.md) each retained ten leaf commands. The standalone interface command was absent from both readbacks. |
| `lab/vyos/run.sh wan` | [VyOS WAN and RIP](../fixtures/captures/vyos/wan/) matched 11 committed statements across Ethernet, VLAN 410, IPv4 RIP and RIPng. |
| `lab/vyos/run.sh discovery` | [VyOS rolling](../fixtures/captures/vyos/discovery/) matched 11 Ethernet, LLDP, CDP and PIMv6 statements after commit. |
| `lab/vyos/run.sh multicast` | [VyOS rolling](../fixtures/captures/vyos/multicast/) compared initial and final configuration around a commit for both address families and IPv4 RIP. The original timer failure is retained separately. |
| `lab/eos/run.sh campaign-interconnect`, `campaign-interconnect-routing`, `campaign-interconnect-distinct` | [EVPN DCI](../docs/eos-interconnect.md) stopped at the BGP prompt in the first trial. Two fresh routing trials both missed the IPv4 target hierarchy. No BGP session or traffic. |
| `lab/eos/run.sh campaign-multicast` | [Six cEOS cases](../fixtures/captures/eos/multicast/) checked nested protocol, interface and VLAN settings. |
| `lab/eos/run.sh campaign-segment` | [IS-IS, TI-LFA, RSVP, SRv6 and BGP-LS](../docs/eos-segment.md) compares 12 scoped configuration cases. |
| `lab/eos/run.sh campaign-services` | [RIP, QoS and management](../fixtures/captures/eos/services/) includes the unsupported RIP passive form and an older PIM alias. |
| `lab/eos/run.sh campaign-compat` | [Canonicalization and QoS](../fixtures/captures/eos/compat/) checks the expanded hierarchy and captures the outcomes of CLI mode and action checks. |

The last two campaigns retain negative cases. A nonzero result requires review of the sanitized report. Run `python lab/eos/campaign/validate_report.py FILE` to verify recorded commands, status, scopes and typed projection against the fixed plan. An interrupted prompt check establishes no verdict for any skipped child.

## EVPN checkpoint and DHCP selections

- [Autonomous 17.18.5 tracking trial](../fixtures/captures/iosxe/c8000v-track/trial-1.json) accepted all 13 lines and read them back once. The [fixed input](c8000v/track.cfg) has two Ethernet addresses, an unscheduled ICMP operation, its tracking object and primary and backup routes. The guest had no live peers.
- [C8000V 17.18.5 trial 10](../fixtures/captures/iosxe/c8000v-trial-10/result.json) reached the BGP process and timed out waiting for the EVPN prompt. The first 17 commands received matching prompts. No configuration readback, NVE probe or operating session resulted.
- [C8000V 17.18.5 trial 11](../fixtures/captures/iosxe/c8000v-trial-11/result.json) matched 11 Ethernet, loopback and BGP baseline lines. The guest returned to router configuration without entering EVPN. No NVE probes followed.
- [SONiC VS DHCP selections](../fixtures/captures/sonic/campaigns/sonic-dhcp-6/manifest.json) returned all six combined sets of CONFIG_DB rows exactly. The assignments cover explicit addresses, named ranges, port bindings, option 60, circuit ID, and both conditions together. Client leases and hardware handling remain open.
- [Arista cEOSarm-lab 4.35.8M](../fixtures/captures/eos/servers/trial-1.json) returned all four expected scopes, including DHCP defaults, separate address ranges, subnet options and a named RPKI host. This single isolated boot had no DHCP client or RPKI validator.
- [VyOS DHCP and RPKI](../fixtures/captures/vyos/dhcp-rpki/) committed 14 statements and returned the DHCP scope, interface, options and both RPKI caches. The first host-side sanitizer needed a retry in the project environment. No external cache or client was present.

[VyOS DHCP lease trial](vyos/dhcp-lease/) matched all 15 committed commands and completed a client exchange across a guest-only Ethernet bridge. The [record](../fixtures/captures/vyos/dhcp-lease/trial-1/trial.json) includes lease options, client address and route checks and cleanup. DNS lookups, renewal, relay, persistence and RPKI connectivity remain open.

## Ethernet and chassis readbacks

| Image | Observed result | Evidence still needed |
|---|---|---|
| [Autonomous C8000V 17.18.5](../docs/c8000v-servers.md) | Trials 12 and 13 returned the same ten DHCP and Ethernet lines. Their combined checks were incomplete. [Trial 14](../fixtures/captures/iosxe/c8000v-trial-14/) matched all twelve DHCP, Ethernet and RPKI lines after an earlier BGP-only mismatch. | DHCP exchanges, live cache behavior and restart persistence |
| [VyOS DNS forwarding](../fixtures/captures/vyos/dns-probe/trial-1/) | Five settings matched. Two allowed queries to the guest-only DNS upstream succeeded around a blocked out-of-prefix request. | Real resolver integration, DNSSEC, TCP fallback and load |
| [VyOS VLAN 217](vyos/rip_tagged/) | All 25 statements matched. A namespaced RIPv2 peer tested learning, import and export filters, and withdrawal. | An independent router, wire tags, forwarding and authentication |
| [VyOS MACsec recovery](vyos/macsec_recovery/) | After the first incomplete trial, the guest returned 3/3, 0/3 and 3/3 across a peer outage with protected traffic counters before and after. | Physical link, offload, key rollover and fail-closed behavior |
| [SONiC VS chassis](../docs/sonic-chassis.md) | All nine CONFIG_DB projections matched the supplied fields and value types. | Polling, power behavior, topology and actual hardware queues |

[Arista private VLANs](../fixtures/captures/eos/pvlan/) matched six CLI cases. The [combined subset](../fixtures/captures/eos/pvlan/combined-readback.cfg) preserves device command order within each case and uses plan order across cases. The hardware isolation and forwarding checks remain open.

[VyOS edge services](vyos/edge-services/) matched nine committed statements for routed Ethernet, OSPF area selection, interface cost and timers, and DNS forwarding. The [readback](../fixtures/captures/vyos/edge-services/running-readback.set) uses the guest's quoting in candidate order. There was no OSPF peer or live DNS server.

## BGP policy dependencies and IPsec proposals

The [SONiC policy runs](sonic/README.md#scoped-bgp-named-policy-sets-and-operational-controls)
matched 36 CONFIG_DB inputs. Five examples with unresolved policy dependencies
also matched, so the tests verify declarations and address families separately.
The [VyOS group trial](vyos/README.md#ikev2-and-esp-group-readback) matched
all 13 statements on a fresh, signed ISO. The guest had no remote peer.

Catalyst 8000V 17.18.5 [trial 15](../fixtures/captures/iosxe/c8000v-trial-15/result.json)
rejected the first IKEv2 proposal command. Do not infer acceptance from
the successful offline parse. No policy or peer negotiation was tested.

## Segment routing and traffic engineering

- [EOS segment routing](../docs/eos-segment.md) records all three readback attempts, including the two harness mismatches.
- [Autonomous XE traffic engineering](../docs/ios-te.md#catalyst-8000v-171805-observations) records one incomplete boot and a second run with eight matches and eleven rejected commands.
- [VyOS IS-IS segment routing](../docs/vyos-segment.md#isolated-commit-and-readback) covers seven settings on passive Ethernet.
- [SONiC packaged FRR](sonic/segment/) records six parser results for experimental IS-IS SR-MPLS commands.

## Ethernet queues and descriptor rings

- [VyOS NTP over PTP](vyos/ntpptp/) returned four settings including an ordinary server and an encapsulated upstream. No peer was connected.
- [VyOS Ethernet offload](vyos/offload/) returned seven statements on two boots. The second boot showed both IP flowtables and only one of four requested driver flags active.
- [VyOS ring sizes](vyos/rings/) matched configuration and driver queries on two isolated boots.
- [EOS transmit queues](eos/campaign-queues.md) remained unavailable after bounded retries on cEOSarm.
- [SONiC buffer tables](sonic/README.md) have isolated CONFIG_DB readbacks.

### OSPFv3 link controls

The [cEOS command comparisons](eos/README.md#ipv6-ospf-link-controls), [VyOS commit and FRR probe](vyos/README.md#ospfv3-ethernet-and-loopback-controls) and [autonomous XE two-process trial](c8000v/README.md#ospfv3-link-controls) ran separately. See [the per-image findings](../docs/ospfv3.md#what-the-isolated-guests-returned) for differences between accepted input, scoped configuration matches and backend observations.

### Global BGP neighbor controls

The [cEOSarm GTSM comparison](../fixtures/captures/eos/gtsm/trial-1.json) retained three explicit IPv4 maximum hop settings. [Catalyst 8000V 17.18.5](c8000v/README.md#observed-global-neighbor-settings) stopped during the first baseline query. A fresh second trial verified the exact BGP process and neighbor lines, including TTL security, default origination and inbound soft reconfiguration. These trials used isolated guests without an external BGP peer.

## Ethernet source validation and bridging

The [VyOS transit probes](vyos/README.md#dual-stack-source-validation-overrides)
compare positive controls with asymmetric and unrouted UDP sources in
each address family. The [MAC aging](vyos/README.md#linux-bridge-mac-aging)
and [bridge policy](vyos/README.md#bidirectional-bridge-policy) runs
cover learning and software filtering separately. The [Catalyst probe](c8000v/README.md#dual-stack-source-validation)
checks console responses and running configuration on autonomous XE.
The [SONiC ARP plan](sonic/README.md#proxy-and-gratuitous-arp) checks
database fields only. Check for shutdown after failed attempts too. [Offline replay](../docs/recorded-readbacks.md#ethernet-controls-and-live-observations)
requires no image or live device.
