# Isolated image qualification

Only one network OS guest may run at a time. Every local Docker runner must claim the unique name `opennv-rosetta-lab` before it starts. A name collision stops the run. Leave other projects alone. Use a dedicated isolated lab and a separate authorization for a multi-node topology. Never connect a production interface.

| Profile | Image or service | Current evidence |
|---|---|---|
| IOS | [CML IOSv](https://developer.cisco.com/docs/modeling-labs/iosv/) and [IOSvL2](https://developer.cisco.com/docs/modeling-labs/iosvl2/) | External CML tests only |
| IOS XE | [Catalyst 8000V 17.18.5](https://software.cisco.com/download/home/286327102/type/282046477/release/IOSXE-17.18.5) | 8 GB serial QCOW2 verified against Cisco SHA-512. [Initial boot trial](c8000v/) stopped on a terms-text match before CLI verification |
| Managed IOS XE | [Catalyst SD-WAN](https://software.cisco.com/download/home/286327102/type) | Needs cEdge identity, Manager, controller, validator and a compatible lab |
| NX-OS | [Nexus 9300v Lite 10.7(1)](https://software.cisco.com/download/home/286312239/type/282088129/release/10.7%281%29) | QCOW2 verified against Cisco SHA-512. [KVM required by Cisco](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9000v-deployment/n9000v-deployment-workflow-for-kvm-qemu.html) |
| IOS XR | [XRv 9000](https://developer.cisco.com/docs/modeling-labs/2-9/ios-xrv-9000/) or separately licensed [XRd](https://software.cisco.com/download/home/286331236/type/280805694/release/25.4.2) | XRd access requires additional entitlement. XRv 9000 [26.2.2 requires at least 24 GB for vRR](https://www.cisco.com/c/en/us/td/docs/routers/iosxr/release-notes/26xx/cisco-xrv9000-routers-release-notes-2622.html), above the local memory budget |
| EOS | [cEOSarm Lab 4.35.8M](https://www.arista.com/en/support/software-download) | [Five running configuration lines confirmed](../fixtures/captures/eos/). [16 routing lines confirmed](../fixtures/captures/eos/routing/) after troubleshooting |
| SONiC | [Upstream Docker VS](https://github.com/sonic-net/sonic-buildimage/blob/master/platform/vs/README.vsdocker.md) | [28 initial readbacks](../fixtures/captures/sonic/manifest.json) plus [18 exact and two with type differences](../fixtures/captures/sonic/campaigns/sonic-extra-20/manifest.json). Local SHA-256 only, no independent checksum established |
| VyOS | [2026.12.24 rolling generic amd64](https://vyos.io/vyos-rolling-release) | [Eight statements confirmed after commit](../fixtures/captures/vyos/) under QEMU TCG. Live ISO, no reboot test |

These facts describe one local campaign. They are not software support statements. A reference platform supplied by Cisco Modeling Labs is [restricted to its licensed environment](https://developer.cisco.com/docs/modeling-labs/vm-images-for-cml-labs/) unless independent rights are available. Keep all images and credentials outside this repository. Local lab runs are opt-in and separate from CI.

## Confirmed local observations

[Arista cEOSarm](eos/) ran with a private cgroup namespace and container-local cgroup2 mount. The guest needed extra capabilities to initialize its services. The [successful command stream](../fixtures/captures/eos/candidate.txt) is also available as an [indented candidate](../fixtures/captures/eos/candidate.cfg). The [filtered running configuration](../fixtures/captures/eos/running-readback.cfg) confirmed the hostname, loopback, description, /32 and NTP server. Explicit `no shutdown` was omitted. The test keeps this difference and makes no operational state assertion. A separate [BGP attempt](../fixtures/captures/eos/bgp-unavailable.txt) returned an unavailable-command error before a process could be created. The [follow-up trial](../fixtures/captures/eos/routing/) reached the routing agents and confirmed 16 selected lines including BGP configuration after guest-local networking changes. No neighbor, forwarding, time sync or reboot test was performed.

[VyOS](vyos/) booted from a verified live ISO. The candidate changed the hostname, Ethernet description, IPv4 and IPv6 addresses, IPv6 loopback, two static routes and NTP server. All eight survived commit in the same running session. The [candidate](../fixtures/captures/vyos/candidate.set) and [readback](../fixtures/captures/vyos/running-readback.set) retain their separate quoting. Readback includes only the allowlisted commands, arranged in candidate order. The [expected model](../fixtures/captures/vyos/expected.json) is an independent offline assertion. No external peer, packet forwarding, time synchronization, restart or persistent installation was tested.

[SONiC VS](sonic/) used the isolated image’s own `sonic-cfggen` and Redis instance. Each of the 28 non-MACsec research cases in the original batch began with an empty CONFIG_DB and its initialization marker restored. The [captures](../fixtures/captures/sonic/) contain the supplied synthetic rows and the same fields projected from the actual readbacks. This includes both ACL cases. Persistence, schema conformance, service acceptance, forwarding and ASIC programming remain untested. The two MACsec examples contain key placeholders and were excluded. The [second campaign](../fixtures/captures/sonic/campaigns/sonic-extra-20/) compared 20 more fixtures. The syslog port and four LLDP fields returned as strings. All other cases matched exactly. The binary build label `master.1318746-cbd805516` differs from the revision of the offline YANG snapshot.

## Capture requirements

1. Record the source, exact build, architecture, artifact digest, resource limits, mode and interface map. Boot an isolated disposable instance and establish a clean baseline.
2. Send each synthetic line separately. Check CLI errors, commit status and canonical readback. Verify the feature behavior with a separate operational assertion when possible. Record every skipped dependency and rejected line.
3. Keep raw console logs outside the repository. Export only allowlisted lab commands, synthetic addressing, expected model and observed outcome. Exclude password material, usernames, certificates, image download tokens, serial numbers, identifiers and account details. Review the staged diff.
4. Confirm shutdown and container removal by the owned ID before allocating the next guest. If cleanup fails, resolve the leftover container before proceeding.
5. Keep virtual acceptance, control-plane convergence, traffic forwarding and physical testing distinct. A successful commit cannot establish interoperability, scale, hitless upgrade or behavior under faults.

## Hardware qualification

For MACsec record SKU, line card, port, license, peer, supported cipher, key-chain references, SCI, replay policy, MKA role and failure policy. Check encrypted packet counters on both ends, wrong-key behavior, rollover, link recovery and traffic under load in an isolated hardware lab. Never publish CAKs, SAKs or usable secrets. Run similar hardware-specific checks for optics, FEC, speed, PFC, queue scheduling, TCAM, line-card failure, power and timestamp precision.
