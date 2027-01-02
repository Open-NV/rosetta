# Arista cEOS isolated lab

[Static NAT](../../fixtures/captures/eos/nat-static/README.md) covers four interface configuration checks and two traffic trials. All four rules were accepted. The receiver saw no marked traffic during the rounds with NAT active, including traffic outside the configured rules.

[Dynamic EVPN forwarding](vxlan/README.md#learn-and-withdraw-mac-routes-over-bgp) tests the same remote MAC on two VLANs, independent import and export targets, withdrawal and a changed tunnel endpoint.

[Two VXLAN networks](vxlan/README.md) check forwarding and tenant isolation with native EOS and translated Nexus configurations.

[Automatic recovery and guard precedence](../../docs/openconfig-stp.md#can-a-guarded-port-recover-automatically) covers the shared and cause-specific timers, an unexpected filter result and a repeat trial on a fresh guest. Run `python -m lab.batch --eos stp-recovery` and then `python -m lab.batch --eos stp-precedence`.

[The BPDU Guard trial](../../docs/openconfig-stp.md#what-happened-to-traffic) tests an IOS XE port translated for EOS, an explicit exception, inheritance and manual recovery. Run `python -m lab.batch --eos stp-live` with the local image. A single Linux bridge connects only to the private test port inside the guest.

[DCBX and storage traffic priorities](dcbx/README.md) compares switch settings with the LLDP advertisements received at the peer.

[Port-security traffic and MACsec profile trials](ethernet_security/README.md) show how a previously learned address changes the result and which profile settings cEOS returned.

[The restart trial](vlan_restart/README.md) shows how to find unsaved VLAN changes offline. The switch returned to its saved trunk settings and relearned the expected addresses after restart.

[The VLAN traffic trial](vlan_path/README.md) checks delivery and tags across six ports before and after changing the allowed and native VLANs. It also covers access modes omitted from the saved configuration.

Run `bash lab/eos/run.sh acl-icmp` to compare routed traffic and first contact with seven new IPv6 neighbors. The [ICMPv6 trial](../../docs/openconfig-acl.md#does-the-egress-filter-apply-to-the-switch-itself) explains the explicit denial, expected deliveries and offline replay. The launcher uses two private Ethernet links and writes only selected settings and counts to `captures/acl-icmp/observations.json` in the private cache.

See the [ND timer, GRE, SNMP and standard ACL trials](../../docs/eos-access-edge.md) for the fixed input, observed ordering and limits of each test.

## Check link notifications

Use a fresh private directory for each trial. The [four-port test](../../docs/interface-logging.md#which-alerts-arrived-on-arista-eos) needs the local licensed image and a Python environment with Rosetta installed.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh link-alerts
```

The [runner](link/alerts.py) verifies ownership and network isolation. It compares the translated commands with a fixed list before applying them. Inside the guest, two loopback UDP listeners receive traps on port 162 and syslog on port 5514. The guest generates a temporary read-only community for this trial. The container is removed on exit.

The test confirms each port's link state independently and checks the same ports before the change, with the overrides and after rollback. A missing positive control, late link notification or receive error fails the test. Only verified settings and port numbers go into `$ROSETTA_CACHE_DIR/captures/link-alerts/observations.json`. Keep the cache private.

## Read back alert settings

Use `bash lab/eos/run.sh campaign-interface-events` to compare [per-port SNMP traps and logging](../../docs/interface-logging.md) on three isolated Ethernet interfaces. The [saved report](../../fixtures/captures/eos/interface-events/trial-1.json) contains selected settings only.

## Image and isolation

This directory prepares an ARM-native cEOS-lab 4.35.8M Docker runner. It uses `~/Downloads/cEOSarm-lab-4.35.8M.tar.xz` by default. Set `EOS_ARCHIVE_PATH` to use another local path. The runner verifies the adjacent `.sha512sum` file and expected SHA-512 before importing it as `opennv-rosetta-eos:4.35.8M` when the explicit `load` command runs.

The runner creates the container with `--network none`, one CPU, a 3 GiB memory limit with no swap, a private cgroup namespace, and an isolated network namespace. It requests `NET_ADMIN`, `SYS_ADMIN`, `SYS_NICE`, and `SYS_RESOURCE`. The container is not privileged. A container-local tmpfs at `/sys/fs/cgroup` is used to mount cgroup2 inside the private namespace. No Docker socket, host network, host directory or host cgroup path is mounted. Routing mode also needs local TUN/TAP support. Raw serial and process diagnostics stay in private files outside the repository. After verification, the repository capture contains candidate commands, filtered actual running-config lines, and a separate `no shutdown` note.

Containerlab documents launching cEOS with `/sbin/init` and the following environment variables, including `INTFTYPE=eth`, `ETBA=1`, `SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1`, `CEOS=1`, `EOS_PLATFORM=ceoslab`, `container=docker`, `MAPETH0=1`, and `MGMT_INTF=eth0`. Its startup command also passes the values to systemd as `systemd.setenv` arguments. The runner follows that startup pattern. [Containerlab cEOS kind](https://containerlab.dev/manual/kinds/ceos/)

The cEOS guide says releases from 4.32.0F determine cgroup v1 versus v2 automatically, so 4.35.8M is within that documented range. The initial systemd and agent startup hit child-process permission errors. The isolated runner then added `SYS_NICE` and `SYS_RESOURCE`, after which the CLI became available. Docker Desktop or another runtime may still restrict nested systemd and cgroup operations. If init cannot initialize within this boundary, the runner stops and preserves private diagnostics. No host cgroup namespace, host socket or privileged retry is used.

[The WAN MACsec trial](l2_forwarding/README.md) identified a switch-wide EAPoL change, confirmed immediate retirement and recorded which commands the image rejected.

[The detached MACsec profile trial](macsec/README.md) checked how EOS reports permission for unprotected traffic and the secure channel identifier after each change and removal.

## IPv4 address roles

[Six changes on tagged and untagged Ethernet](secondary/README.md) tested secondary additions, removal, primary replacement and restoration. The switch reordered secondary addresses while keeping the expected connected networks.

## DHCP relay address selection

[Five sets of unanswered DHCP requests](smart_relay/README.md) show how global enable, a port override and a return to the global default changed the gateway address seen by the helper.

## Ethernet limits and packet sizes

Start with the [saved results and offline checks](../../docs/eos-ethernet-limits.md). A live repeat requires the licensed image described above, a new private cache for each run and no other active network guest.

1. Run `bash lab/eos/run.sh campaign-ethernet-limits` to check [16 fixed inputs](campaign/ethernet-limits-v1.json). The first trial exited with a mismatch because the device did not retain the single-value debounce spelling. Inspect the saved report before retrying.
2. After the first guest has stopped, run `bash lab/eos/run.sh mtu-path`. The [probe](mtu/probe.py) checks running configuration and operational IP MTU at four stages. The [worker](mtu/worker.py) checks the two private Ethernet pairs, learns their gateway MACs and sends only fixed synthetic packets. The Linux veth pairs start at 9600 so a 1500-byte host limit does not mask the test. Only selected settings and counters are saved in `captures/mtu-path/observations.json` in the private cache.

A completed packet run means the measurements finished. Review the results against the expected forwarding and ICMP counts before accepting a new observation.

## Synthetic CLI readback

The baseline runner starts an interactive `Cli -p 15` session through a PTY and checks the prompt after each command. The verified candidate applies a synthetic hostname, loopback address, and NTP server from the documentation range. It reads back `show running-config`. The assertion checks actual output after removing command echo. Readback retains EOS line order and hierarchy indentation. Candidate input and matched running-config lines are stored separately. The candidate includes `no shutdown`, which EOS omitted from running-config output. A separate capture records the actual rejection of `router bgp 64512` on this cEOS 4.35.8M guest as unavailable on the hardware platform. Only relevant synthetic lines are captured. With Docker's `none` network, external peer services remain unreachable. The checks cover CLI acceptance and configuration readback. A separate peer mode checks one protocol session. The configuration is not saved and disappears when the container is removed.

## Optional routing mode

`lab/eos/run.sh routing` runs a separate routing trial. The routing trial passes only the TUN character device for TAP support and allows writes to IPv4 and IPv6 parameters inside the private network namespace. The enclosing /proc/sys remains read-only. The container still uses Docker's `none` network. Before `/sbin/init`, its private network namespace receives two veth pairs: `eth0` is paired with `labmgmt0`, and `eth1` is paired with `labdata0`. Both peers are created inside the container namespace; neither connects to a host interface or external network. The data peer uses only the documentation prefix `192.0.2.100/30`.

The session configures a loopback, `ip routing`, an IPv4 route, and BGP AS 64512 with router ID `192.0.2.101` and synthetic neighbor `192.0.2.102` in AS 64513. It captures only allowlisted candidate and actual running-config lines under the external cache's `captures/routing/` directory. The peer has no BGP process, so this checks command acceptance and configuration readback only. It does not claim an established BGP session or exchanged routes. Readback confirmed all 16 selected statements on Ethernet1 and Loopback101 and in global and BGP configuration. See [the trial record](../../fixtures/captures/eos/routing/) for the earlier startup failures and limitations.

## Named routing tables

The `static-paths`, `static-traffic`, `rip-tagged`, `rip-tagged-staged` and `rip-tagged-transition` trials create a second routing table. Mounting the IPv4 and IPv6 directories separately left the new namespace’s forwarding settings read-only. Before starting EOS, these five modes instead make the guest's `/proc/sys/net` subtree writable. This covers additional network settings. The enclosing `/proc/sys` stays read-only. The runner checks that only loopback is up, uses Docker networking mode `none` and checks access in a temporary second namespace. It adds no host directory mounts.

Use an isolated lab machine. The [health check](vrf_health.py) samples IPv4 and IPv6 forwarding permissions, protection of kernel hostname and VM swappiness, and routing agent failures. The [static test](../../docs/static-routes.md#what-the-switch-installed) assigns the synthetic IPv6 peer addresses after startup because EOS can disable IPv6 during boot. The [RIP tests](../../fixtures/captures/eos/rip-tagged/) check routes and tagged traffic separately.

Run `bash lab/eos/run.sh static-traffic` to add two private ingress links to the static test. The [worker](static_paths/traffic.py) runs inside the guest and checks all five Ethernet pairs before it sends any probes. It binds only to their synthetic peer ends. Every stage requires direct gateway deliveries before and after the destination probes. A missing control, duplicate delivery, wrong next hop, residual probe from another stage or packet socket drop fails the run. The report retains commands, selected routes and counters. See [how to interpret the measurements](../../docs/static-routes.md#which-network-received-the-packets).

## Optional local BGP peer mode

`lab/eos/run.sh peer` is an opt-in protocol check. It uses the same single ARM64 cEOS container and `--network none` boundary as routing mode. After cEOS is ready and the EOS BGP configuration passes CLI readback, the runner creates `rosetta-peer` inside that guest, moves only the internal veth's `labdata0` end into it, assigns `192.0.2.102/30`, and brings it up. EOS keeps Ethernet1 at `192.0.2.101/30` in its original network namespace. Creating the named namespace after boot avoids relying on `/run/netns` surviving image startup; setup fails closed if `ip netns add` or any link/address check fails. The runner does not add another container or attach a host network.

The helper checks the exact container name, owner label, and network-none mode. It runs the repository worker directly through guest Python inside the peer namespace using `ip netns exec` or `nsenter`. The worker listens for EOS or initiates a connection to the same fixed lab endpoint after a timeout. It uses peer AS 64513 and EOS AS 64512 in the default VRF. It exchanges BGP OPEN and KEEPALIVE messages, advertises only `203.0.113.0/24`, waits for EOS's `198.51.100.0/24` announcement, and withdraws its prefix. The host-side helper queries EOS through `Cli` in the original container namespace and requires the selected peer route to use `192.0.2.102`, the EOS-originated synthetic BGP route to appear, and the peer route to disappear after withdrawal.

Only the targeted synthetic prefix header, peer next-hop, selected-best-path lines, and check metadata are saved in mode-0600 JSON under `~/Library/Caches/opennv-rosetta/eos/peer/`. Raw EOS CLI output is not retained. The [successful trial](../../fixtures/captures/eos/peer/) covers one IPv4 peer and the default VRF. It does not test forwarding, IPv6, policy, multipath, failure convergence, or saved configuration.

The routing-mode investigation is motivated by an [EOS zero-interface BGP report](https://blog.ipspace.net/2025/09/eos-no-interfaces/), which describes routing commands being unavailable when the virtual device has no dataplane interfaces. That report is a hypothesis for this cEOS image, not evidence that this runner will resolve the limitation.

The cEOS kind documentation identifies `Cli -p 15` as the privileged CLI form. Its node implementation uses `Cli -p 15 -c wr` for saving configuration. The runner never invokes `wr`. [Containerlab cEOS management](https://containerlab.dev/manual/kinds/ceos/) · [Containerlab cEOS save command](https://containerlab.dev/cmd/save/)

## Static MAC forwarding

The [static MAC lab](fdb/README.md) includes repeat configuration reads, single-switch frame counts, multicast additions and removal, and explicit link logging overrides.

## Commands

```sh
lab/eos/run.sh help
lab/eos/run.sh verify
lab/eos/run.sh load
lab/eos/run.sh start
lab/eos/run.sh routing
lab/eos/run.sh peer
lab/eos/run.sh campaign
lab/eos/run.sh campaign-access
lab/eos/run.sh campaign-pvlan
lab/eos/run.sh status
lab/eos/run.sh cleanup
```

`verify` reads the local archive and checksum only. `load` imports the archive into Docker with a 20 minute deadline. `start`, `routing`, `campaign` and `peer` refuse any existing container named `opennv-rosetta-lab`, verify that the imported image reports ARM64 architecture, record the created container ID outside the repository, start cEOS with a private cgroup2 mount, and wait up to six minutes for the CLI. `start` runs the baseline synthetic configuration. `routing` runs the veth-backed configuration readback only. `peer` runs that same configuration stage, then sets up the peer namespace and performs the BGP exchange/withdrawal check before cleanup. The [configuration campaign](campaign/) runs a separate set of CLI checks. Private session logs and generated results stay in the external cache. Reviewed synthetic evidence is copied into fixtures. The container is automatically removed by verified ID on success, command errors, timeouts, and handled signals. `status` and manual `cleanup` require the recorded ID to match both the `lab-eos` ownership label and exact container name.

`campaign-access` runs a separate five-case configuration-readback set for sFlow, a MAC ACL with an Ethernet1 ingress binding, Ethernet2 port security, and global plus Ethernet3 802.1X authenticator settings. It adds Ethernet2 and Ethernet3 as internal veths inside the already isolated guest. The campaign has no host uplink, collector, RADIUS service, supplicant, or traffic peer. See the [access campaign notes](campaign/access-v1.json) for per-case source and scope. To run it after the guest slot is available, use `bash lab/eos/run.sh campaign-access`; a sanitized report is written under `~/Library/Caches/opennv-rosetta/eos/captures/campaign/` and can be checked with `python3 lab/eos/campaign/validate_report.py REPORT_PATH`.

For a peer trial, verify the local archive and checksum, import the image if it is not already present, then run:

```sh
lab/eos/run.sh verify
lab/eos/run.sh load   # only if the verified ARM64 image is not already loaded
lab/eos/run.sh peer
```

### Routing features

Use `bash lab/eos/run.sh campaign-routing` with a fresh isolated container.
[Trial one](../../fixtures/captures/eos/routing-features/) confirmed BFD
timer settings and passive IS-IS, with an unexpected prompt during NAT
configuration. The three cases have independent outcomes.

[Trial two](../../fixtures/captures/eos/routing-features/#trial-two) repeated both successful cases. The CLI reported that the NAT profile command was unavailable at the global prompt. No overload command was sent.

### Switching and DHCPv6

[Two isolated trials](../../fixtures/captures/eos/switching-features/)
cover snooping, DAI, IP source guard, DHCPv6 relay and static forwarding.
The VLAN DAI and interface source guard commands returned unavailable.
The routed DHCPv6 case matched five lines. The follow-up matched snooping
on a trunk and both static MAC cases. Forwarding remains untested.

### Private VLAN readbacks

Run `bash lab/eos/run.sh campaign-pvlan` in its own isolated guest. The [six fixed cases](campaign/pvlan-v1.json) use VLAN 310 as the primary, 320 for isolated hosts and 330 for a community. The three local Ethernet ports exercise access membership, secondary trunk settings and explicit egress translation. Each check reads only the listed commands in their expected parent context. A standalone host or VLAN name can match even if secondary configuration failed elsewhere, so inspect every case. The [combined model](../../tests/opennv/test_eos_pvlan_campaign.py) separately checks relationships across stanzas.

These checks use the [EOS VLAN guide](https://www.arista.com/en/um-eos/eos-virtual-lans-vlans). Confirm role-specific hardware support, tag translation and permitted and blocked traffic on the target switch.

### Private VLAN traffic

Run `bash lab/eos/run.sh pvlan-forwarding` on a fresh, isolated guest. The [probe](pvlan_forwarding/probe.py) first sends eight [marked broadcasts](pvlan_forwarding/frames.py) along each of four paths on VLAN 310. It then moves Ethernet2 and Ethernet3 to isolated VLAN 320 and leaves Ethernet4 on 310. It checks the returned commands under each interface, repeats the measurements, removes the VLAN overrides and lab VLANs, then checks traffic again. The probe allows 70 seconds for switching to settle at each stage.

Inspect the resulting `observations.json`. A valid isolation test requires successful before and after controls and matching configuration. During isolation, expect zero frames in both directions between Ethernet2 and Ethernet3 and eight in each direction between Ethernet2 and Ethernet4. The probe saves the counts and reports failure if recovery is incomplete or the observed traffic differs. See the [recorded trials](../../docs/private-vlan.md#ceosarm-4358m-traffic).

### IPv6 OSPF link controls

Run `bash lab/eos/run.sh campaign-ospfv3` with the single lab slot free. The [current eight checks](campaign/ospfv3-v2.json) cover routing, a process and ID, interface addressing and area, cost, priority, network type and timers. Each result describes its own filtered readback. The [original command set](campaign/ospfv3-v1.json) is retained for replay of the [earlier discrepancies](../../fixtures/captures/eos/ospfv3/). See the [observed command spellings](../../docs/ospfv3.md#arista-ceosarm-lab-4358m) before interpreting an accepted command as a configuration match.

## Ethernet RIPv2 route maps

Run `bash lab/eos/run.sh campaign-rip-filters` to check four independent policy definitions and inbound/outbound bindings at global and Ethernet1 scope. The test uses an isolated, shut Ethernet port and takes a separate projection after each case. [Trial 1](../../fixtures/captures/eos/rip-filters/trial-1.json) retained the invalid-input result for an explicit `intf` keyword. [Trial 2](../../fixtures/captures/eos/rip-filters/trial-2.json) matched all nine cases using the port name directly. The [peer trials](rip/README.md) use separate guests and measure routing behavior.

## RADIUS and TACACS+ endpoint order

Run `bash lab/eos/run.sh campaign-aaa` with the single guest slot free. The [fixed plan](campaign/aaa-v1.json) uses synthetic addresses and leaves credentials and login policy untouched. The [cEOSarm 4.35.8M report](../../fixtures/captures/eos/aaa/trial-1.json) contains six scoped matches. Check the group snapshots to see both ports on one TACACS+ address and the RADIUS authentication and accounting port pairs. Only the listed lines were checked. No backend participated.

## Single-switch MLAG settings

Run `bash lab/eos/run.sh campaign-mlag` with no other guest running. The [fixed plan](campaign/mlag-v1.json) configures one private cEOS instance and reads back the effective configuration after each case. [Trial 1](../../fixtures/captures/eos/mlag/trial-1.json) matched all 16 scoped lines on cEOSarm-lab 4.35.8M. The [replay](../../tests/opennv/test_eos_mlag_campaign.py) validates each allowlisted result before combining the five fragments offline. This check leaves peer reachability, heartbeat delivery, convergence, reload, failure recovery and customer traffic untested.

### Campaign provenance

The [AAA record](../../fixtures/captures/eos/aaa/provenance.json) and [MLAG record](../../fixtures/captures/eos/mlag/provenance.json) link each observation time and report digest to its fixed plan and verified archive. The launcher used an existing local image tag. Archive verification alone cannot attest the bytes in the running guest. These trials only measured the documented CLI and readback projections.

## Access and trunk MAC transitions

Run `bash lab/eos/run.sh fdb-context` with the verified cEOSarm image
and a new private cache. The [fixed plan](fdb/context/probe.py) uses
closed veth pairs on Ethernet2 through Ethernet5, with 70 seconds for
the starting state to settle. It preserves both readbacks and synthetic
frame counts for each state before running the offline validator.
The [recorded results](../../docs/static-fdb.md#static-unicast-across-access-and-trunk-ports)
include two removals and an independent unknown destination.

From the repository root, replay the public recording without Docker.

```sh
python lab/eos/fdb/context/verify_report.py fixtures/captures/eos/fdb/context/trial-1/observations.json
python -m pytest -q tests/opennv/test_eos_fdb_transition.py
```

## Static IPv4 BFD over Ethernet

Run `bash lab/eos/run.sh bfd-static` with the pinned local archive and
no other NOS running. The launcher limits the guest to one CPU and
removes it on exit. Only two pairs of private veths carry the measured
traffic. Both synthetic gateways share Ethernet2. Traffic comes from a
sender on Ethernet3. The only change during interruption is silence
from the synthetic BFD peer. Ethernet and the two directly connected
echo responders stay up.

The [probe](bfd/probe.py) stores the accepted commands, an initial
configuration projection, two steady reads per phase and per-window
counters. It verifies the BFD state, both connected prefixes, each
selected route, and delivery and return by destination and gateway.
The [packet engine](../c8000v/bfd_path.py) is shared with the IOS XE
experiment. Only the [transport](bfd/ethernet.py) changes to use
the isolated container links. The private session log stays local.

The separate `bfd-help` mode starts a fresh disposable guest and stores
a small allowlist of command-completion keywords. Empty results may
reflect filtering. The [saved option list](../../fixtures/captures/eos/bfd/options/trial-1/observations.json)
identifies `track bfd` after the route next hop. Check the [lab results](../../docs/bfd.md)
before relying on configuration or forwarding behavior.

## Static BFD variations

Run each variation separately after the previous guest is removed.

- `bash lab/eos/run.sh bfd-auto` omits only the explicit interface neighbor. The route tracking commands and Ethernet timers remain.
- `bash lab/eos/run.sh bfd-distance` keeps the explicit neighbor and sets distance 25 on both tracked primary routes. The floating backup stays at 200.

Use the same checks for all three variants. A mismatch exits nonzero
and keeps the bounded report for review.

## Detached SNMP views

With the lab slot empty, run `bash lab/eos/run.sh views` in a fresh private cache. The [fixed plan](views/probe.py) uses only two synthetic names. It starts with no matching entries, samples the running configuration twice after each change and checks final removal. It never binds a community, user or remote host. Keep the private session log out of source control.

The [recorded results](../../docs/snmp-views.md#what-the-isolated-eos-guest-returned) include one incomplete attempt, one token classification and one eight-phase readback. The original input and observed spelling are both tested.

## Static client protection

Run `bash lab/eos/run.sh source-guard` with a fresh external `ROSETTA_CACHE_DIR` and no other network OS running. The guest has no network attachments. The probe sets up Ethernet1 and VLAN 231, enables snooping with Option 82, switches to bridging and submits the fixed synthetic binding. It checks the DAI VLAN, source guard and trust commands independently. For each accepted change it compares two readbacks, then undoes the changes in reverse order. Switching from bridging to plain snooping restores the prior mode.

The trunk phase starts only after rollback. It checks the precise VLAN database and allowed list before trying direct bridging, filtering, an exemption and a binding over VLANs 231, 232 and 239. An interface exemption is attempted only if the global command is rejected. Guest removal discards the trunk setup. A completed run can contain explicit CLI rejections. Keep the session log private. See [results and limitations](../../docs/static-source-protection.md).

## Local gNMI and declaration checks

Use `bash lab/eos/run.sh telemetry` from the repository root after loading the image. This mode needs Go with the dependencies pinned in [go.mod](telemetry/client/go.mod) and [go.sum](telemetry/client/go.sum). The host builds a static Linux arm64 client before starting a guest. To test the client logic separately, enter `lab/eos/telemetry/client` and run `go test ./...`. On macOS with an older Go linker use `go test -ldflags=-linkmode=external ./...`.

The client subscribes over loopback only. The runner changes and restores a synthetic description via the CLI. A temporary read-only operator credential goes through standard input, stays out of the output files and is removed before teardown. Never expose the plaintext lab listener outside the guest. The client makes no Set requests. A completed run can include failed subscriptions. Inspect [individual results](../../docs/telemetry.md#what-the-switch-reported).

After cleanup, `bash lab/eos/run.sh hierarchy` checks the file and flash targets and whether a named repository opens its own submode. It uses a reserved invalid hostname. It never invokes package installation, file transfer or a guest VM. Both modes save selected configuration paths, command outcomes and counts of unrecognized lines. Check both reads and their parent scopes before accepting a result.

Run `bash lab/eos/run.sh repo-update` separately to try `type yum` on its own and compare the URL and label before and after restoration. The flash target is used only to inspect the available subcommands.

## Ethernet pause readback

Run `bash lab/eos/run.sh acl-portable` to replay the [translated dual-stack access lists](../../docs/openconfig-acl.md). The isolated guest displays service names for an unbound list, removes it and applies the translated lists on a private routed Ethernet1. It retains the selected configuration and the port spellings in `captures/acl-portable/observations.json`. This trial checks configuration only.

Run `bash lab/eos/run.sh pause-priority` to compare both orders of the [PFC settings](../../docs/pfc.md) on a fresh Ethernet1. Every reading must contain the test description. Only selected settings and results go into `captures/pause-priority/observations.json` in the private cache.

Run `bash lab/eos/run.sh pause-link` on an isolated guest to replay [the translated and native pause settings](../../docs/ethernet-pause.md). The test keeps Ethernet1 on the private veth and sends only zero-time resume frames. Check the operating modes and counters independently of the saved configuration. The runner writes selected observations under `captures/pause-link` in the private cache.

## Dual-stack access list traffic

With the local image prepared, run `bash lab/eos/run.sh acl-traffic` using a fresh private `ROSETTA_CACHE_DIR`. The [test instructions and saved results](../../docs/openconfig-acl.md#repeat-the-live-trials) explain the port directions, expected packets and offline replay. Check the replay exit code before treating the observation as complete.
