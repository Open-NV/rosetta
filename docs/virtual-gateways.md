# Ethernet virtual gateway checks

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
