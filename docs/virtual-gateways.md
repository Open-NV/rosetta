# Ethernet virtual gateway checks

## Two Arista routers and one client

**The same client reached the remote address through either router.** Two cEOSarm Lab 4.35.8M guests used virtual address 192.0.2.100, group 42 and VRRPv2. The client at 192.0.2.99 learned the virtual MAC `00:00:5e:00:01:2a` once through ARP. The lab pinned that entry for the remaining phases. It counted replies at the client and checked which router returned them.

| Change | Left router, priority 120 | Right router, priority 110 | Client replies | Return path |
|---|---|---|---|---|
| Start both | Master | Backup | 2 of 2 | Left |
| Disable the left group | Absent | Master | 2 of 2 | Right |
| Disable both groups | Absent | Absent | 0 of 2 | None |
| Restore the right group | Absent | Master | 2 of 2 | Right |
| Restore the left group | Master | Backup | 2 of 2 | Left |

These are [observed results](../fixtures/captures/eos/vrrp-pair/trial-3.json). At each step the runner checked both running configurations and waited for three matching role samples. It checked the roles again after probing. Two independent clients also tested each router through its physical address, the virtual address, then its physical address again. Both physical paths stayed up across all five steps. Only the elected router forwarded through the virtual address.

The [first attempt](../fixtures/captures/eos/vrrp-pair/trial-1.json) showed both routers as Master. The test link discarded valid 54-byte advertisements. The corrected link checks the [VRRPv2 packet format](https://www.rfc-editor.org/rfc/rfc3768.html#section-5), including the authentication data and both checksums. The [second run](../fixtures/captures/eos/vrrp-pair/trial-2.json) passed the election and two independent client checks. The third added the shared client. The [replay tests](../tests/opennv/test_vrrp_pair.py) compare the selected gateway port on both routers with an [IOS to OpenConfig to EOS translation](openconfig-vrrp.md).

The private software link delivers the client's traffic to both routers. Each router has its own isolated copy of the remote subnet with a responder at 198.51.100.2. Client traffic stays separate from the election packets. This setup checks which router answers with an unchanged gateway MAC after the election settles. It cannot measure interruption length, switch MAC learning, failure of an entire router, or physical forwarding.

To repeat, follow the [image prerequisites](../lab/README.md) and run `python -m lab.eos.vrrp.pair` from the repository root. The runner checks the local archive, uses two private Docker guests capped at one CPU and 3 GiB each, and prints a fresh private observation directory. It removes both guests on exit. The relay accepts only the two routers' group 42 advertisements and the shared client's specific ARP and echo exchanges. For offline replay use `python -m pytest -q tests/opennv/test_vrrp_pair.py tests/opennv/test_vrrp_wire.py`.

## Single-router checks

The [EOS configuration](../lab/eos/vrrp/candidate.cfg) and [VyOS commands](../lab/vyos/vrrp/candidate.set) use the same synthetic links and group 42. The client at 192.0.2.102/29 sends to a different subnet, 198.51.100.2/30. Its host route points first to the router at 192.0.2.101, next to the virtual address 192.0.2.100, then to the router again. Each change verifies the route and clears the matching neighbor cache. Direct paths bracket the virtual path so a broken link cannot satisfy the disabled check.

For each guest, check the applied configuration, disable the group and then remove only the disable command. A single router can demonstrate local gateway behavior. It cannot establish peer election, preemption between routers, split-brain handling, endpoint convergence on a real switch, persistence across boot or hardware forwarding.

## Arista cEOSarm Lab 4.35.8M

The [Arista VRRP guide](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) covers the IPv4 address, priority, explicit shutdown and display commands. The [first](../fixtures/captures/eos/vrrp/trial-1.json) and [second](../fixtures/captures/eos/vrrp/trial-2.json) runs recorded the expected traffic but could not verify the role. The second record showed a column before the VRID and no group row on shutdown. Both failed role checks stay in the corpus.

In the [third run](../fixtures/captures/eos/vrrp/trial-3.json), the checker matched the table header, device, group, version, priority, state and address. An empty response fails. A header-only response records an absent group with no inferred role. Question marks in the stored cells replace values outside the allowlist. Configuration captures contain only the scoped candidate lines.

| Phase | Running configuration | Local group row | Direct before | Virtual | Direct after |
|---|---|---|---:|---:|---:|
| Active | [9 lines](../fixtures/captures/eos/vrrp/active.cfg) | Master | 2/2 | 2/2 | 2/2 |
| Disabled | [10 lines](../fixtures/captures/eos/vrrp/disabled.cfg) | Absent | 2/2 | 0/2 | 2/2 |
| Restored | [9 lines](../fixtures/captures/eos/vrrp/restored.cfg) | Master | 2/2 | 2/2 | 2/2 |

## VyOS rolling 2026.12.24-0014

The [VyOS VRRP reference](https://docs.vyos.io/en/rolling/configuration/highavailability/) describes group configuration and the disable flag. The [first run](../fixtures/captures/vyos/vrrp/trial-1.json) stopped before configuration. A preflight for a standalone Python file had been reused inside the ZIP probe. The new preflight checks the ZIP location on the guest RAM filesystem, privilege, configuration template, four NIC identities and absence of uplinks.

The [second run](../fixtures/captures/vyos/vrrp/trial-2.json) completed three commits. After each commit the guest checked the virtual address on eth0 in three consecutive samples. This tests local address ownership. It makes no assertion about the daemon's displayed role. Only the allowlisted command tokens and quote positions cross the console, in candidate order.

| Phase | Applied commands | Kernel VIP | Direct before | Virtual | Direct after |
|---|---|---|---:|---:|---:|
| Active | [6 commands](../fixtures/captures/vyos/vrrp/active.set) | Present | 3/3 | 3/3 | 3/3 |
| Disabled | [7 commands](../fixtures/captures/vyos/vrrp/disabled.set) | Absent | 3/3 | 0/3 | 3/3 |
| Restored | [6 commands](../fixtures/captures/vyos/vrrp/restored.set) | Present | 3/3 | 3/3 | 3/3 |

## Repeat the checks

From the repository root, run `.venv/bin/python -m pytest -q tests/opennv/test_virtual_gateways.py` for offline replay, including rejection of incomplete evidence and command drift. This requires no image.

For a fresh run follow the [isolation and image prerequisites](../lab/README.md). Use `bash lab/eos/run.sh vrrp` with a fresh local capture directory. Confirm the named guest was removed and the VM process is gone before `bash lab/vyos/run.sh vrrp`. Each runner uses a single guest with two private software endpoints. Keep the licensed image, console authentication and unfiltered logs outside Git. Inspect the generated records and record any failure separately before adding a new trial.

## Offline combinations

The [cross-feature suite](../tests/opennv/test_gateway_combinations.py) combines the stored examples into 262 configurations. Each runs in forward and reverse section order. The tests compare the parsed and rendered results with the merged frozen models of the component cases. They include 18 combinations for each of IOS, autonomous IOS XE and NX-OS, 80 for IOS XR and 128 for managed XE. Command order within a section stays fixed. Another 78 tests vary line endings and inject an unsupported command, preserving the transaction boundary where one exists. These combinations stress the translator. They do not describe validated network topologies.
