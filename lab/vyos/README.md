# VyOS live ISO lab

This lab boots the official VyOS rolling AMD64 live ISO with `qemu-system-x86_64` TCG inside an ARM64 Debian Docker container. It exercises configuration through the VyOS serial CLI and records a small, allowlisted running-config readback.

The [staged configuration and access trials](commit_review/README.md) compare discard and commit, dual-stack input rules, SNMP metadata, SRv6, role declarations, failed VPN commits and foreground monitor startup.

The [packet capture trial](../../docs/vyos-monitor-traffic.md#test-with-synthetic-traffic) checks foreground and saved filters with synthetic traffic inside the guest.

For Ethernet aggregation, see [802.3ad and a Linux peer](lacp/README.md) and the [active-backup traffic test](failover/README.md). Each runs in a separate boot.

See the [isolated EVPN bond trial](evpnbond/README.md) for the mode, physical member, numeric segment ID, system MAC and designated forwarder preference.

The [nested configuration lab](brace/) captured seven settings in both configuration views after commit. The third guest completed after two earlier timeouts.

[NTP settings and service recovery](../../docs/vyos-ntp.md) checks the saved configuration, the time service and what happens when each timestamp setting is removed.

See [the two-link RIPv2 experiment](rip_horizon/) for the split horizon and poison reverse test on a signed guest.

## Requirements

- macOS with Python 3, Docker Desktop, and `curl`
- At least 3 GiB available to the Docker daemon for the lab container
- An interactive terminal for the hidden VyOS live-console password prompt

QEMU, `expect`, and `minisign` are installed in the Debian lab image. Nothing installs these tools on the host.

## Run

From the Rosetta repository root run

```sh
./lab/vyos/run.sh
```

The runner downloads the pinned ISO and detached signature into `~/Library/Caches/opennv-rosetta/` if they are missing. It verifies the pinned SHA-256 and signature with the [official VyOS rolling key](https://vyos.io/vyos-rolling-release) before starting QEMU. The password prompt is hidden. The runner stores the entered value in a mode-0600 temporary file in a mode-0700 scratch directory and deletes it after the run.

The lab uses the fixed container name `opennv-rosetta-lab` and refuses to replace an existing container with that name. The container has a 1 CPU limit, a 3 GiB memory limit, a read-only root filesystem, no Docker network, and no host devices or elevated privileges. The guest has one vCPU and 2 GiB RAM. Its single QEMU NIC is connected only to an internal QEMU hub with no host uplink. The guest and host runners both enforce timeouts. Cleanup targets the container ID created by that run.

The serial transcript is suppressed from host terminal output and written under the private scratch directory. The successful flow extracts only the eight expected statements from the operational `show configuration commands | match ...` response. It then removes the raw transcript. Failed runs may leave a private mode-0600 transcript in the cache scratch directory for diagnosis. It is never written under the repository.

The [two-commit campaign](README-extra.md) extends this lab with routing, policy and service commands and preserves a real rejected firewall setting.

## Independent policy campaign

After other network OS guests are finished, run the policy-only campaign from the repository root:

```sh
./lab/vyos/run-policy.sh
```

This starts a fresh VyOS live ISO guest under the same fixed-container refusal, CPU and memory limits, network isolation, read-only ISO mount, private scratch directory, hidden password prompt, bounded runner, and owned-container cleanup described above. It uses the already cached and pinned ISO when present and verifies its signature and SHA-256 before QEMU starts. The candidate is preflighted offline before the runner proceeds.

The campaign applies 34 dual-stack prefix-list, community-list, AS-path-list, and route-map statements in one commit. The route maps are not attached to BGP peers, and the policy sets do not create routes or traffic. Policy and OSPFv3 use the same phase-gated Expect runner and sanitizer, with literal per-phase candidate paths, markers, and exact statement counts. Sanitization requires every candidate statement exactly once in the running-config readback. Sanitized results are written under `.lab-cache/vyos-policy/<run-id>/`; the raw serial transcript stays in the private cache scratch directory on failure and is removed after successful sanitization. `run-vyos-policy.exp` and `sanitize-policy-capture.py` remain compatibility entrypoints for policy. The existing `run.sh extra` two-phase campaign remains separate.

A fresh run on 2026-12-27 booted VyOS `2026.12.24-0014-rolling` from the signature-verified ISO. All 34 candidate statements matched the committed running-config readback. The candidate and readback parse to the same typed model, and the model round-trips through the renderer. The saved sanitized evidence is in [fixtures/captures/vyos/policy](../../fixtures/captures/vyos/policy/); the live ISO configuration was not installed or saved across reboot.

Offline candidate, source references, and expected typed model are in [fixtures/captures/vyos/policy](../../fixtures/captures/vyos/policy/). The synthetic console and readback failure tests are in `tests/opennv/test_vyos_campaign.py`.

## OSPFv3 readback campaign

Run the fresh IPv6-only candidate from the repository root with:

```sh
./lab/vyos/run.sh ospfv3
```

This mode reuses the pinned, signature-verified rolling live ISO and the isolated one-vCPU, 2 GiB QEMU guest inside a one-CPU, 3 GiB container with Docker networking disabled and an internal QEMU hub only. It configures documentation-only IPv6 addresses on `eth0` and `lo`, OSPFv3 router ID `192.0.2.19`, area `0`, and interface cost `30` on `eth0`. There is no peer, IPv4 interface address, route redistribution, or area summarization. The candidate is preflighted against the pinned VyOS paths and typed model before a guest starts. Sanitization accepts only a complete, exact five-line running-config readback from the pinned release and removes the raw transcript after success. The guest configuration is not installed or saved across reboot.

The candidate, source, expected typed model, and sanitized live evidence are in [fixtures/captures/vyos/ospfv3](../../fixtures/captures/vyos/ospfv3/). The official rolling guide's interface-cost prose names `ipv6 cost`, while its OSPFv3 configuration example uses `cost`; this candidate follows the pinned path model and uses the example's `cost` leaf. A live run confirmed all five statements after commit. VyOS quotes scalar values in its running-config output; typed parsing confirms that readback matches the candidate.

The fresh run used the signature-verified `2026.12.24-0014-rolling` ISO. Sanitization confirmed the commit and exact five-statement readback. The configuration was not installed or saved across reboot. The offline frozen evidence checks are in `tests/opennv/test_vyos_ospfv3_campaign.py`.

## Policy-based routing readback campaign

Run `./lab/vyos/run.sh pbr` for the isolated dual-stack PBR candidate. It adds documentation-only addresses to `eth0`, applies separate IPv4 and IPv6 source-prefix rules selecting table 100 or `main`, and attaches both policies to `eth0`. It creates no route table, next hop, second interface, external connection, or traffic. The exact pinned-path candidate and synthetic console/readback checks are documented in [the PBR mode](pbr/README.md). Sanitized run output is kept under `.lab-cache/vyos-pbr`; no live run is claimed here.

Run `./lab/vyos/run.sh metric` for the fixed eight-variant route-map metric campaign. Each variant is an unattached route map. If the CLI rejects a metric, the runner skips its permit command and continues with the remaining variants. See [the metric mode](metric/README.md) for the exact plan, strict readback scope, and preflight command. Readback does not assert routing or RTT behavior.

## VXLAN and EVPN readback campaign

Run `./lab/vyos/run.sh fabric` for a fixed VXLAN/EVPN configuration readback. The plan assigns a documentation-prefix address to the isolated `eth0` underlay, sets generic BGP system ASN, configures one external-control-plane VXLAN SVD with VLAN 110 mapped to VNI 10110, and adds a matching BGP EVPN VNI with an explicit RD and import/export route target. It also enables advertise-all-VNI and head-end replication. No BGP peer is configured, no route exchange or overlay forwarding is asserted, and the candidate is not installed across reboot. The mode performs the pinned-path and typed projection preflight before launching the guest, then sanitizes only the exact 11-command readback into a private local capture directory.

The candidate follows the [VyOS VXLAN guide](https://docs.vyos.io/en/rolling/configuration/interfaces/vxlan.html) and the [VyOS L3VPN EVPN example](https://docs.vyos.io/en/rolling/configexamples/autotest/L3VPN_EVPN/L3VPN_EVPN.html). Check the target release, BGP peer setup, underlay reachability, bridge/VLAN design, and VNI agreement before use on another topology.

## Evidence

The latest successful capture is in [fixtures/captures/vyos](../../fixtures/captures/vyos/).

- `candidate.set` — commands entered in order
- `running-readback.set` — the matching statements returned by VyOS after commit
- `provenance.json` — guest version, ISO provenance, SHA-256, limits, and readback details
- `vyos-iso.sha256` — ISO digest
- `vyos-iso-verification.txt` — signature verification result

The capture uses VyOS `2026.12.24-0014-rolling`. The ISO SHA-256 is `ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7`. The guest booted from live media. Its `commit` was confirmed by readback, but the configuration was not installed or saved across reboot.

TCG makes this noticeably slower than native virtualization. With the current Docker Desktop ARM host, the observed boot takes several minutes and the isolated NIC emits transmit-queue watchdog messages in the absence of a peer.

## Additional isolated trials

The [BGP peer group and redistribution trial](../../docs/vyos-bgp-redistribution.md) checks a policy used for both neighbor import and static redistribution.

[Bridge VLANs](bridgevlans/README.md) covers one native member and one tagged trunk, two routed VLAN interfaces, STP, MTU and an administratively disabled second bridge. This is a separate run from the EVPN bond trial.

- [BGP peer controls](README-bgp.md) checks 15 commands against a committed dual-stack configuration.
- [VPN settings](vpn_policy/) covers disabled WireGuard, OpenVPN with temporary credentials and standalone IPsec remote-access pools.
- [MACsec configuration changes](macsec_policy/) reads the public settings after changes to priority, addressing, description, MTU and replay window, then checks restoration.
- [MACsec software traffic](macsec/) verifies the MKA channel and encrypted traffic counters with one namespace peer. This phase has no raw console capture.
- [NAT44 forwarding](nat44/) checks masquerade, an adjacent unmatched address and port translation. [Source exemptions](nat44_exempt/) and [TCP and UDP port boundaries](nat44_ports/) test rule order on the same two private LANs.

### BFD and IS-IS

Run `./lab/vyos/run.sh igp` for the [21-statement candidate](../../fixtures/captures/vyos/igp/).
The runner checks an initial configuration, applies one candidate, commits and
compares the stored commands. Missing or unexpected protocol and target-interface
changes fail the test. An unchanged boot-generated hardware address stays private.
A successful result establishes configuration readback only. Verifying protocol
state requires a peer and a separate failure test.

The [first trial](../../fixtures/captures/vyos/igp/#first-trial) failed BFD
commit validation for a missing IPv6 source address. After correction,
[trial two](../../fixtures/captures/vyos/igp/#second-trial) matched all
21 statements. Both inputs remain in the regression suite.

### IPv4 GRE

The [GRE trial](gre/) uses two isolated guest ports, a VyOS tunnel and
a Linux namespace peer. Run `./lab/vyos/run.sh gre` to test configuration
readback and six echo exchanges inside the guest.

[Trial 1](gre/#captured-trial-1) matched the five committed statements and all six echo exchanges. Both pairs of tunnel counters agreed.

### Unicast VXLAN

The [VXLAN packet trial](vxlan/) binds each set of pings to an inner
interface after checking both VTEPs. Run `./lab/vyos/run.sh vxlan` for
the six-command scenario. The earlier [fabric readback](../../fixtures/captures/vyos/fabric/)
covers a separate, externally controlled VXLAN device.

### Edge services phase

`./lab/vyos/run.sh edge-services` runs the bounded, offline VyOS configuration phase for one Ethernet interface. The fixed candidate configures a local synthetic IPv4 address, OSPFv2 area 0 network and interface timers/cost, and DNS forwarding restricted to a documentation-prefix client range with a synthetic upstream. The listener uses the configured local address. The runner validates every candidate path and typed round trip before starting the signed live ISO.

The capture sanitizer requires all nine candidate statements in the committed readback, verifies the initial interface identity, rejects additional protocol or DNS rows, and removes the private console transcript on success. This phase checks configuration acceptance and readback. It makes no claim about OSPF adjacency or DNS resolution.

The [DNS forwarding probe](dns_probe/) exercises an isolated responder,
a permitted source before and after an out-of-prefix request, and exact
committed settings under a temporary Ethernet bridge. See the
[trial archive](../../fixtures/captures/vyos/dns-probe/trial-1/).

## Management VRF and IPv6 neighbor discovery readback

Run `./lab/vyos/run.sh mgmt` for a single fixed candidate on the signed `2026.12.24-0014-rolling` live ISO. It assigns the isolated `eth0` interface to a management VRF, gives it RFC 5737 and RFC 3849 addresses, configures one IPv4 and one IPv6 VRF static route, binds SSH to the VRF and one local IPv4 address, and configures IPv6 DAD plus router advertisements for the documentation `/64`. The advertised router lifetime is zero, so the candidate does not ask hosts to install this interface as their default router. System IPv4 and IPv6 forwarding are disabled.

The preflight checks every command against the pinned VyOS path catalog and requires a typed configuration round trip. The guest runner uses the existing one-vCPU signed live ISO, one isolated QEMU hub with no host uplink, private temporary files and exact phase markers. Sanitization requires all 17 statements from the fixed candidate, rejects any additional scoped management, SSH, RA, interface or forwarding statement, and exports only the allowlisted readback and image provenance. No SSH connection, gateway reachability, RA packet, neighbor state, forwarding behavior or VRF binding of the RA daemon is asserted.

The syntax references are the [VyOS VRF guide](https://docs.vyos.io/en/rolling/configuration/vrf/), [static route guide](https://docs.vyos.io/en/rolling/configuration/protocols/static.html), [SSH guide](https://docs.vyos.io/en/rolling/configuration/service/ssh.html), [Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html), and [router advertisement guide](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html).

[Management trial 1](../../fixtures/captures/vyos/mgmt/provenance.json) confirmed all 17 statements after commit. The [sanitized projection](../../fixtures/captures/vyos/mgmt/running-readback.set) retains observed quoting in candidate order. Both inputs parse to the same model. See [management routing and discovery](../../docs/vyos-management.md) for the modeled constraints.


[Trial 2](../../fixtures/captures/vyos/mgmt/trial-2/provenance.json) repeated the candidate in a fresh guest. The first trial compared the selected interface and VRF only. The repeat expanded rejection to any extra Ethernet interface, VRF or static route. After eight seconds it checked the exact IPv4 and IPv6 prefixes in kernel table 1001 and the main table. Each prefix had one expected next hop on eth0 in table 1001 and no exact entry in the main table. Both global forwarding settings were zero. One IPv4 TCP socket listened on the configured address and port 22. The checks store booleans only. A mismatch remains false in the evidence and a malformed or missing response fails capture.

## Platform prerequisites

The [update, REST and container trials](platform.md) isolate configuration prerequisites on fresh guests.

## NTP transport

The [NTP over PTP phase](ntpptp/) checks ordinary and encapsulated upstream settings together on a private hub. There is no external peer or timing measurement.

## Packet offload and software flowtables

The [offload campaign](offload/) checks seven statements, effective driver flags and kernel ingress tables on an isolated Ethernet link. See the [observed driver mismatch](../../docs/vyos-offload.md) before using these results.

## Ethernet edge controls

Run each named phase separately. Wait for its process to finish and confirm the owned lab container was removed before starting another. Each uses the signed live image with a single isolated Ethernet interface. The launcher checks the pinned paths and typed round trip before boot. The sanitizer compares all candidate statements, rejects extra scoped Ethernet, NAT and firewall lines, and records only the approved projection in candidate order. An unchanged boot MAC is excluded from the export. Replaying the tests needs no ISO.

| Command | Observations | Open checks |
|---|---|---|
| `./lab/vyos/run.sh nat64` | [7 statements](../../fixtures/captures/vyos/nat64/running-readback.set) including the translation prefix, pool, ports and protocols | DNS64, actual translation, ICMP errors, fragmentation, exhaustion, return traffic |
| `./lab/vyos/run.sh cgnat` | [9 statements](../../fixtures/captures/vyos/cgnat/running-readback.set) including the subscriber limit and logging | Allocation boundaries, port reuse, log delivery, subscriber isolation, failover |
| `./lab/vyos/run.sh filter` | [12 statements](../../fixtures/captures/vyos/filter/running-readback.set) including the input policy, connection state, source-based ICMP rate and numeric DSCP | Live input traffic, established sessions, implicit burst, transit classification, forwarding and packet marking |

The [NAT64 and CGNAT model](../../docs/vyos-nat64-cgnat.md) explains the address, port and capacity checks. The [regression suite](../../tests/opennv/test_vyos_edge_controls.py) includes malformed captures and deliberate changes to the translation settings. The guest is disposable. No settings are installed on the host or persisted across reboot.

## IKEv2 and ESP group readback

Run `./lab/vyos/run.sh ipsec` with the verified rolling ISO and the shared
guest slot free. The [candidate](ipsec/candidate.set) configures a hostname,
an isolated Ethernet interface and two named proposal groups. The harness
compares the 13 statements after commit, rejects unexpected IPsec settings
and discards the raw transcript. The [recorded result](../../fixtures/captures/vyos/ipsec/provenance.json)
covers configuration acceptance. Peer negotiation, traffic, route selection
and persistence after a reboot remain untested.

## OSPFv3 Ethernet and loopback controls

Run `./lab/vyos/run.sh v3links` with the verified rolling ISO and the shared guest slot free. The [candidate](v3links/candidate.set) configures an Ethernet link in area zero and a passive loopback. The [published trial](../../fixtures/captures/vyos/v3links/) includes the sixteen committed settings and a separate, scoped FRR observation. The [replay tests](../../tests/opennv/test_vyos_v3links.py) check the capture filter. Compare the [two views](../../docs/ospfv3.md#vyos-20261224-0014-rolling) separately when qualifying a new build. Reboot, adjacency and transit traffic need additional trials.

## Login backend configuration

Use [separate isolated boot sessions](aaa/README.md) for `lab/vyos/run.sh aaa` and `lab/vyos/run.sh aaa-radius`. Each starts with an empty scoped configuration. End the first guest before starting the second. The two plans exercise commit validation and non-secret readback only.

## Local monitoring

Run `sh lab/vyos/run.sh monitoring` with the verified live ISO and the lab idle.
The launcher checks the [sealed plan](../../fixtures/captures/vyos/monitoring/candidate.set)
before boot and again before staging. The run makes one commit and compares
the scoped initial configuration with `show configuration commands` afterward.
An existing monitoring setting or any additional, missing or duplicate row fails the check.

On 2026.12.24-0014 rolling, [all three rows](../../fixtures/captures/vyos/monitoring/running-readback.set)
matched after quote normalization. The exporter was configured on `127.0.0.1`
port `9102`. The selected event was a link change. This exercise did not query
the listener, cause a link transition or verify delivery. The [trial hashes](../../fixtures/captures/vyos/monitoring/trial-1.json)
and [guest record](../../fixtures/captures/vyos/monitoring/provenance.json)
identify the inputs and sanitized outputs. The guest was shut down after readback.

## Connection tracking sizes

Run `sh lab/vyos/run.sh conntrack` with the lab idle. The preflight and staged
input check both require the same [three sizing commands](../../fixtures/captures/vyos/conntrack/candidate.set).
A fresh signed live ISO must start without an overlapping system conntrack
configuration. The sanitizer allows only the three selected rows and rejects
additional connection tracking configuration.

The [December 24 rolling build](../../fixtures/captures/vyos/conntrack/provenance.json)
returned all [three settings](../../fixtures/captures/vyos/conntrack/running-readback.set)
after commit. The [trial hashes](../../fixtures/captures/vyos/conntrack/trial-1.json)
include the candidate and both sanitized outputs. No traffic was sent.
The readback does not show actual kernel allocation, sustained connections,
memory pressure or persistence. See [resource controls](../../docs/resource-controls.md).

## Source validation on two isolated links

Run `bash lab/vyos/run.sh urpf` from the repository root with the signed
rolling image and the local virtual environment prepared. The launcher
checks all three fixed [inputs](urpf/) before boot and prompts locally.
There is no host uplink. A single guest applies strict, loose, disable
and strict again on eth0, retaining eth1 as the receiver-facing port.
The [measurement description](../../docs/urpf.md#dual-stack-transit-trial)
includes the routing controls. Only reviewed set lines reconstructed
from exact token and quote checks and the bounded counts leave the
guest. A trial can match only after the final controls, cleanup and a
successful guest exit. The sanitized files land in
`.lab-cache/vyos-urpf/`. Review their run and artifact hashes before
adding them to source control.

## Linux bridge MAC aging

Run `bash lab/vyos/run.sh bridgeaging` with the same signed ISO. The
[experiment](bridgeaging/README.md) requires four isolated Ethernet adapters
and uses two namespace peers. Only fixed milestones, approved quote
positions, kernel clock values, FDB presence and elapsed time are retained.
The two linked bridges have one member each. The third bridge is a timer
control. Review a trial under `.lab-cache/vyos-bridgeaging/` against the
[observed results](../../docs/vyos-mac-learning.md#linux-bridge-observations).

## Dual-stack source-validation overrides

Run `bash lab/vyos/run.sh rpfpolicy` against the pinned live ISO after all
other network guests have stopped. The [policy matrix](rpfpolicy/probe.py)
uses the same four-interface transit topology as the [interface-only
test](urpf/). Compare the global and port settings in all four commits.
Each family includes connected-source controls before and after an
asymmetric and an unrouted source. The [decoder](rpfpolicy/report.py)
checks the measured counts independently for IPv4 and IPv6. Review the
private trial and the four set files under `.lab-cache/vyos-rpfpolicy/`.
A mismatch is retained even when all commits succeed.

## Bidirectional bridge policy

Run `bash lab/vyos/run.sh bridgepolicy` on a fresh instance of the same
ISO. The [input](bridgepolicy/candidate.set) configures br70 with two
members. The endpoints stay in separate namespaces on guest-only
Ethernet segments. The [probe](bridgepolicy/probe.py) checks both ARP
paths and tests two port pairs per direction between positive controls.
It requests the four bridge rule counters after each direction. A
missing counter cannot be taken as a zero count. See the
[report contract](bridgepolicy/report.py) and review the sanitized
trial and matching set commands under `.lab-cache/vyos-bridgepolicy/`.
This experiment cannot qualify a physical switch or dynamic source
binding enforcement.