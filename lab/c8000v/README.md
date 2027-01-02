# Catalyst 8000V isolated serial lab

## Subnet NAT traffic

Use the licensed image and local setup below. The [candidate](subnet-nat.cfg) maps the /26 that begins at `192.0.2.64` to the /26 that begins at `203.0.113.128`. One isolated router connects the two simulated Ethernet links. The WAN peer sends frames directly to the router's MAC address. Expect about 20 minutes for an emulated boot on the original test machine.

From the repository root, first check the [ten expected decisions](../../examples/iosxe-subnet-nat-flows.json) locally. Then use a fresh external cache for the router.

```sh
rosetta check-nat iosxe lab/c8000v/subnet-nat.cfg --flows examples/iosxe-subnet-nat-flows.json
export ROSETTA_CACHE_DIR="$(mktemp -d)"
lab/c8000v/run.sh build
lab/c8000v/run.sh subnet-nat
```

The [peer](subnet_nat_peer.py) confirms five neighbors by ARP. The two inside hosts share UDP ports and answer in reverse order. Each host also receives an independent inbound request. TCP clients on opposite sides complete a handshake, send data and verify a response. The controls check the two private addresses just outside the mapping for untranslated delivery and watch for traffic addressed just outside the public block. The router has no default route in this trial. A silent control cannot establish an access policy.

The host checks the selected running configuration, including the two link alert overrides, before accepting a matching [packet report](replay_subnet_nat.py). The [recorded trial](../../fixtures/captures/iosxe/c8000v-subnet-nat/README.md) shows the results on IOS XE 17.18.5. Replay the saved observations with the following command.

```sh
python -m lab.c8000v.replay_subnet_nat "$ROSETTA_CACHE_DIR/captures/c8000v-readback-verified.txt" "$ROSETTA_CACHE_DIR/captures/subnet-nat.json"
```

## Static network NAT

With the licensed image below and Rosetta installed, use a fresh external cache and run these commands from the repository root.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
lab/c8000v/run.sh build
lab/c8000v/run.sh nat-subnets
python -m lab.c8000v.replay_nat_subnets "$ROSETTA_CACHE_DIR/captures/c8000v-nat-subnets.psv"
```

The [plan](nat-subnets.psv) checks four forms of `ip nat inside source static network`. The runner checks an empty baseline and saves two consecutive readings. The separate replay command checks [the expected results](../../fixtures/captures/iosxe/c8000v-nat-subnets/README.md), including one rejected input. It fails if a previously rejected command starts returning or a saved rule changes. Confirm traffic separately. This trial uses no attached network or live peers.

## Direct BGP neighbor prefix-list readback

Use a fresh `ROSETTA_CACHE_DIR` and the licensed image described below. From the repository root, with Rosetta installed, run

```sh
lab/c8000v/run.sh build
lab/c8000v/run.sh bgp-direct-filters
python -m lab.c8000v.replay_direct_filters "$ROSETTA_CACHE_DIR/captures/c8000v-bgp-direct-filters.psv"
```

The [candidate](bgp-direct-filters.cfg) has separate inbound and outbound lists on a global IPv4 peer and a BLUE VRF IPv6 peer. The runner compares [20 selected settings](bgp-direct-filters.psv) in their parent sections across two readings of the running configuration. Replay reconstructs those lines, adds section endings, checks the regenerated configuration and tests ten route decisions offline. No peer connects in this test.

The direct filter mode silences unsolicited console logging for this disposable boot. It takes up to five readings to find two consecutive, complete matches. Replay rejects any missing or changed selection in the final pair. The [two trials](../../fixtures/captures/iosxe/c8000v-bgp-direct-filters/README.md) include one incomplete result.

## Combined edge configuration

The **edge** test checks [one Ethernet configuration](edge.cfg) in a single isolated boot. It combines inside and outside NAT roles, a named access list, interface overload, two port forwards, a default route and an inbound route map on one of two BGP peers. It also disables link traps on one port and link logging on the other.

Run `lab/c8000v/run.sh build` followed by `lab/c8000v/run.sh edge` using the licensed image below and a fresh `ROSETTA_CACHE_DIR`. Check the filtered result with `python -m lab.c8000v.replay_edge "$ROSETTA_CACHE_DIR/captures/c8000v-readback-verified.txt"` from the repository root. The replay checks 24 selected lines and their placement. The two `no shutdown` inputs are outside the comparison. A match cannot establish BGP, prove packet translation or confirm which events a receiver sees.

## Check NAT with isolated traffic

The optional `edge-traffic` mode runs the same edge configuration and checks its saved settings before sending traffic. Run from the repository root with the project environment active and the licensed image available locally.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
lab/c8000v/run.sh build
lab/c8000v/run.sh edge-traffic
```

One disposable router connects to two private QEMU Ethernet links inside a container with external networking disabled. The lab adds fixed ARP entries for the five synthetic endpoints after reading the configuration. It sends no traffic to production devices. The [peer program](edge_peer.py) tests these cases.

- Two LAN addresses use the same UDP source port, 45000, toward one WAN service. The peer observes the assigned public ports and replies in reverse order. Each reply must reach the original client.
- TCP and UDP traffic sent to the WAN address on port 8443 must reach separate LAN hosts on port 443. TCP includes a handshake, data and a reply. UDP includes a request and a reply.
- A marked UDP datagram to 8444 must stay off the LAN during a three-second window. Another UDP request to 8443 must then arrive. This checks the particular mapping and observation window only.

The runner checks both the returned configuration and traffic observations before reporting success. Replay them offline using the same Python environment.

```sh
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_edge "$cap/c8000v-readback-verified.txt" --traffic "$cap/edge-traffic.json"
```

The report links the observations to the filtered configuration by its SHA-256 hash. It contains the two learned ports, test order and digests of matched datagrams. Replay reconstructs the expected headers and payloads. The check verifies IPv4 and transport checksums before excluding variable IP identifiers, IPv4 header checksums and Ethernet padding from the digests. No raw frames or complete console logs enter the report. An interrupted run can leave a partial report that fails replay. Use a fresh directory on the next run.

## Check static servers and outbound clients together

Use the [mixed configuration](vrf-mixed.cfg) and [offline expectations](../../examples/iosxe-nat-vrf-mixed-flows.json) first. Then repeat the packet test with a locally licensed image.

```sh
rosetta check-nat iosxe lab/c8000v/vrf-mixed.cfg --flows examples/iosxe-nat-vrf-mixed-flows.json
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-mixed
```

The fixed candidate gives both customers a server at `192.0.2.21`, an outbound client at `192.0.2.128` and a comparison host at `192.0.2.127`. The two server addresses have distinct static translations. Both clients use the same private UDP port and the same remote service. Their public ports on GigabitEthernet2 must be different. The ACL includes the client and excludes the comparison host.

The isolated peer first verifies each IP and MAC binding, including the VLAN tag. It opens the two outbound sessions while requesting each published service from outside. It checks each reply, sends the two probes excluded by the ACL, and uses both existing sessions again. Each excluded probe must either arrive with its original source address or produce no delivery during the three-second window. The saved result distinguishes those outcomes. An unexpected translation fails the run.

In the [recorded trial](../../fixtures/captures/iosxe/c8000v-vrf-mixed/README.md) both excluded packets crossed the WAN with their original source address. Replay the filtered commands and traffic report from that boot together.

```sh
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_mixed "$cap/c8000v-readback-verified.txt" "$cap/vrf-mixed.json"
```

## Check a port forward between two filters

The [edge-filter configuration](edge-filter.cfg) publishes UDP port 8443 on the WAN as port 443 on the inside server. The WAN input list targets the public destination. The server output list targets the translated destination. For this experiment only, each list denies one distinct source port and permits the rest. Use the isolated lab with a licensed image. The runner temporarily removes each filter.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh edge-filter
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_edge_filter "$cap/c8000v-readback-verified.txt" "$cap/edge-filter.json"
```

The runner checks both interface directions with `show ip interface` before each round. The [packet observer](edge_filter_peer.py) sends a different marker in every datagram. The two control sources should reach the translated destination every round.

| Filter state | Expected UDP source ports at the server |
|---|---|
| Both attached | 46011 and 46014 |
| WAN input removed | 46011, 46012 and 46014 |
| WAN input restored and server output removed | 46011, 46013 and 46014 |
| Both restored | 46011 and 46014 |

Check the two initial filters offline with [four saved inputs](../../examples/iosxe-nat-edge-filter-flows.json).

```sh
rosetta check-nat iosxe lab/c8000v/edge-filter.cfg --flows examples/iosxe-nat-edge-filter-flows.json
```

See [the four observed rounds](../../fixtures/captures/iosxe/c8000v-edge-filter/README.md) and [how input filtering affects translation](../../docs/nat44.md#check-the-input-filter-before-translation). The [separate WAN output experiment](#remove-and-restore-the-wan-filter) checks packets leaving two customer networks.

## Remove and restore the WAN filter

Use a fresh cache and a licensed image as described below. This test deliberately removes an output filter inside the isolated guest. Never run the sequence against a production router.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-filter
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_filter "$cap/c8000v-readback-verified.txt" "$cap/vrf-filter.json"
```

The [recorded test](../../fixtures/captures/iosxe/c8000v-vrf-filter/README.md) includes all three rounds. The [candidate](vrf-filter.cfg) adds a WAN output list to the mixed NAT example. The runner checks the interface state and both ACL directions with [show ip interface](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-xe-3se-3850-cr-book/ipaddr-xe-3se-3850-cr-book_chapter_010.pdf#page=72) before each round. It removes only the output binding on GigabitEthernet2 and then puts it back. The list and NAT rules stay in place.

Each round sends 14 UDP probes with distinct payloads. Both translated clients must keep their assigned ports and all four hosts must receive the correct traffic on their VLAN. A probe from each excluded host should reach the WAN unchanged only during the middle round. The peer waits three seconds for each excluded probe and checks for late packets. This tests a single software release, two synthetic networks and a directly connected peer. Actual provider filtering and hardware capacity need separate tests.

## Reach two servers with the same private address

The [static NAT configuration](vrf-static.cfg) puts one server in BLUE on VLAN 10 and the other in GREEN on VLAN 20. Both listen at `192.0.2.21:45000`. A client at `198.51.100.10:9500` initiates UDP traffic to two public addresses through GigabitEthernet2. The virtual router has no connection to a real provider.

With a licensed Catalyst 8000V image, build the runner before starting the guest.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-static
```

The peer sends to both public addresses before either server answers. It reverses the order for the replies. Next it probes the unassigned address `198.51.100.23` and checks for three seconds that no UDP frame is delivered. Then it repeats the successful traffic in the opposite customer order. Each delivery check includes the link, VLAN, MAC addresses, translated IP addresses, ports, checksums and test payload. A missing, duplicate, late or unexpected delivery fails the trial.

The client sends frames directly to the router's WAN MAC. The trial checks translation on a routed handoff. It leaves discovery of the public addresses by ARP and Internet routing to separate tests.

Replay the two files together without a running guest.

```sh
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_static "$cap/c8000v-readback-verified.txt" "$cap/vrf-static.json"
```

Review [static mappings and public address ownership](../../docs/nat44.md#publish-servers-with-overlapping-private-addresses) before adapting the example.

## Check overlapping NAT clients in two VRFs

The [fixed candidate](vrf-pat.cfg) gives BLUE and GREEN the same LAN subnet, with GigabitEthernet1.10 and GigabitEthernet1.20 on distinct VLANs. Both use the same access list and the address on GigabitEthernet2 for overload. Each default route uses [global next-hop lookup](../../docs/tracked-static-routes.md#share-a-wan-gateway-across-vrfs). The receiver at 198.51.100.10 also serves as the gateway on the private WAN. This follows Cisco's [VRF-to-global example](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-addr-consv-xe.html).

With the licensed image available locally, run from the repository root.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-pat
```

The [peer](vrf_pat_peer.py) resolves all three gateways with ARP. It sends a request from 192.0.2.21 port 45000 on each VLAN to the same UDP service at 198.51.100.10 port 9500. Both translations must coexist and use distinct public ports. A datagram addressed to a third port must stay off both LANs for three seconds. The peer then answers VLAN 20 first. Each reply must have the right VLAN, MAC, original IP address and port, and test payload.

Replay the selected configuration and matching traffic report together. The report contains the public port assignments and packet digests. It omits raw Ethernet frames and serial output. A partial report from a failed run cannot establish a pass.

```sh
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_pat "$cap/c8000v-readback-verified.txt" "$cap/vrf-pat.json"
```

## Check dual WAN NAT

Use the licensed image described below. The [input](dual-wan.cfg) connects one client to two simulated providers over three isolated Ethernet links. The [peer](dual_wan_peer.py) disconnects the primary carrier, then restores it. The runner checks the router’s current default route before testing each phase.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh dual-wan
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_dual_wan "$cap/c8000v-readback-verified.txt" "$cap/dual-wan.json"
```

Each new UDP flow and its repeat must use the active link and its public address and receive a reply. The report records older flows separately. Replies follow the public address back to its owner. If that link is down, the peer skips the reply and reports `return-link-down`. See the [recorded results and offline replay](../../fixtures/captures/iosxe/c8000v-dual-wan/README.md).

## Compare active and idle UDP translations

The [idle configuration](vrf-idle.cfg) applies seven global timers to the same two customer networks as the UDP test. The [peer](vrf_idle_peer.py) uses UDP port 9500 with a 60-second UDP timer. It checks that BLUE receives an early reply, then leaves BLUE idle while GREEN sends a request every 15 seconds. After at least 180 seconds it sends two replies to BLUE's old public endpoint. Each must be followed by three seconds without delivery of a test packet and a successful reply on GREEN. BLUE then opens a new session using the original inside address and port. The router can reuse the old public port or allocate a new one.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-idle
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_idle "$cap/c8000v-readback-verified.txt" "$cap/vrf-idle.json"
```

The [saved report](../../fixtures/captures/iosxe/c8000v-vrf-idle/README.md) records the sent and received packet fingerprints, the public ports and elapsed milliseconds measured by the lab peer. The peer counts unrelated UDP packets separately and keeps the original deadlines. For the three VRF labs, an incomplete or noisy console response can trigger up to two fresh queries. A single response must contain every required setting. This checks delivery before and after inactivity. The test does not poll the router's translation table or measure the exact deletion time.

## Check overlapping TCP sessions with interface and pool overload

The [four-customer input](vrf-tcp.cfg) uses the same inside address, source port and remote service in four routing tables. BLUE and GREEN share the WAN address. RED and YELLOW use separate one-address pools. Each VLAN has its own Ethernet peer on the isolated LAN trunk.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh vrf-tcp
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_vrf_tcp "$cap/c8000v-readback-verified.txt" "$cap/vrf-tcp.json"
```

The [peer](vrf_tcp_peer.py) sends all four SYNs before answering any of them. It replies in reverse VLAN order, exchanges marked data in both directions and closes each connection with FIN and ACK. The verifier checks 53 selected configuration lines and 36 forwarded segments. Reusing a port on different public addresses is valid. Reusing the same public address and port for two connections to this server fails the check. Port 443 carries synthetic TCP data without TLS. This test ends after connection close and a three-second check for late packets. It does not measure translation expiry.

## Check delivery of interface alerts

Use a fresh cache and the licensed image described below. The `link-alerts` mode boots one isolated router. Run these commands from the repository root.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh link-alerts
```

After verifying the [edge configuration](edge.cfg), the [console script](run-c8000v-alerts.exp) sets up an isolated receiver at 198.51.100.10 on GigabitEthernet2. It enables global [SNMP link notifications](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/configuration/xe-17-x/snmp-xe-17-book/nm-snmp-cfg-snmp-support.html) and [remote logging](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_reliable-del-filter-0.html). The temporary SNMP community stays out of the report. Keep the cache and any console output private.

The [receiver](alert_peer.py) waits for the console to finish setup. After a two-minute startup allowance, the lab tests both settings enabled, each one disabled separately, both disabled, then both enabled again on GigabitEthernet1. It checks the interface configuration before each pair of carrier changes. The final phase restores the enabled baseline for the experiment. Removing the disposable guest discards all changes.

- QEMU drops and restores the first link. The console independently checks port and line protocol state. A single ping request on the second link must reach the receiver during every change, including the silent ones.
- Each change has a four-second quiet interval before it. The initial baseline link-down observation lasts 120 seconds. The receiver measures the delay of the first trap from the start of that observation in milliseconds. The other nine observations last 45 seconds each. The receiver checks link traps against the router's interface index. It counts link and line protocol syslog messages separately and checks the direction of each event.
- Missing controls, duplicate or late messages, wrong directions and receive errors prevent a pass. An incomplete or failed run can leave a report. Replay the [recorded trials](../../fixtures/captures/iosxe/c8000v-edge/README.md#ethernet-alert-delivery) before interpreting the counts.

The following commands check a new result without restarting the router.

```sh
cap="$ROSETTA_CACHE_DIR/captures"
python -m lab.c8000v.replay_edge "$cap/c8000v-readback-verified.txt"
python -m lab.c8000v.alert_peer --verify "$cap/link-alerts.json" "$cap/c8000v-readback-verified.txt"
```

## Other router checks

For IPv6 filters, [the two-port test](../../docs/iosxe-handoff.md#ipv6-filtering-on-two-ethernet-ports)
checks both directions of attachment, traffic inside and outside a UDP
range, removal, and a separate unbound ICMPv6 list.

This directory prepares an x86-64 Catalyst 8000V IOS XE 17.18.05 disk runner inside an ARM64 Debian container. It uses QEMU TCG with `-cpu max`, one guest vCPU and 4 GiB guest RAM. Docker is capped at one CPU and 6 GiB RAM with swap disabled. The run path has no host network access. Two guest NIC models attach only to a private QEMU hub with no uplink.

The default local image path is `~/Downloads/c8000v-universalk9_8G_serial.17.18.05.qcow2`. Set `C8000V_IMAGE_PATH` to override it. Its expected SHA-512 is:

```text
4bada9586fe6caf77e39257bfb12090f01929dcf3102fd6fbfb44f5fd6b640167320c4e355e27015a00920de167330cc742db92a7310c451d1b50ded71edceac
```

The host verifies the local image digest, streams it into the private container storage as a root-owned mode-0400 file, and verifies it again inside the container. QEMU opens the container copy read-only with snapshot mode so guest disk writes go to an ephemeral overlay and are discarded when the runner exits. Only after successful readback does the host copy the sanitized capture out to `~/Library/Caches/opennv-rosetta/c8000v/captures/` with private permissions. A stale capture is removed before every guest run. The host keeps the complete runner log private in the same cache and prints only explicit stage messages. No host file bind mounts are used.

## CDP advertisement filters

Run `python -m lab.batch --iosxe cdp-filter` to try two named lists, one global binding and one Ethernet override in one boot. The [command plan](cdp-filter.psv) and [replay tool](replay_cdp_filter.py) keep accepted commands separate from two scoped reads. See [which outbound fields a port selects](../../docs/cdp-filters.md).

The `cdp-filter-active` variant adds an explicit `cdp run` between two checks of the global discovery status. Use `python -m lab.batch --iosxe cdp-wire` to observe the selected fields on [two separate Ethernet links](../../docs/cdp-filters.md#what-actually-reached-the-two-neighbors). The observer accepts CDPv2 frames from the assigned guest MAC and corresponding QEMU loopback port. The links have no uplink. It saves only counts. Five phases share one boot.

## AppNav-XE and WAAS

Run `python -m lab.batch --iosxe appnav` from the checkout to probe a disabled WAAS context. The test uses fixed documentation addresses and never sends an enable command for the service. It records command results and two selected reads. A rejected parent skips its children. The ordinary Ethernet interface alone contributes no AppNav match. See [what the commands test and how to replay the results](../../docs/appnav.md).

## IPv4 address roles and smart relay

The [C8000V 17.18.05 trial](../../fixtures/captures/iosxe/c8000v-secondary/provenance.json) used one plain Ethernet port and one VLAN 410 subinterface. IOS XE accepted 52 setup and change commands. It displayed secondary addresses **before** the primary on both ports. On GigabitEthernet2.17, the [second relay read](../../fixtures/captures/iosxe/c8000v-secondary/observations.txt) contained the following lines.

```text
interface GigabitEthernet2.17
 description LAB-TAGGED
 encapsulation dot1Q 410
 ip address 198.51.100.65 255.255.255.224 secondary
 ip address 192.0.2.33 255.255.255.224 secondary
 ip address 203.0.113.161 255.255.255.224
 ip helper-address 198.18.0.10
```

| Change | Connected routes on both reads | Complete interface selections out of two |
| --- | --- | --- |
| Set the two primaries | 2 | 1 |
| Add two secondaries per port | 6 | 1 |
| Enable smart relay and a tagged helper | 6 | 1 |
| Remove relay, helper and one secondary per port | 4 | 0 |
| Replace both primaries | 6 | 1 |
| Restore the initial three addresses on each port | 6 | 2 |
| Clear addresses | 0 | 1 |

Both relay queries returned `ip dhcp smart-relay` while enabled. The tagged helper appeared once. Seven interface selections missed one or more expected lines. The [replay](secondary_report.py) discards each incomplete selection as a whole. It checks every connected route query separately. A missing line in a filtered serial read does not establish that IOS XE dropped a setting. The trial leaves packet forwarding, DHCP leases, reboot behavior and controller-managed devices open.

Run `python -m pytest -q tests/opennv/test_iosxe_secondary.py tests/opennv/test_c8000v_secondary_runner.py` for offline replay. The [conversion tests](../../tests/opennv/test_iosxe_secondary.py) also check that a port with only `no ip address` retains the explicit removal and that Rosetta refuses to discard it when asked for OpenConfig.

To repeat the live test, stop other network OS guests and use the licensed image and isolated setup above. Run `bash lab/c8000v/run.sh build` and then `bash lab/c8000v/run.sh secondary` with a fresh private cache. The [test plan](run-c8000v-secondary.exp) removes addresses and is suitable only for disposable ports.

## Single-hop BFD and static route withdrawal

Run `bash lab/c8000v/run.sh bfd-static` with a fresh private cache and
the verified autonomous image. The [fixed input](bfd-static.cfg) uses two
Ethernet interfaces. Only the runner's internal loopback connects the
two QEMU sockets to the [peer](bfd_path.py). Do not publish console logs
or private cache contents. Review the [trial and limits](../../docs/bfd.md#static-route-failover-on-catalyst-8000v)
before drawing conclusions from the time series.

From the repository root, replay a new private capture with
`python -m lab.c8000v.replay_bfd_path "$ROSETTA_CACHE_DIR/captures"`.
For the public recording, run
`python -m pytest -q tests/opennv/test_static_bfd_recording.py`.
The public files are named projection.txt and observations.json so the
recording cannot be mistaken for a reusable guest cache.

## UTD service insertion

The [standalone 17.18.5 trial](../../fixtures/captures/iosxe/c8000v-utd/trial-1/provenance.json) used an isolated snapshot without an extra inspection package. It tested the [standard engine and traffic selection](../../docs/iosxe-utd-service.md). The advanced ISR example was outside this trial.

| Step | Observed on the console |
|---|---|
| Prepare a data port | The console accepted the VirtualPortGroup1 header and its test IP address. The readback filter did not verify these two settings. |
| Configure inspection | The router rejected `utd engine standard` and both attempts to enter `utd`. The script skipped the children of rejected commands. |
| Select one interface | The router accepted the GigabitEthernet2 header and rejected both `utd enable` and its removal. |
| Compare both stages | All 15 queries completed. Neither the baseline nor either pair of repeated reads contained any of the selected UTD lines. |

The [filtered observations](../../fixtures/captures/iosxe/c8000v-utd/trial-1/projection.txt) keep command results separate from the configuration reads. Replay them from the repository root with Rosetta installed.

```sh
python -m lab.c8000v.utd_report fixtures/captures/iosxe/c8000v-utd/trial-1/projection.txt
```

The report shows two stable but empty results. Both `matches_requested_settings` values are false. A successful runner exit means the comparison finished. Neither the global selection nor the failure action was tested on the device because the required parent command failed.

To repeat the trial with an authorized image, use the standard local build procedure. With no other network guest running, use a fresh private cache and run `ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/c8000v/run.sh utd`. The [fixed plan](run-c8000v-utd.exp) runs on the isolated router. It applies no external traffic, installs no service and saves only allowed observations. The [automated checks](../../tests/opennv/test_c8000v_utd.py) also simulate successful commands, rejected parent commands and failed reads.

## Ethernet virtual circuits

After building the container, run one phase with an empty private
`ROSETTA_CACHE_DIR`. Wait for guest removal before using a fresh directory
for the next phase.

- `bash lab/c8000v/run.sh evc` tests the [short-rate plan](evc.psv).
- `bash lab/c8000v/run.sh evc-explicit` tests the [explicit plan](evc-explicit.psv)
  with CIR, a byte burst and nested transmit/drop actions.

The guest checks a full baseline on GigabitEthernet1, refuses a preexisting
address or service instance and keeps the initial interface state. It skips
children of a rejected mode and records two independent bounded selections.
A zero exit means the capture completed. Check each command outcome in the
[recorded results](../../docs/ios-ethernet-services.md#catalyst-8000v-readbacks).
The projection retains only fixed command IDs and result codes. Neither
test saves startup configuration or measures packets or counters.

## Ethernet link tracking

The [link trial](../../docs/cisco-link-tracking.md) applies [42 settings under two existing ports and global configuration](links.psv) on a single standalone router. One baseline and two subsequent reads distinguish existing configuration, stable changes, rejections and missing results. An accepted command alone earns no confirmation.

```sh
bash lab/c8000v/run.sh build
python -m lab.batch --iosxe links --plan
python -m lab.batch --iosxe links
```

The batch writes a private summary. The [offline reader](routing_report.py) takes the private `c8000v/captures/c8000v-links.psv` path with `links=True`. Only predefined setting IDs, status labels and exact matches to known command spellings are eligible for the public record.

## Routing

[Dual-stack BGP and OSPF export](../../docs/iosxe-routing.md) tests 31
declarations under up to two parent commands. Use the local disk described
above. Confirm no previous network OS is running before launching.

```sh
bash lab/c8000v/run.sh build
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh routing
python3 lab/c8000v/replay_routing.py "$ROSETTA_CACHE_DIR/captures/c8000v-routing.psv"
```

The [plan](routing.psv) records a setting ID, its parent, mode or leaf, the
input command and one optional readback spelling. Only the fourth field is
sent as a setting. The [replay](replay_routing.py) checks the plan digest and
observation order and withholds credit for incomplete or unstable results.

## Firewall and VPN settings

Use a licensed disk in an isolated lab. Start from the repository root with no other network OS active.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh security
python3 -m lab.c8000v.security_report "$ROSETTA_CACHE_DIR/captures/c8000v-security.psv"
```

The [experiment](../../docs/iosxe-security.md) combines firewall and VPN checks on one router. The [plan](security.psv) adds a sixth column for settings that must have succeeded before a command can be submitted. A blank column means no extra dependency. The parent still has to succeed. The [replay](security_report.py) rejects inconsistent skips and unrecognized package labels. Package columns in the first capture row are perpetual current, perpetual next, subscription current and subscription next. The remaining rows have the [routing experiment](#routing-over-ethernet) format.

## Routing over Ethernet

The [routing experiment](../../docs/iosxe-transport.md) uses [a fixed plan](transport.psv). Start with the licensed image, no active network OS and a fresh external cache. Run from the repository root.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh transport
python3 -c 'from lab.c8000v.routing_report import summary; import sys; print(summary(sys.argv[1], transport=True))' "$ROSETTA_CACHE_DIR/captures/c8000v-transport.psv"
```

Each row records the command ID, prompt result, baseline, two readings and a fixed diagnostic category. The existing Ethernet header provides context only. The replay rejects mismatched parents and unexpected preexisting settings. Raw console output stays out of the capture.

## Ethernet handoff

The [handoff guide](../../docs/iosxe-handoff.md) maps the [fixed candidate](handoff.psv) to the [combined parser input](../../fixtures/devices/iosxe-handoff/candidate.cfg). Run `bash lab/c8000v/run.sh build` after a runner change. With a local licensed disk, an empty external `ROSETTA_CACHE_DIR` and no other network OS active, run `bash lab/c8000v/run.sh handoff` from the repository root. This uses the same single guest and private NICs as the tunnel experiment. The runner checks the plan hash before QEMU starts.

The reader selects only known lines at global or one-level scope. It anchors each scan to the lab hostname, both physical interface headings and the end marker. It discards incomplete reads and retries up to three times per scan. A rejected header prevents the associated children from being sent. A successful prompt is insufficient evidence of a change.

The only exported projection has columns `id|prompt outcome|baseline|first|repeat`. A selected line must be absent in the baseline and present in both later reads to receive credit. Exact spelling matters. Defaults, aliases, asynchronous output and a different heading can all cause a miss. Review [the replay logic](replay_handoff.py) and the per-setting outcomes before drawing conclusions. The plan observes no external link, packet delivery, neighbor or persistence behavior.

### Focused comparison

The optional `probe` mode runs the [fixed changes](probe.psv) in a single fresh guest. Use the same image verification and build steps as for the handoff. Choose a new private cache with `ROSETTA_CACHE_DIR` and run `bash lab/c8000v/run.sh probe`. The runner copies only a fixed selection of lines and command outcomes to `captures/c8000v-probe.psv`. Its ordinary configuration, defaults and access-list display are separate views. See the [comparison and offline replay](../../docs/iosxe-handoff.md#focused-comparison-on-standalone-ios-xe) before considering another boot.

## Ethernet over GRE

The [EoGRE experiment](../../docs/iosxe-eogre.md) has a separate fixed command plan for six synthetic tunnels. It checks the target interfaces are absent before applying the plan. Two complete scans select exact child commands under the expected parent after a settling period. A command can return a prompt without appearing in either scan. Probe acceptance, exact readback and actual forwarding remain separate observations.

Use the same disk verification and build steps below. With other network OS guests stopped, select a fresh external cache for the whole trial.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh eogre
python3 lab/c8000v/replay_eogre.py "$ROSETTA_CACHE_DIR/captures/c8000v-eogre.psv"
```

A fresh run should be checked for unsupported commands and unstable readbacks even if the script exits successfully. No DHCP, traffic delivery, endpoint compatibility or encryption result follows from the stored lines.

## Vendor constraints

Cisco's current KVM guide lists supported 17.18.x hosts and gives a `.qcow2` example with one vCPU, 4096 MB, an IDE disk, and a VirtIO NIC. It lists VirtIO as supported from IOS XE 17.4.1 and later and one vCPU with 4 GB minimum. The same guide describes KVM on x86 hardware with virtualization extensions. It does not qualify QEMU TCG on ARM64 Docker, so this runner is a best-effort parser and CLI lab rather than a supported Catalyst 8000V deployment. TCG startup can be slow. The 4 GB guest budget is limited to this synthetic CLI check. [Cisco KVM installation and requirements](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/install-cisco-catalyst-8000v-in-kvm-environment/installing-in-kvm-environments-overview.html) · [Cisco KVM CLI sample](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/install-cisco-catalyst-8000v-in-kvm-environment/create-vm-using-cli.html) · [Cisco install overview](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/installation-overview/overview-of-c8000v-installation.html)

Cisco documents adding a serial device before boot and selecting Serial Console during first boot. The supplied filename identifies this as a serial image. The expect script declines the initial configuration dialog and stops without responding if it encounters terms or license prompts. It does not configure licensing, accept terms or access a controller. Raw boot and CLI output stays off the terminal. The external capture contains only synthetic configuration lines after each was confirmed in running-config. [Cisco console access guide](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/configure-console-access/configuring-console-access.html)

The guest receives two `virtio-net-pci` NICs, each attached to a separate QEMU hub ID without a tap, bridge, user-mode backend, or host uplink. Cisco's KVM guide lists VirtIO from IOS XE 17.4.1 and later. `--network none` also disconnects the container from Docker networks. The disconnected interface devices support CLI representation checks only. No controller, WAN, licensing server, DNS server, or external peer is reachable. The container has no Linux capabilities and has a private 512 MiB `/tmp` tmpfs for QEMU scratch files within the 6 GiB container memory limit. It has no host bind mounts.

## Deadline handling

The runner uses one absolute deadline set to 49 minutes 30 seconds after start, leaving a 30-second cleanup margin inside the container's 50-minute hard limit. The boot wait is capped at 45 minutes, each configuration command at 60 seconds, and each readback query at 300 seconds. Before every wait, the runner applies the smaller of the stage cap and remaining total budget. Expiry reports only the static stage and operation label. A synthetic Expect test injects a fake Tcl clock to check immediate overall-deadline expiry without a VM or wall-clock sleep.

## Planned readback

The QEMU PC machine uses its default SeaBIOS firmware, boots the IDE qcow2 disk first with the boot menu disabled, and exposes the guest serial console on stdio. Cisco documents selecting the serial console during first boot through GRUB and notes that boot time varies by release and hypervisor. The script reports only fixed boot milestones such as firmware menu, image load, and IOS XE banner; serial text remains suppressed. The expect session sends Return at the console-ready prompt, declines the initial configuration dialogs, and checks an IOS XE prompt after every command. It stops at a license or terms prompt only when the line has an explicit yes/no response shape, and stops at unexpected login prompts. It then captures the matched lines from actual `show running-config` serial responses for hostname, IPv4 VRF, loopback interface, and a VRF static route to `Null0`. Input commands and readback are separated in the private capture. The container checks required evidence only in the readback section. QEMU snapshot mode discards the changes. The container deadline is 50 minutes. The sanitized result file is outside the repository. [Cisco console access and first-boot guidance](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/Configuration/c8000v-installation-configuration-guide.pdf#page=143)

## Commands

```sh
lab/c8000v/run.sh help
lab/c8000v/run.sh build
lab/c8000v/run.sh start
lab/c8000v/run.sh status
lab/c8000v/run.sh cleanup
```

`build` downloads Debian packages through Docker's build network. `start` creates the exclusive container name `opennv-rosetta-lab`, verifies the exact local image digest, and runs the automated serial test. An existing container with that name causes a refusal. The runner records its container ID outside the repository and removes only that verified ID on normal exit, errors, or handled signals. `status` and manual `cleanup` require the recorded ID to match both the expected ownership label and exact container name. Status reports omit container IDs and raw console output; when running, they report only QEMU memory and disk counters plus whitelisted stage lines.

## Observed guest attempt

On 2026-12-27, the local disk image SHA-512 was verified, copied into a private container, and verified again there. The guest trial stopped when an overly broad license/terms matcher saw Cisco terms wording. That matcher did not distinguish a static software notice from an interactive prompt, so this run did not establish which it was. It accepted no terms and provided no credentials. It did not reach an IOS XE CLI prompt, so no configuration or readback capture was produced. The owned container and its record were removed, and the exact container name is absent. Raw runner output remains private in the external cache. No Cisco binary or transcript is stored in this repository.

## Initial setup on a fresh disk

The runner declines setup, stops AutoInstall when prompted and never saves a startup configuration. Some [IOS XE 17.18 releases](https://www.cisco.com/c/en/us/td/docs/routers/secure-routers/sec-8100-series/software-config-guide/cisco-8100-series-secure-routers-software-configuration-guide/m-using-cisco-ios-xe-software.pdf#page=16) require an enable secret even if the user declines setup. This is a conditional path, pending C8000V confirmation. Only after the initial dialog, the runner can generate a random disposable secret for this fresh guest. It recognizes the explicit option to proceed without saving. It may reuse that secret once for its own enable request. The secret is excluded from logs and captures. It never supplies a preexisting account, accepts terms or saves a disk change.

## Second trial and readback bounds

The [second trial](../../fixtures/captures/iosxe/c8000v-trial-2/result.json) on the same day reached the privileged IOS XE prompt. All 13 scripted inputs returned their expected prompt. The first running-config query timed out after 60 seconds. The cause remains unknown. The [input fixture](../../fixtures/captures/iosxe/c8000v-trial-2/input.cfg) preserves the configuration commands with indentation restored and the transaction wrapper removed. No running configuration, persisted state or forwarding behavior was verified. The isolated guest was removed.

The third trial used a runner designed to issue four queries, one each for hostname, VRF, loopback and static route. It allows up to 300 seconds per query within the existing 50-minute overall deadline. The checker requires whole lines in order in their own response. It rejects repeated lines, a different parent, a partial result and substrings in unrelated messages. Synthetic console tests exercise these conditions independently of Cisco images.

## Third trial and hostname filter adjustment

Trial 3 reached the privileged prompt and all 13 configuration commands returned their expected prompts. The first readback query received a serial response but did not match the required hostname line. No readback lines were verified and the remaining three queries did not run. Its allowlisted result and synthetic input are recorded in [trial 3](../../fixtures/captures/iosxe/c8000v-trial-3/result.json) and [input.cfg](../../fixtures/captures/iosxe/c8000v-trial-3/input.cfg). No raw serial output was exported.

The runner now omits leading `^` anchors from its `include` and `section` filters. Readback matching accepts only harmless ANSI SGR styling and trailing horizontal whitespace; leading indentation and configuration text stay exact. It excludes only an exact command echo, permits the two known running-config preamble forms, then requires every expected config line in order and rejects any other nonempty response line, including console log text. For the VRF section it permits one exact ` !` separator after the VRF parent and requires one ` exit-address-family` footer after the expected IPv4 address-family line. The final privileged prompt is anchored at the start and required before a response is complete. Mismatch diagnostics contain only the static query label, a reason code, and line counts. Synthetic console tests cover styled/padded lines, non-SGR controls, command echo, logs, repetition, missing lines, order, VRF separators/footers, and prompt anchoring. Trial 3 did not establish the cause, and the revised parser still needs a fresh guest run.

## Fourth trial

[Trial 4](../../fixtures/captures/iosxe/c8000v-trial-4/result.json) used the
unanchored hostname filter on the same verified disk. The console returned
the expected prompts for all 13 inputs. The query had one recognized echo
and one unexpected nonempty response line. The runner stopped without
matching any running configuration. No raw response is in the repository,
so the counters cannot distinguish a console event from a different CLI
response. The other three queries did not run. The guest was removed.

## Single full readback

After a build, `bash lab/c8000v/run.sh full` starts a separate fresh trial.
The default `start` command retains the original scoped queries. Both modes
apply the same 13 synthetic CLI inputs. Full mode checks `terminal length 0`
at the EXEC prompt and streams one `show running-config` through Expect.
Unrelated configuration and banner text stay out of the report. The complete
response can contain sensitive data in guest and parser memory. Never enable
Expect tracing, full console logging or shared diagnostic dumps.

A successful capture requires the target hostname, VRF with IPv4 address
family and its closing command, loopback description and address, exact VRF
route, final `end` and the privileged prompt. Extra target child commands,
duplicates and pagination fail the trial. An explicit loopback `no shutdown`
may be omitted by the guest. The eight-line projection excludes that optional
command and offers no evidence of link state, traffic, persistence or rollback.

## Fifth trial on 17.18.5

The [full-mode result](../../fixtures/captures/iosxe/c8000v-trial-5/result.json)
matched 13 input prompts, the pagination command and all eight selected
lines on 2026-12-27. The parser reached the end marker and privileged
prompt. The transient guest was removed. The [saved readback](../../fixtures/captures/iosxe/c8000v-trial-5/running-readback.cfg)
identifies the hostname, IPv4 VRF address family, loopback description and
address, and the VRF discard route. It contains no explicit administrative
state. A complete comparison with [the input](../../fixtures/captures/iosxe/c8000v-trial-5/input.cfg)
must still report `different`. No inference about operational state,
forwarding, persistence or rollback follows from these matches.

To compare a new sanitized capture with the saved trial, run the following
from the repository root. Supply only the filtered artifact produced by
full mode. A different order or extra line requires separate review.

```sh
python -m lab.c8000v.replay /path/to/c8000v-readback-verified.txt
```

## Autonomous IOS XE Ethernet and RIPv2

The `rip` mode uses the [partner handoff fixture](rip.cfg) and a second isolated interface for the local /24. Each NIC has its own disconnected QEMU hub. The input ends with the exact `iosxe-rip-ethernet-extranet` example in [the research set](../../fixtures/research/iosxe.json). The [offline console tests](../../tests/opennv/test_c8000v_rip_runner.py) simulate successful and rejected commands, missing lines, misplaced subcommands and invalid streams.

After building the runner, choose an empty private cache location for this trial.

```sh
ROSETTA_CACHE_DIR="$HOME/Library/Caches/opennv-rosetta/c8000v-rip" bash lab/c8000v/run.sh rip
```

The runner checks the hostname, addresses, interface version settings, prefix lists, networks, passive exception and inbound and outbound policy bindings against 19 selected lines in a single streamed running configuration. It permits reordered blocks and requires a final end marker and prompt. Two explicit `no shutdown` commands are outside the projection. Explicit shutdown fails the readback. The runner retains no raw configuration and never writes startup configuration. Controller delivery, partner route exchange, traffic and restart behavior require separate tests.

The [first RIP attempt](../../fixtures/captures/iosxe/c8000v-trial-6/result.json) ended before the privileged prompt. A setup guard fired before any input from the test case was sent. Its diagnostic covered two possible states. The new guard distinguishes a missing initial dialog from a second setup request and stops in both cases. The fresh guest uses a disposable 24-character setup value that avoids adjacent repetitions. The cause of the initial prompt remains unknown.

[Trial 7](../../fixtures/captures/iosxe/c8000v-trial-7/result.json) accepted all 25 [input commands](../../fixtures/captures/iosxe/c8000v-trial-7/input.cfg) on an isolated C8000V 17.18.5. All 19 [selected lines](../../fixtures/captures/iosxe/c8000v-trial-7/running-readback.cfg) matched their expected contexts. IOS XE ordered the interfaces by number, placed the prefix lists after the RIP process and placed `no auto-summary` after the filters. The [regression test](../../tests/opennv/test_c8000v_rip_replay.py) reconstructs the bounded artifact from the recorded commands and selected lines, verifies its digest and runs the same decoder. Comparing the complete candidate to the projection returns `different` because interface enablement is outside the filter. Keep the full comparison and the selected-line result separate.

The offline verifier accepts only the bounded filtered artifact. It checks 25 commands, line counts, parent scopes, model equivalence and the known administrative-state omission. Use the following after a successful run.

```sh
python -m lab.c8000v.replay_rip /path/to/c8000v-readback-verified.txt
```

### Live partner check

Build the current runner first. Choose a fresh private capture directory and
ensure the shared lab slot is empty. Run only one network OS at a time.

```sh
bash lab/c8000v/run.sh build
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/c8000v/run.sh rip-peer
```

This opt-in mode uses the same [configuration](rip.cfg) and 19-line check.
The [two Ethernet endpoints](rip_peer.py) exchange frames over private
[QEMU UDP socket links](https://www.qemu.org/docs/master/system/invocation.html)
in the container's loopback namespace. Docker networking stays disabled.
There are no host links or listening services on the laptop. The links must
return ARP replies from distinct gateway MACs within 120 seconds.

Every 1.5 seconds the LAN endpoint injects three numbered ICMP requests from
`203.0.113.2`. The partner endpoint counts each request at most once, after
matching both Ethernet addresses and the complete routed IP packet, including
the decremented TTL and checksums. The connected control goes to `192.0.2.1`,
the permitted probe to `198.51.100.9` and the excluded probe to `198.18.5.9`.
The two remote /24 prefixes share each [RIPv2](https://www.rfc-editor.org/rfc/rfc2453)
multicast update. The excluded route comes first. The observer attributes a
packet to its send window even if the packet arrives in a later window.

| Window | Probe groups | Partner advertisements | Required remote egress |
| --- | ---: | --- | --- |
| Baseline | 12 | None | None |
| Learn | 50 | Both routes at metric 1 | At least 25 permitted |
| Poison | 16 | Both routes at metric 16 | Allow convergence |
| Withdrawn | 24 | None | None |
| Relearn | 30 | Both routes at metric 1 | At least 15 permitted |

Each window requires at least 75% of connected controls and zero excluded
probes on the partner link. Once measuring, the observer rejects UDP/520
on the passive LAN and unexpected partner-facing RIP updates. It requires
an advertisement of `203.0.113.0/24` during learning. Only one exportable
network is present, so this cannot establish the negative export policy.
Counts show egress on an emulated link. They do not measure end-to-end
delivery, loss tolerance in production, convergence SLAs or an ASIC.
The launcher rechecks the selected CLI and canonical counter file. A partial
file or a nonzero exit does not qualify the trial.

The [17.18.5 trial](../../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/provenance.json)
matched all selected commands. The [counters](../../fixtures/captures/iosxe/c8000v-rip-peer/trial-1/observations.json)
record 0, 49, 1, 0 and 29 permitted probes in the five windows above. The
single packet in the poison window arrived during the allowed convergence
period. All 132 connected controls crossed. No excluded probe crossed.
The saved runner rounded fractional control thresholds down. The current
[replay](../../tests/opennv/test_c8000v_rip_capture.py) uses at least 75%
without rounding down. The same observations pass both checks.

## Ethernet BFD timer and echo readback

After building the runner, use a fresh private cache with
`ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/c8000v/run.sh bfd`.
The [fixed input](bfd.cfg) lists the two interface groups in order.
The runner uses `end` to leave each interface and re-enters configuration
mode for the second group. It neither enables the links nor creates a
client session. It compares each selected command with a clean snapshot,
then with two complete running configurations after settling for 60
and 10 seconds. These are minimum waits between samples. The saved file
contains IDs, command outcomes and three presence bits. Replay with
`python -m lab.c8000v.replay_bfd PATH_TO_PROJECTION`. A successful replay
validates the record format and dependency checks. Read each outcome
before drawing conclusions about support. See the [profile limits](../../docs/bfd.md).

[Trial one](../../fixtures/captures/iosxe/c8000v-bfd/trial-1/provenance.json)
retained both sets of timers and the explicit negative echo command.
The accepted positive command never appeared in the two later readings.
See [the comparison](../../docs/bfd.md#what-the-catalyst-8000v-returned).
The current decoder also enforces the two interface anchors that the
original capture script required on every complete read. A missing anchor
invalidates the frame even if the interface command encountered an error.

## Autonomous IOS XE Ethernet /31, uRPF and MPLS/LDP candidate

The separate [candidate](mpls.cfg) configures `GigabitEthernet1` with the documentation /31 `192.0.2.0/31`, strict IPv4 uRPF and interface MPLS forwarding. It first creates `Loopback102` as a /32, then selects it as the LDP router ID without `force`. Cisco says the selected interface should be operational before it is assigned as the LDP router ID; the input order follows that requirement. The interface-level `mpls ip` is explicit because Cisco documents that global MPLS forwarding alone does not enable forwarding on interfaces. The global `mpls ip` command is omitted because Cisco documents it as enabled by default. The script never saves startup configuration.

Cisco's [IOS XE 17 MPLS LDP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m_mp-ldp-overview.html) documents `mpls label protocol ldp`, `mpls ldp router-id <interface>`, and interface `mpls ip`. The candidate omits the label-protocol command so the harness does not depend on a default being printed in running-config. It accepts one exact `mpls label protocol ldp` default line if present, but does not retain it as candidate evidence. The guide warns that `force` can tear down existing LDP sessions, so this candidate omits it. The [IOS XE 17 uRPF guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_urpf/configuration/xe-3s/asr903/17-1-1/b-sec-data-urpf-xe-17-1-asr900.pdf#page=14) documents `ip verify unicast source reachable-via rx` in interface mode and requires CEF. Cisco's [Catalyst 8000V data sheet](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8000v-edge-software/catalyst-8000v-edge-software-ds.pdf#page=5) identifies MPLS as a Catalyst 8000V use case. These sources do not establish every C8000V 17.18.05 deployment's licensing or exact feature profile; the isolated guest can reject an otherwise documented IOS XE command.

Run this as a separate fresh guest only when the exclusive lab slot is allocated. After building the runner, the command is:

```sh
ROSETTA_CACHE_DIR="$HOME/Library/Caches/opennv-rosetta/c8000v-mpls" bash lab/c8000v/run.sh mpls
```

Expected runtime is roughly 20 to 35 minutes, mostly first boot under TCG, followed by a short command and readback phase. The strict stream parser checks 16 configuration inputs, the pagination command, and 10 required running-configuration lines. It compares target lines as scoped sets, permits their native ordering to vary, and emits a deterministic canonical projection. It permits one omitted explicit `no shutdown` per target interface and the listed exact Ethernet defaults (`negotiation auto`, `speed auto`, `duplex auto`, and MOP defaults) within `GigabitEthernet1`; those lines are not exported. It also tolerates one exact default LDP protocol line without counting it as candidate evidence. Duplicate defaults, missing or duplicate target lines, extra target children, malformed output, banners that imitate configuration, CLI errors, pagination and unexpected controls fail. It exports only the exact matched projection; it does not retain raw serial output.

This candidate has no LDP peer or connected far-end device. It cannot establish a neighbor, validate label exchange, prove forwarding, or verify uRPF packet behavior. The addressed /31 does not itself provide an asymmetric routing test. The runner assumes CEF is available for uRPF; the projection does not inspect that prerequisite. No guest execution or actual success is claimed by this offline preparation.

### Ethernet-first follow-up

[Trial 8](../../fixtures/captures/iosxe/c8000v-trial-8/result.json) confirmed
seven CLI inputs through creation of Loopback102, then rejected the global
LDP router ID. The error category was unavailable. No Ethernet or uRPF
command had been attempted and there was no running configuration readback.

The separate `ethernet` mode in [run.sh](run.sh) uses [ethernet.cfg](ethernet.cfg).
It attempts the Ethernet address and strict IPv4 source verification first.
The runner records the outcomes of uRPF, interface MPLS and LDP individually.
An explicit parser rejection must return to the same prompt. A generic error
or lost prompt aborts the run. The scoped readback must contain every
confirmed feature and exclude rejected ones. Replay a filtered artifact with
`python -m lab.c8000v.replay_ethernet PATH`. The readback omits both
`no shutdown` settings and returns the selected lines in a fixed order.
Physical link state, forwarding, label exchange and uRPF drops require a peer.

[Trial 9 on 17.18.5](../../fixtures/captures/iosxe/c8000v-trial-9/result.json)
recorded 14 confirmed inputs and two explicit rejections. Strict IPv4 uRPF
matched under GigabitEthernet1. Interface MPLS and the LDP router identifier
were rejected and absent from their designated scopes. The eight selected
lines matched the filtered model after those exclusions and the two
administrative state omissions. The full requested candidate differs from
the readback. The [replay test](../../tests/opennv/test_c8000v_ethernet_readback.py)
reconstructs the approved artifact and checks its digest and model.

## Autonomous IOS XE BGP EVPN and NVE syntax trial

The isolated `fabric` mode loads a synthetic underlay interface, VTEP loopback, BGP neighbor, update-source, explicit router ID, and the `address-family l2vpn evpn` activation and community commands from [fabric.cfg](fabric.cfg). It completes and saves a scoped running-config checkpoint for those settings before issuing any NVE command. The readback matcher allows a complete implicit IPv4 address family before EVPN, with exactly one neighbor activation and its exit, using either documented `address-family ipv4` spelling. It also accepts interface block reordering and either order for EVPN neighbor activation and community. Other unexpected lines inside the target blocks fail.

The second stage probes `interface nve 1`, its source loopback, BGP host-reachability, and VNI 39103 ingress replication. Each optional probe has a bounded wait and records an `accepted`, `rejected`, or `skipped` result. A rejected command can leave a partial NVE stanza, so the final scope only permits lines for accepted commands. The separate BGP checkpoint is preserved in the external cache if a later NVE readback fails.

Cisco documents the [IOS XE NVE and BGP host-reachability configuration](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/application-services/application-services/evpn-vxlan-layer-2.html), including `member vni ... ingress-replication`. The trial uses synthetic RFC 5737 addresses and does not attempt an EVPN peer session. TCG support, CLI behavior, and overlay forwarding on this virtual image are not established by the vendor guide.

[Trial 10](../../fixtures/captures/iosxe/c8000v-trial-10/result.json) timed out
waiting for the EVPN address family after 17 prompt confirmations. No explicit
rejection or matching configuration was captured. The revised runner saves a
separate interface and global BGP checkpoint before entering EVPN. It keeps
that evidence if EVPN fails later and bounds the address-family wait at 180
seconds. An unexpected prompt stops the test. The checkpoint shows only the
replayed allowlisted lines.

Build the current runner and launch this mode with an empty private cache when
the lab slot is free.

```sh
bash lab/c8000v/run.sh build
ROSETTA_CACHE_DIR="$HOME/Library/Caches/opennv-rosetta/c8000v-fabric" bash lab/c8000v/run.sh fabric
```

After the run, verify the full filtered artifact and the separately retained BGP checkpoint when available:

```sh
PYTHONPATH=. .venv/bin/python lab/c8000v/replay_fabric.py --base "$HOME/Library/Caches/opennv-rosetta/c8000v-fabric/captures/c8000v-fabric-base.txt"
PYTHONPATH=. .venv/bin/python lab/c8000v/replay_fabric.py "$HOME/Library/Caches/opennv-rosetta/c8000v-fabric/captures/c8000v-readback-verified.txt"
PYTHONPATH=. .venv/bin/python lab/c8000v/replay_fabric.py --checkpoint "$HOME/Library/Caches/opennv-rosetta/c8000v-fabric/captures/c8000v-fabric-bgp-checkpoint.txt"
```

The artifact retains only the fixed candidate input, matched BGP checkpoint, NVE probe statuses, and allowlisted final lines. It excludes raw console output and unrelated configuration.

[Trial 11](../../fixtures/captures/iosxe/c8000v-trial-11/result.json) confirmed all 11 selected [baseline lines](../../fixtures/captures/iosxe/c8000v-trial-11/running-readback.cfg) before entering the EVPN probe. The command returned to the BGP router prompt without a matched explicit rejection. The runner stopped at that boundary and skipped NVE. The evidence covers BGP configuration only. Qualify EVPN on the intended image, license and hardware with an actual peer.

## DHCP and RPKI

The [servers mode](../../docs/c8000v-servers.md) collects a DHCP checkpoint before a separate RPKI configuration check. It shares the disposable boot and uses the host Python environment for strict replay before reporting a match.

### Independent IKEv2 policy readback

`lab/c8000v/run.sh ipsec` selects only the fixed proposal and policy in
`ipsec.cfg`. It configures no keyring, authentication secret, interface,
tunnel or peer. The streaming readback validates exact child commands in
their respective proposal and policy contexts. The sanitizer discards
unrelated configuration, and failure metadata contains only the
allowlisted command index and error category or a fixed readback mismatch.

When the run succeeds, `replay_ipsec.py` verifies the sanitized readback.
On explicit rejection, `--status` verifies the recorded category without
a private transcript. A complete readback qualifies only the isolated
configuration fragment, without asserting IKE negotiation or encrypted
traffic.

[Trial 15](../../fixtures/captures/iosxe/c8000v-trial-15/result.json) on
17.18.5 reached the privileged prompt, entered global configuration and set
the synthetic hostname. The guest reported invalid input for the first
[proposal command](ipsec.cfg). The harness stopped there. No proposal children,
policy or readback were attempted. The [status](../../fixtures/captures/iosxe/c8000v-trial-15/status.txt)
records the one-based command index within the IKEv2 test, excluding shared
setup. The regression test checks both this rejection and the independent
offline round trip.

Cisco's [8000V deployment guide](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/GCP/c8000v-deployment-guide-for-google-cloud-platform/deploying-cisco-catalyst-8000v-instance.html)
describes a minimal default feature set in that deployment environment.
A [community report](https://community.cisco.com/t5/routing-and-sd-wan/c8000v-day-0-config-using-custom-data-initial-bootup-feature-set/td-p/5570579)
also reports IPsec command availability varying with the boot level. Neither
source identifies this guest's active feature package or the cause of the
rejection. Check the active boot level, feature package, exact CLI and
entitlement on the intended target before a follow-up trial. The harness
does not change licensing.

For a fresh isolated trial, set `C8000V_IMAGE_PATH` to the verified local
image and create a new private cache for the run. This keeps earlier attempt
records separate. After the runner exits, validate the status independently.

```sh
export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD"
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build && bash lab/c8000v/run.sh ipsec
python3 lab/c8000v/replay_ipsec.py --status "$ROSETTA_CACHE_DIR/captures/c8000v-ipsec-status.txt"
```

A valid status file can describe a rejection. Only a complete status plus
the separately verified readback constitutes a successful configuration trial.

## Traffic engineering on autonomous IOS XE

The [probe plan](te.psv) records the command ID, parent mode and exact text
for each of 19 commands. Each runs in a fresh configuration context in the
same disposable guest. Earlier commands remain active. The probe checks
Ethernet and loopback addressing, MPLS traffic engineering, RSVP bandwidth,
OSPF repairs, two TE tunnels and SR-MPLS activation.

Use a fresh private cache and the locally licensed image described above.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build && bash lab/c8000v/run.sh te
python3 lab/c8000v/replay_te.py "$ROSETTA_CACHE_DIR/captures/c8000v-te.psv"
```

The [replay tool](replay_te.py) checks the plan digest and requires one result
per ID in order. Each row holds an observed CLI status and a flag for an
exact scoped match in the running configuration. Commands with an accepted
prompt but no exact readback can reflect normalization, omissions or defaults.
A reconstructed excerpt groups matches by parent in plan order. The runner
never publishes the complete startup or running configuration. No peer, path
computation, reservation, fast reroute or packet forwarding is tested.

## OSPFv3 link controls

With a verified serial disk and no other network OS active, run `lab/c8000v/run.sh build` followed by `lab/c8000v/run.sh ospfv3`. The isolated snapshot uses two separate Ethernet hubs. The runner checks the starting state and sends the [fixed candidate](ospfv3.cfg) using the [mode-specific prompts](run-c8000v-ospfv3.exp). Process 201 uses the classic IPv6 syntax on GigabitEthernet1. Process 203 uses an explicit IPv6 family and process-qualified controls on GigabitEthernet2.

The file lists 27 inputs including `exit-address-family`. In the 31-step console sequence, steps 4, 15 and 20 are `exit` and step 31 is `end`. The runner reports a rejection only when it recognizes an error response at that step. A timeout or unexpected projection leaves the outcome incomplete. Retain the exact image, release and stop category for any retry.

The [independent verifier](replay_ospfv3.py) checks the candidate, parent and child associations, IP addresses, intervals, priority zero, network mode and typed round trip. It accepts the observed block order and normalizes IPv6 letter case for comparison. [Synthetic console tests](../../tests/opennv/test_c8000v_ospfv3.py) cover success, mismatches, unexpected children, rejection and malformed evidence. Never publish raw console data. A matching projection says nothing about persistence, neighbor establishment or forwarding.

[Trial 1](../../fixtures/captures/iosxe/c8000v-ospfv3/trial-1.json) completed the starting checks and all command prompts. The final target block was incomplete. Its historical digest identifies the original Expect script. The revised script records one bit per candidate line in order, with a 1 only for a scoped match. If the first complete stream lacks expected settings, the runner waits 15 seconds and repeats the query once. Each query starts with an empty collection. The verifier never assembles a result from different queries.

[Trial 2](../../fixtures/captures/iosxe/c8000v-ospfv3/trial-2.json) observed all 31 expected prompts. The first complete post-configuration stream matched all 27 commands in their intended scopes. The [filtered artifact](../../fixtures/captures/iosxe/c8000v-ospfv3/readback.txt) retains only the known candidate, preflight result and matching lines in observed order. Replay checks the artifact digest, scoped commands and their typed interpretation. The original failure remains part of the evidence.

## AAA endpoint-only probe

After building the isolated image, run `lab/c8000v/run.sh aaa`. The sealed [plan](aaa.cfg) tests two named TACACS+ endpoints with a non-default port, per-endpoint timeout and single-connection, plus two named RADIUS endpoints with explicit authentication/accounting ports. Each named group lists its endpoints in reverse order. The preflight rejects any existing target endpoint or group before sending commands. The plan does not enable `aaa new-model` or configure keys, users, method lists, line bindings or authentication attempts.

The runner keeps console output in memory and exports only fixed command outcome labels, exact allowlisted match bits, and an unmodeled-line count. Individual CLI rejections and omitted or normalized values remain visible as partial evidence. A rejected group does not erase endpoint outcomes. The [replay verifier](replay_aaa.py) checks the fixed plan digest, group order and typed parse/translate round trip. [Offline fake-console tests](../../tests/opennv/test_c8000v_aaa.py) cover pre-existing target rejection, successful endpoints, group rejection, malformed result artifacts and raw-output exclusion.

[Trial 1](../../fixtures/captures/iosxe/c8000v-aaa/trial-1.json) stopped at preflight before any endpoint command. [Trial 2](../../fixtures/captures/iosxe/c8000v-aaa/trial-2.json) reached both configuration frames. IOS XE 17.18.5 rejected all four named endpoint declarations and both group declarations with invalid input. The runner skipped 20 dependent steps and matched no scoped lines. It did not send `aaa new-model`. This is a negative result for that sequence only.

The separate `lab/c8000v/run.sh aaa-enabled` trial adds the [single model prerequisite](aaa-new-model.cfg) on a new, disposable, network-isolated boot. Run only in the dedicated guest. Activating AAA can change login behavior. The preflight refuses a preexisting enabled model or target declaration. The post-check requires one explicit global `aaa new-model`. Use `replay_aaa.py --model` for the distinct second artifact format. The endpoint plan stays identical. Neither probe configures login methods, creates users, contacts an outside service or saves startup configuration.

[Trial 3](../../fixtures/captures/iosxe/c8000v-aaa/trial-3.json) used this explicit prerequisite and the same sealed endpoint plan as trial 2. The guest accepted 26 steps including six submode exits. The [scoped result](../../fixtures/captures/iosxe/c8000v-aaa/model-readback.txt) confirms the prerequisite once, 14 endpoint lines and six group lines with the expected member order. No extra line was observed in those blocks. The two boots isolate the prerequisite on this build. Neither test authenticates a user, verifies key material, tests a remote server, saves configuration or checks persistence. The readback file stores match results only. Combine it with the sealed [input](aaa.cfg) for replay.

```sh
python lab/c8000v/replay_aaa.py --model fixtures/captures/iosxe/c8000v-aaa/model-readback.txt
```

The trial 3 digest for the console reader includes one extra blank line at the end of the file, removed after capture. [Replay tests](../../tests/opennv/test_aaa_c8000v_observations.py) account for that byte.

## Stateful NAT64 readback

Run `bash lab/c8000v/run.sh build` and then `bash lab/c8000v/run.sh nat64`
on an otherwise idle network lab. The disposable guest has two disconnected
Ethernet ports. The [plan](nat64.cfg) exercises 16 console steps including
three exits. The [separate 17th step](nat64-pool-variant.cfg) tests an
unverified pool suffix against distinct synthetic addresses.

The reader rejects target settings that predate the trial except for IPv6
routing and the two Ethernet interface headers. It checks command prompts
and compares allowlisted running configuration under the correct parents.
Bits follow command order, omitting submode exits 5, 9 and 12. An accepted
prompt alone earns no readback credit. The [verifier](replay_nat64.py)
checks frame structure, both plan digests and the consistency of command
outcomes with scoped matches. The [model guide](../../docs/cisco-nat64.md)
lists forwarding and topology checks still required.

The shared launch scripts used by the preceding AAA experiment remain
available at [the AAA checkpoint](https://github.com/Open-NV/rosetta/tree/7323d4dbdfc4e71bcad2ff3de876a19d71f02c00/lab/c8000v).

[Trial 1](../../fixtures/captures/iosxe/c8000v-nat64/trial-1.json)
on 17.18.5 matched 12 of 14 tracked lines. The two interface headers
were already present. Both interface activations and the four expected
translation declarations appeared in the ten new matches. The IPv6 permit
entry generated a diagnostic and did not match exactly. There was one
unrecognized line in scope. The extra pool suffix was rejected. These
results leave effective ACL selection and traffic translation open.

```sh
python lab/c8000v/replay_nat64.py fixtures/captures/iosxe/c8000v-nat64/readback.txt
```

### Numbered ACL comparison

The [first runner revision](https://github.com/Open-NV/rosetta/tree/2c5ba5e45230e494921d11092e6562c285f8bac3/lab/c8000v)
preserves the exact launch inputs for trial 1. The [second plan](nat64-numbered.cfg)
changes one command by appending `sequence 10` to the IPv6 permit.
Cisco documents this [optional sequence field](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_ip6-acls-xe.html).
The [NAT64 guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) uses a client prefix distinct from
the synthesis prefix. Both plans keep that separation.

Use `bash lab/c8000v/run.sh build` then `bash lab/c8000v/run.sh nat64-numbered`
only on a licensed, isolated lab host with the prerequisites above.

[Trial 2](../../fixtures/captures/iosxe/c8000v-nat64/trial-2.json) reached
the ACL entry. The runner stopped on an unexpected prompt at the following
exit. It never collected a final readback. That attempt cannot distinguish
a command problem from a console synchronization problem.

[Trial 2 runner](https://github.com/Open-NV/rosetta/tree/e3f80760fa3723ca72f6d376b08083fc96a2c172/lab/c8000v)
is retained in Git. An [offline console test](../../tests/opennv/test_c8000v_nat64.py)
reproduced a mode failure when the previous ACL prompt appeared again before
the exit echo. An optional Tcl capture could retain the previous suffix. The
lab did not retain a raw console transcript to prove the cause on the guest.
The revised runner sets [terminal width](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/system-management/system-management/m_cf-cli-basics.html)
to 160 for the session. It requires the command echo, captures the global
mode explicitly and allows at most two redraws of the prior prompt before
the echo. It sends each planned command once. A wrong post-echo prompt or
absence of an echo still blocks the record.

[Trial 3](../../fixtures/captures/iosxe/c8000v-nat64/trial-3.json) returned
the expected prompt through step 8. The new echo guard saw the step 9 exit
and the expected global configuration prompt. It also classified a
non-success indication during the step. The runner stopped before the
ACL declaration. A diagnostic could reflect asynchronous console output
or a command issue. No final readback was obtained. Neither numbered
trial establishes whether the permit would appear with a sequence.

For a future completed run, the verifier's `--numbered` mode requires
the numbered plan digest and separate alternate-ACE field. A recognized
alternative spelling cannot set the exact-match bit.

## Global IPv4 BGP neighbor settings

This isolated trial targets autonomous Catalyst 8000V 17.18.5. The
[fixed candidate](bgp.cfg) sets a router ID and three external IPv4 neighbors.
It requests TTL security with hop limits of 2, 1 and 254. The second peer
also receives a default origination setting. The third retains inbound updates.
Cisco describes these controls in its [neighbor security guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-neighbor-0.html)
and [IOS XE BGP guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-bgp4.html).
The [Rosetta model](../../docs/bgp-session-policy.md) treats each control as
a separate review decision.

Use the verified image and installed development environment described above.
Run from the project root with no other network guest active.

```sh
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh bgp
bash lab/c8000v/run.sh status
```

[Trial 1](../../fixtures/captures/iosxe/c8000v-bgp/trial-1.json) stopped during the initial section-filtered query. The console reader saw an unexpected line. No BGP configuration was sent. Only the result code was retained, so the exact line and cause cannot be recovered. The [original runner](https://github.com/Open-NV/rosetta/blob/4d6dc19422915fe304573caf92658c62bd6230c6/lab/c8000v/run-c8000v-bgp.exp) and the original verifier can be inspected at that revision.

The retry streams a full running configuration before and after the fixed commands. It requires a single query echo and byte-count header, the lab hostname and an end marker on each pass. It discards unrelated stanzas as they arrive. Banners, truncation, pagination and ambiguous BGP scope fail the check. The parser stores no unfiltered console transcript.

The [console reader](run-c8000v-bgp.exp) requires a fresh image and an
empty BGP section before configuration. It checks for the echoed query,
expected configuration prompts and the exact global BGP section after
configuration. It permits one automatically supplied
`bgp log-neighbor-changes` line and excludes it from candidate intent.
The captured children may differ in order. An unexpected parent, extra
setting, duplicate, rejected command or missing line prevents a successful
capture. The runner removes the guest on exit.

When the status is `complete`, verify the filtered capture independently.

```sh
folder="${ROSETTA_CACHE_DIR:-$HOME/Library/Caches/opennv-rosetta/c8000v}/captures"
python lab/c8000v/replay_bgp.py --status "$folder/c8000v-bgp-status.txt"
python lab/c8000v/replay_bgp.py "$folder/c8000v-readback-verified.txt"
```

[Replay](replay_bgp.py) checks the exact command list, parent scope,
each peer's settings and a typed round trip of the observed lines. The
empty baseline is recorded as a result marker. Only the live runner checks
the original baseline response. The guest has no BGP peers. Establishment,
accepted packet TTLs, default-route advertisements, memory use, restart and
rollback require separate tests.

### Observed global neighbor settings

[Trial 2](../../fixtures/captures/iosxe/c8000v-bgp/trial-2.json) on autonomous 17.18.5 matched the ten expected lines after an empty baseline. Three IPv4 peers retained their respective TTL-security hop counts of 2, 1 and 254. Only the second requested a default route and only the third requested inbound soft reconfiguration. The [filtered readback](../../fixtures/captures/iosxe/c8000v-bgp/readback.txt) includes the sent commands and the separate running-config projection. The [replay test](../../tests/opennv/test_c8000v_bgp_observations.py) checks both trial histories, runner digests and the remaining review requirements.

To check the stored evidence offline, run the following command from the checkout with the project installed.

```sh
python lab/c8000v/replay_bgp.py fixtures/captures/iosxe/c8000v-bgp/readback.txt
```

## BGP process and peer timers

The [fixed candidate](bgp-tuning.cfg) tests global timers, restart settings and a neighbor-specific override in one autonomous IOS XE process. Use a fresh isolated guest and a new external capture directory. As with the neighbor trial, review the image and cache requirements above before running.

```sh
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh tuning
bash lab/c8000v/run.sh status
```

The [runner](run-c8000v-tuning.exp) checks for a clean BGP baseline, records the immediate outcome of each command and independently counts exact lines in the final running configuration under AS 64512. It stores only fixed input text and allowlisted per-command results. A complete trial can include rejections, duplicate lines, absent settings or unavailable readback. A missing line alone cannot distinguish default suppression from a different spelling or an unapplied command.

[Trial 1](../../fixtures/captures/iosxe/c8000v-tuning/trial-1.json) on 17.18.5 accepted all eight commands and matched each once. The [filtered record](../../fixtures/captures/iosxe/c8000v-tuning/readback.txt) cannot be used to reconstruct the surrounding configuration. The 30/90/45 global timers, separate graceful-restart command, restart and stale-path timers of 130/350 and the peer override of 15/45 all coexist in this build. The isolated guest had no connected BGP peer. No timer negotiation, forwarding retention, restart, save or reload was exercised.

To replay the archived results and the simulated error paths offline, run the focused tests. The archived trial pins all eight source inputs and the filtered output by SHA-256.

```sh
python -m pytest -q tests/opennv/test_c8000v_tuning.py
```

## Dual-stack FlexVPN address pools

Run the isolated phase using a fresh cache directory and the verified disk
described above. It uses the [fixed candidate](flex.cfg) and checks for
existing local pools and authorization policies before changing the guest.

```sh
bash lab/c8000v/run.sh build && bash lab/c8000v/run.sh flex
```

[Trial 1](../../fixtures/captures/iosxe/c8000v-flex/trial-1.json) on
autonomous 17.18.5 matched both global address pool declarations. The IKEv2
authorization policy was rejected as invalid input. The next two inputs
therefore ran in global configuration and cannot qualify the policy submode.
Check the image, available feature set and AAA prerequisites independently.
The result establishes neither a cause nor a general exclusion. There was no
client, address allocation, tunnel, packet forwarding or restart test.

```sh
python -m pytest -q tests/opennv/test_c8000v_flex.py
```

The replay verifies the input vector, original runner digests and each
command’s outcome. The public [evidence](../../fixtures/captures/iosxe/c8000v-flex/readback.txt)
retains only the fixed list and per-line results.

## Management interface for a hosted application

The isolated `hosting` mode checks an app ID and the management guest interface in [hosting.cfg](hosting.cfg). The [17.18 programmability reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/1718/b_1718_programmability_cr.pdf#page=25) describes the management gateway submode. The runner first checks for existing application declarations and IOx. It skips the child command unless the router enters the documented parent mode. A different configuration prompt is inconclusive. An explicit CLI error is a rejection. Any extra child or missing line prevents an exact readback. It never enables IOx or installs or starts an application.

Use a fresh cache directory outside the repository, the verified disk and an empty lab slot.

```sh
bash lab/c8000v/run.sh build && bash lab/c8000v/run.sh hosting
```

[Trial 1](../../fixtures/captures/iosxe/c8000v-hosting/trial-1.json) timed out after the app ID on autonomous IOS XE 17.18.5. The child was never sent. The first trial has no device verdict.

[Trial 2](../../fixtures/captures/iosxe/c8000v-hosting/trial-2.json) checked for a return to global mode and unexpected submodes as well as explicit CLI errors. The retry returned to global configuration after the app ID without a recognized parser verdict. The management interface command was skipped. The runner could not verify the running configuration. Neither acceptance nor rejection was established. The runner sent no IOx enable, installation or start command.

The [filtered record](../../fixtures/captures/iosxe/c8000v-hosting/readback.txt) contains only the fixed candidate and per-line status values. The replay tests compare the hashes and typed vector, then verify that the missing IOx dependency stays visible.

```sh
python -m pytest -q tests/opennv/test_c8000v_hosting.py tests/opennv/test_c8000v_hosting_evidence.py
```

## Unscheduled IP SLA tracking and static route readback

The opt-in `track` mode uses a fresh isolated C8000V guest and [track.cfg](track.cfg). It configures documentation-only addresses on GigabitEthernet1 and GigabitEthernet2, an unscheduled `ip sla 101` ICMP echo definition, `track 101 ip sla 101 reachability`, a tracked primary static route, and a higher-distance floating backup route. The primary omits the default administrative distance so running-config readback does not depend on IOS printing an explicit `1`.

Run it with `lab/c8000v/run.sh track`. The runner checks that neither target interface has a preexisting positive address or description and that SLA 101, track object 101, and the destination prefix are absent. It exits interface, SLA, and track submodes explicitly before the next configuration section. It does not add `ip sla schedule`, inspect operational state, probe a peer, or test failover. The container has no network and both interface admin state and route state are outside the evidence claim.

The runner scans a bounded `show running-config` response. It binds selected
descriptions and positive addresses to the expected interfaces and ignores
unrelated interface defaults. Unexpected selected values and extra IP SLA
settings make the comparison unavailable. The filtered record retains
only the candidate and result labels. Raw console lines remain private.

[Trial 1](../../fixtures/captures/iosxe/c8000v-track/trial-1.json) on autonomous
17.18.5 accepted all 13 commands. Each [readback marker](../../fixtures/captures/iosxe/c8000v-track/readback.txt)
records one match. The trial used the [pinned runner](https://github.com/Open-NV/rosetta/tree/492c449393e8164edc3b8e379206ba4123b105ab/lab/c8000v).
The report includes SHA-256 digests of all nine runner and input files.

A subsequent change stops further candidate writes after a rejection or an
unexpected configuration prompt. The [console tests](../../tests/opennv/test_c8000v_track.py)
simulate these failures. The changed prompt handling has not been run on
the guest. The echo context follows the [IOS XE IP SLA guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_sla_icmp_echo.html).
A status of `complete` means collection ended. [Replay](replay_track.py)
now exits with code 2 for a valid capture with an unconfirmed command or
readback and code 1 for malformed evidence. Only all matches return 0.
Run the archived test without starting a VM.

```sh
python3 -m pytest -q tests/opennv/test_c8000v_track_evidence.py
```

## Dual-stack policy readback

Run `bash lab/c8000v/run.sh policy` with the other lab guests stopped. The [fixed candidate](policy.cfg) creates two prefix lists, an ordered AS-path ACL, a numbered standard community list and two unattached route maps. It introduces no peer, prefix advertisement, permanent configuration write or traffic generator.

The [collector](run-c8000v-policy.exp) first checks for existing definitions in the selected namespaces. It checks each command prompt, stops applying statements after a rejection and scans the running configuration under the expected router hostname. The export records only fixed command results, observation indices and an allowlisted IPv6 spelling. It discards unrelated running text. The [replay checker](replay_policy.py) requires one copy of every expected row, the correct parent for each child and the declared order of both unsequenced filters. A completed collection can still have a nonzero result.

[The regression inputs](../../tests/opennv/test_route_metric_plans.py) check both prefix-length intervals and both route-map actions. [The metric guide](../../docs/route-metrics.md) lists the separate controls needed for route advertisement and forwarding.

## Global BGP prefix limits

Use one fresh, private `ROSETTA_CACHE_DIR` per run. Verify that the first guest has been removed before launching the second.

| Runner command | Fixed candidate and observation |
|---|---|
| `bash lab/c8000v/run.sh limits` | [Nine peers](bgp-limits.cfg) with distinct caps and actions. The post-check requires a literal global line. |
| `bash lab/c8000v/run.sh limitdefaults` | [Five peers](bgp-limitdefaults.cfg) with explicit and omitted 75, a restart control at 85 percent, warning-only and discard-extra. The probe distinguishes the full and shortened spellings. |

The [console reader](run-c8000v-tuning.exp) verifies that the initial configuration has no positive BGP process, sends the fixed commands and scans the full running configuration. Only the matching global `router bgp 64512` process qualifies. An address-family statement cannot satisfy a global neighbor check. The sanitized output records the submitted text and an acceptance result and readback label for each line.

The [first run](../../fixtures/captures/iosxe/c8000v-limits/trial-1.json) on 17.18.5 accepted all 20 commands. The check found 19 exact lines. The explicit `maximum-prefix 180 75` was absent at that spelling. This trial alone could not identify a shorter form.

[Projection code](limit_projection.py) reconstructs only uniquely identified lines in input order from the second probe. It fails on any rejected, unavailable, duplicate or missing observation. The [tests](../../tests/opennv/test_c8000v_limit_projection.py) cover all 16 combinations of the four default-sensitive lines. Neither mode connects a BGP peer, changes a physical interface, saves configuration or verifies effective enforcement.

In the [first five-peer trial](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-1.json), all commands were accepted, but the first scan confirmed only the process and router ID. This cannot resolve the earlier threshold discrepancy. The revised runner keeps the immediate scan in `c8000v-limitdefaults-initial.txt`. It waits 30 seconds before a second full query in the container. If the first query has invalid framing, the runner stops probing and retains unavailable results. The two files must be reviewed separately. [Emulated console tests](../../tests/opennv/test_c8000v_tuning.py) include late appearance of neighbors and malformed responses.

In [five-peer trial 2](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-2.json),
the [immediate scan](../../fixtures/captures/iosxe/c8000v-limitdefaults/initial-2.txt)
identified all 12 settings. Its [projection](../../fixtures/captures/iosxe/c8000v-limitdefaults/initial-projection-2.cfg)
preserves the shortened forms. The [delayed scan](../../fixtures/captures/iosxe/c8000v-limitdefaults/readback-2.txt)
lacked a recognized command echo. All 12 results in that scan are unavailable.
An unavailable final scan cannot establish that the lines disappeared.

The runner now requests a fresh privileged prompt after the wait. A login,
unexpected output or an incorrect mode prevents a second query. Replay the
two sanitized artifacts together with `project(final, initial=immediate)`.
A missing initial line may become visible. An initially confirmed setting
must retain its spelling. Duplicate or unavailable results in either scan,
a changed command outcome or missing final lines prevent paired projection.
The checker retains the distinction between the two scans even when only
one can be projected.

In [five-peer trial 3](../../fixtures/captures/iosxe/c8000v-limitdefaults/trial-3.json),
the first post-configuration query failed the framing checks. The runner
skipped the delayed query. Both saved files represent one unavailable
observation. The new prompt check was exercised in the console simulations
only. Recheck on a stable console before drawing a conclusion about
repeatability or effective defaults.

## Dual-stack source validation

`bash lab/c8000v/run.sh urpf` uses the [fixed candidate](urpf.cfg)
on a fresh autonomous image with two unconnected virtual Ethernet ports.
Build the runner first with `bash lab/c8000v/run.sh build`. Use the local
Rosetta environment for the offline replay step. Keep the private image,
cache and session output out of the repository.

The first port tests both strict forms. The second tests loose IPv4
and loose IPv6 with a named exception ACL. The trial records the actual
commands sent and explicit CLI rejection separately from exact allowlisted
lines in three running configuration sections. The [decoder](replay_urpf.py)
checks section ownership and accepts reordering within one port. A rejected
parent means its children were skipped. A prompt on its own is insufficient
for a positive result. A rejected probe with an absent statement is a valid
negative observation. The runner can return zero for a consistent negative
observation, so check the outcome of each probe.

This is a readback experiment. The capture omits other configuration
and cannot demonstrate packet drops, routing symmetry, ACL hit counts,
managed-mode support, or persistence across a reload.

The [four attempts on 17.18.5](../../docs/urpf.md#strict-and-loose-probes-on-separate-ethernet-ports)
leave the IPv6 ACL comparison open. The first attempt has a partial
capture, the other three have status records only. The current runner
checks two different section filters when the ACL prompt is confirmed.
It rejects a missing, extra or misplaced entry. If the first filter is
unsupported or the ACL command was rejected, it checks a framed running
configuration in memory. An unexpected reply cannot count as an explicit
CLI rejection. Before relying on the ACL, repeat on an isolated console
and check the named parent, sequence and permit entry together with the
interface reference. Test actual exception counters with a disjoint
source prefix and a valid return-path control.
## EoGRE serial evidence

The sixth trial matched 37 settings in both reads. The first trial had five unstable selections, and trials two through five stopped without a complete comparison. See the [selected per-interface comparisons](../../docs/iosxe-eogre.md#catalyst-8000v-171805-observations).

## Detached AAA lists and view definitions

Reserve the single lab slot and use a new private cache for each launch. Run `bash lab/c8000v/run.sh build` before the experiment. Each command below starts a separate disposable guest. Confirm removal before running another image.

- `bash lab/c8000v/run.sh accounting` uses [19 fixed inputs](accounting.cfg), including explicit activation. No login list is attached. It saves the command status and exact presence bits in a zero-target baseline and two subsequent running configuration reads. The [first capture](../../fixtures/captures/iosxe/c8000v-accounting/trial-1/observations.json) retained 16 exact matches. The two matched configurations are projections in plan order.
- `bash lab/c8000v/run.sh audit` runs the [follow-up](audit.cfg) with controls for RADIUS, TACACS+, disabled accounting and detached SNMP views. It retains only admitted lines in sorted order, counts unclassified statements within the selected scopes and records diagnostic categories without their messages.

A return code of 3 flags a readback or diagnostic difference. Inspect the sanitized observations before assigning a cause. The guest has no connected collector or SNMP client. Never apply these examples to a live access path.

## Management and capture parameters

Use the [saved observations](../../docs/iosxe-management.md) for routine tests. To repeat the live experiment, build the runner with `bash lab/c8000v/run.sh build` and run `bash lab/c8000v/run.sh management` in a fresh cache after all other lab guests have stopped. It uses one isolated snapshot with two disconnected Ethernet ports. The [fixed commands](management.psv) are checksum-verified before boot. The serial reader checks a baseline and two complete running configurations. The [offline reader](management_report.py) reconstructs only exact matches.

The [management script](run-c8000v-management.exp) supplies fresh random material for the synthetic user, checks its privilege without storing any credentials and recognizes only the exact synthetic banner. No login, applet execution, file transfer or external connection is part of this test. It checks temporary capture parameters twice before issuing the removal command. There is no capture start or payload display. The guest and its temporary configuration disappear on teardown.

## Check the reported software levels

The `levels` run checks what the standalone router reports about its software. It takes two readings of `show version` and `show license summary` in one boot. It skips the packet capture setup and the filtered running configuration query that timed out in the previous survey. Only recognized labels go into the result. The runner never sets a license level or registers the router.

Our [first attempt](../../fixtures/captures/iosxe/c8000v-levels/trial-1/provenance.json) timed out when the shared runner tried to set up a test hostname. The dedicated check now stays at the factory command prompt and only sets terminal length and width for that session.

The [second boot](../../fixtures/captures/iosxe/c8000v-levels/trial-2/provenance.json) took 19 minutes and 45 seconds including setup and cleanup. Both reads identified the autonomous Catalyst 8000V running IOS XE 17.18.5. The license summary twice reported no licenses in use. We could not identify the current or next package. This finding applies to this guest alone.

Replay the saved observations in seconds without starting Docker.

```sh
python -m lab.c8000v.survey_report --levels fixtures/captures/iosxe/c8000v-levels/trial-2/levels.psv
```

For a fresh measurement, use the verified image and a private cache after rebuilding the local runner. From the repository root, run the following commands.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh levels
python -m lab.c8000v.survey_report --levels "$ROSETTA_CACHE_DIR/captures/c8000v-levels.psv"
```

The [batch scheduler](../README.md#parallel-lab-batches) also accepts `--iosxe levels`. For that option, use the `c8000v/captures` directory in the private batch folder. A completed boot can still leave the package unknown. The reader requires matching version observations, an identifiable platform, release and mode, and one current and next value for each package row. A missing or ambiguous table yields `null`. The separate usage output cannot establish entitlement or explain a specific command rejection.

Cisco describes the [current and next reboot columns for Catalyst 8000V](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/configure-licenses-throughput-c8000v.pdf#page=5).

## Software levels and inactive capture points

Use the saved reports for ordinary testing. A new `survey` boot checks software information and two temporary Ethernet capture setups in one isolated guest. It leaves licensing unchanged. It never starts recording, displays buffers, sends traffic or exports data.

Follow the image verification and build instructions above. With a fresh private `ROSETTA_CACHE_DIR` and no other network guest, run `bash lab/c8000v/run.sh survey`. The [survey reader](run-c8000v-survey.exp) checks the named parameter and status views twice for each point, removes the point and queries the remaining state before trying the next point. It then compares two sets of filtered software queries. The reader retains only fixed labels. The host receives no raw version output, account details, serial number or console transcript.

Run `python -m lab.c8000v.survey_report "$ROSETTA_CACHE_DIR/captures/c8000v-survey.psv"` to replay a complete report. An incomplete run exits with an error. If both point checks finished before a later timeout, a separate `.psv.points` checkpoint can remain in the private cache. The full report requires the software results as well. Never concatenate results from separate boots.

The [first survey attempt](../../fixtures/captures/iosxe/c8000v-survey/trial-1/provenance.json) used an earlier reader. It reached privileged mode but timed out in the first group of queries. No capture commands were sent. Later readers identify the exact query, filter version and usage output on the router, handle additional terminal control sequences and save the inactive point checks first. The original timeout has no confirmed cause.

Replay the two [inactive capture point checks](../../docs/iosxe-management.md#inactive-capture-points) from the second attempt without starting a guest.

```sh
python -m lab.c8000v.survey_report --points fixtures/captures/iosxe/c8000v-survey/trial-2/points.txt
```

The second attempt timed out on `show running-config | include ^license boot level`. Only the point checks survived. Before another run, save the version and summary results separately and isolate the slow command.

## DHCPv6 prefix delegation

Run `lab/c8000v/run.sh build` and then `python -m lab.batch --iosxe dhcpv6-pd`
from the repository root with the verified private image available. The
[base plan](dhcpv6-pd.psv) and [association ID checks](dhcpv6-iaid.psv)
send 24 commands in one boot, including two
local pools, static reservations, automatic delegation and Ethernet attachment.
The run checks that targets are absent before it starts, then checks each
command in its original context in two independent running configurations.

The output contains only case IDs, command outcomes and two selections.
Each selection is `1` for an exact match, `0` for no match, `omitted`
for an absent association ID on an otherwise matching command, or a
precomputed `id-…` label for a specific alternative spelling. Labels
are generated from the synthetic plan. No free-form device output is saved.
Only two exact matches score a pass. The [offline reader](replay_pd.py) rejects missing, reordered and contradictory
results. A missing match can mean different output formatting or an omitted
default. The probe cannot establish what a DHCP client receives.

### What the Catalyst returned

Both trials used standalone IOS XE 17.18.5. Each started with an empty
target configuration and read the running configuration twice.

| Trial | Same spelling twice | Same ID with different spelling | Rejected | Matched once | No exact match on either read |
|---|---:|---:|---:|---:|---:|
| [First 16 commands](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-1/provenance.json) | 8 | — | 2 | 1 | 5 |
| [Repeat with 8 additional ID cases](../../fixtures/captures/iosxe/c8000v-dhcpv6-pd/trial-2/provenance.json) | 12 | 8 | 3 | 1 | 0 |

The first run checked only the submitted spelling. The second also checked
a fixed set of alternate spellings. For example, the router returned
`iaid 00000010` for `iaid 10` and `iaid 0000001A` for `iaid 1a`. Both
reads kept the explicit zero. The router rejected `iaid 4294967295`,
`iaid 0x10` and a single `lifetime infinite`. It kept `iaid FFFFFFFF`
and the pair `lifetime infinite infinite`.

The strict batch returned a nonzero status both times. The second run had
12 exact matches and 12 other outcomes. The [offline replay](../../tests/opennv/test_c8000v_pd_observations.py)
independently checks the original and saved forms of the 20 stable settings
and ensures all three rejected forms fail conversion. The first run saw
the automatic pool association only once. The second saw the Ethernet
attachment only once. Keep both discrepancies open until interface and
client checks can explain them. Neither trial measured leases or forwarding.

## Dual-stack access list traffic

With the local image prepared, run `bash lab/c8000v/run.sh acl-portable` using a fresh private `ROSETTA_CACHE_DIR`. The [test instructions and saved results](../../docs/openconfig-acl.md#repeat-the-live-trials) explain the port directions, expected packets and offline replay. Check the replay exit code before treating the observation as complete.

## Check temporary capture filters on two Ethernet ports

The `epc` lab uses a fresh autonomous Catalyst 8000V snapshot and two private QEMU Ethernet links. Each peer sends only fixed synthetic IPv4 UDP frames. The container has no host networking or mounted host directories. The runner retains settings and counters. It never asks for a packet listing, buffer dump or file export.

| Point | Port | Selected source and destination | Circular buffer |
|---|---|---|---|
| IN1 | GigabitEthernet1 in | 192.0.2.53 to 198.51.100.10 | 5 MB |
| OUT2 | GigabitEthernet2 out | 192.0.2.53 to 198.51.100.10 | 10 MB |
| REV2 | GigabitEthernet2 in | 198.51.100.10 to 192.0.2.53 | 5 MB |

Each point has a 60 second upper limit. The runner uses one at a time. The [console script](run-c8000v-epc.exp) sends fixed commands from the repository. The script takes no configuration from the user and never saves a startup configuration.

1. Establish forwarding in each direction and confirm there are no existing capture points.
2. Read the parameters and inactive status twice. Check that the same filter, port, direction and buffer come back.
3. Start the point and send four packets that should be excluded. Two have a different source address and two travel in the opposite direction from the selected pair. Check the buffer for zero packets.
4. Send three matching packets and check the count again. [The synthetic peers](epc_peer.py) check the full forwarded frames independently, including the changed Ethernet headers, TTL and IPv4 checksum. A missing control packet or a duplicate fails the forwarding check.
5. Stop the point and check its count, clear the buffer, check for zero again, then remove the point and check the inventory.

A buffer count measures how many packets were retained. It cannot establish packet identity on its own. No timeout expiry, buffer wrap, export, high-rate loss, physical port or managed edge is tested. The two forward trials combine port and direction changes. Hold the port and packet flow fixed when isolating direction in a follow-up test.

The [Cisco router guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_nm-packet-capture-xe.html) documents the temporary settings. A [Cisco Community example](https://community.cisco.com/t5/%EB%84%A4%ED%8A%B8%EC%9B%8C%ED%81%AC-%EC%9D%B8%ED%94%84%EB%9D%BC-sr-%EC%BB%AC%EB%A0%89%EC%85%98-%EB%AC%B4%EC%84%A0-sr-%EC%BB%AC%EB%A0%89%EC%85%98/ios-xe-epc-embedded-packet-capture-%EC%9D%84-%EC%82%AC%EC%9A%A9%ED%95%9C-%ED%8C%A8%ED%82%B7-%EC%BA%A1%EC%B2%98-%EB%B0%A9%EB%B2%95/ta-p/5575218) illustrates the parameter and buffer views. The [Rosetta setup commands](../../docs/capture-plan.md) read and translate only the declarative portion.

For a new measurement, follow the image and capacity instructions above and use a new private cache. The [batch scheduler](../README.md#parallel-lab-batches) also accepts `--iosxe epc`.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/c8000v/run.sh build
bash lab/c8000v/run.sh epc
python -m lab.c8000v.replay_epc "$ROSETTA_CACHE_DIR/captures/c8000v-epc.psv"
```

The reader exits with status 1 for failed comparisons and status 2 for incomplete or unrecognized records. A successful boot alone does not qualify any filters.

### First attempt

The [saved prefix](../../fixtures/captures/iosxe/c8000v-epc/trial-1/partial.txt) contains 16 complete rows. The two parameter views agree on the port, filter, buffer and 60 second limit. The router reported the buffer as `size 5 circular`. Four excluded packets reached their peers while the capture stood at zero. Three matching packets then reached their peer. We recovered the partial report before a console timeout removed the guest. The counter for those three packets and later cleanup are unknown.

Cisco's [capture example](https://www.cisco.com/c/en/us/support/docs/routers/sd-wan/221087-configure-and-troubleshoot-a-dhcp-server.pdf#page=24) shows an additional confirmation when clearing a buffer. We could not identify the exact command that timed out in the first attempt. The revised reader writes each observation immediately, preserves incomplete runs separately and acknowledges only the specific clear prompt for the three temporary test buffers. An unrelated confirmation, login or license prompt cannot authorize a clear.

### Second attempt

[Standalone 17.18.05](../../fixtures/captures/iosxe/c8000v-epc/trial-2/provenance.json) completed all three points in a single boot. The [records](../../fixtures/captures/iosxe/c8000v-epc/trial-2/observations.psv) retain known fields, counters and explicit labels for unrecognized lines. No packets were archived.

| Point | Controls delivered | Counter after controls | Matches delivered | Counter after matches | After stop | After clear |
|---|---:|---:|---:|---:|---:|---:|
| [IN1](../../fixtures/captures/iosxe/c8000v-epc/trial-2/in1-setup.txt) | 4 | 0 | 3 | 3 | 3 | 0 |
| [OUT2](../../fixtures/captures/iosxe/c8000v-epc/trial-2/out2-setup.txt) | 4 | 0 | 3 | 3 | 3 | 0 |
| [REV2](../../fixtures/captures/iosxe/c8000v-epc/trial-2/rev2-setup.txt) | 4 | 0 | 3 | 3 | 3 | 0 |

Every point reported zero drops and an empty inventory after removal. IN1 and OUT2 returned the requested parameters twice. REV2 returned all four requested settings twice and one extra unrecognized setting on its second read. The status and clearing views also contained unclassified lines. The three traffic checks pass. The overall result remains open for review.

Replay the observations offline with the following command. The expected exit status is 1 because of the unclassified lines. The regression tests require both the matching counts and the remaining differences.

```sh
python -m lab.c8000v.replay_epc fixtures/captures/iosxe/c8000v-epc/trial-2/observations.psv
```

A follow-up test should isolate the extra setting, change only the selected direction and exercise timeout expiry without stopping early. The earlier run and this one never used the same settings on a physical switch.
