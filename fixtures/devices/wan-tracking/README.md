# Overlapping partner routes on Ethernet

Two partners independently use the same destination, directly connected
address and next hop. Distinct VRFs and route distinguishers preserve the
boundaries. These synthetic configurations are for offline checks only.

| Profile | Partner 101 | Partner 202 |
|---|---|---|
| [IOS](ios.cfg) | Interface-sourced echo 1200 and numeric track 101 | Address-sourced echo 1201 and numeric track 202 |
| [Autonomous IOS XE](iosxe.cfg) | Same primary and backup paths using a VRF definition | Same addresses in a second VRF |
| [Managed IOS XE](iosxe_sdwan.cfg) | Service VPN 101 and numeric interface tracker 101 | Service VPN 202 and named TCP endpoint tracker REMOTE |

The [tests](../../../tests/opennv/test_partner_route_isolation.py) check the
binding of each probe, track object and route. They compare a rendered
configuration and deliberately swap trackers, omit a backup and change a
distance. A changed configuration can still parse and resolve every reference.

The [route command sources](../../../docs/tracked-static-routes.md),
[probe grammar](../../../docs/ios-sla-vrf.md) and
[managed tracker sources](../../../docs/managed-tracker-variants.md)
describe the assumed forms. The autonomous probes have no schedule.
The managed sample requires a compatible Manager and an onboarded device
before any operational test. Nothing here proves isolation of live forwarding,
route installation or automatic failover.

Before deploying, validate reachability of each next hop in its own VRF.
Check that a failure on the first path affects only that partner's route and
that recovery restores the intended preference. Compare the second VRF and
global table during each transition. Test upstream loss independently of
Ethernet carrier loss.

## Exercise larger inputs

Run `PYTHONPATH=. python3 tools/tracking_scale.py` from the repository root
with the development environment active. The [generator](../../../tools/tracking_scale.py)
builds and verifies 250 destination pairs per profile. Use
`PYTHONPATH=. python3 tools/tracking_scale.py --native iosxe --pairs 3`
to print the six routes and their dependencies. This command only prints
synthetic configuration. See [how the comparison works](../../../docs/scale.md#overlapping-ethernet-handoffs).
