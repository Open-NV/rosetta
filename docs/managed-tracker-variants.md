# IOS XE SD-WAN endpoint tracker variants

[Cisco’s role guidance](https://www.cisco.com/c/en/us/support/docs/routers/sd-wan/222761-understand-catalyst-sd-wan-tracker-usabi.html) assigns named endpoint and gateway trackers to controller-mode SD-WAN. For autonomous SD-Routing use object tracking under **Active probes**. The inventory separates those workflows so a local IP SLA check cannot count as validation of a Manager-attached endpoint tracker.

The strict `iosxe_sdwan` profile models static-route tracker definitions with an IPv4 endpoint, optional TCP or UDP port, optional `threshold`, `interval`, and `multiplier`, and an optional explicit `track NAME endpoint-tracker` object. It also models documented IPv4 service-VPN route association with `ip route vrf ... distance track name NAME`. Cisco documents the CLI grammar as `endpoint-ip ip-address [ tcp port-number | udp port-number ]`; it requires an endpoint IP before the tracker can commit. See the [Cisco tracker command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html).

Cisco’s [IOS XE Catalyst SD-WAN 17.x route tracking guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/track-static-routes-for-service-vpns.html) lists IPv4 static-route tracking beginning in 17.6.1a and TCP/UDP endpoint trackers beginning in 17.9.1a. The command reference says the `endpoint-ip` command was introduced in 17.7.1a. Use 17.9.1a or later for TCP/UDP unless release-specific qualification establishes earlier support.

## Supported definition examples

```text
endpoint-tracker ICMP-CHECK
 tracker-type static-route
 endpoint-ip 192.0.2.53
 threshold 100
 interval 20
 multiplier 1
track ICMP-CHECK endpoint-tracker

endpoint-tracker HTTPS-CHECK
 tracker-type static-route
 endpoint-ip 192.0.2.54 tcp 443
 threshold 250
 interval 30
 multiplier 2
track HTTPS-CHECK endpoint-tracker

endpoint-tracker DNS-CHECK
 tracker-type static-route
 endpoint-ip 192.0.2.55 udp 53
 threshold 300
 interval 60
 multiplier 3
track DNS-CHECK endpoint-tracker
```

The profile accepts interval values from 20 through 600 seconds. Cisco’s command reference and Manager parameter table specify this range, while the same Cisco guides include sample CLI with `interval 10`. Because those documents conflict and the range is explicit, this profile rejects 10 until release-matched device evidence resolves the discrepancy.

The hardware examples `iosxe-sdwan-tracking-ip` and `iosxe-sdwan-tracking-tcp` both use `interval 10`, so strict parse rejects them during YANG validation. Changing only the interval to 20 makes both definitions round-trip. The TCP example includes `track TEST-HTTPS endpoint-tracker`; the IP example omits that command. Neither example includes an `ip route ... track name ...` command.

`track NAME endpoint-tracker` creates the track object. A route uses that object by naming it in `ip route vrf <vpn> <prefix> <mask> <next-hop> <distance> track name <tracker>`. The profile represents the route as a `vrf-static-route` with `profile: iosxe_sdwan`, `distance`, and `tracker`. The tracked route form is limited to numeric managed service VPN IDs, IPv4 prefixes and next hops, and a distance from 1 through 255. Translation to other platform profiles is rejected. Closed-world reference checks require the tracker definition and its explicit `track NAME endpoint-tracker` object in the candidate; VRF definitions can be supplied through the checker’s normal implicit-VRF option when they live outside the fragment.

The profile rejects DNS-name and API-URL endpoints, IPv6 endpoint addresses, tracker groups, non-static-route tracker types, duplicate settings, and malformed protocol/port pairs. Those forms are outside this model’s current scope.

## Validation limits

Local parse/render checks verify only that route and tracker definitions project consistently. `check_references` and standalone `check_device` checks catch a missing tracker or missing `track` object but do not verify Manager preview acceptance, endpoint reachability, tracker state, or failover. For TCP and UDP, qualify the target release and listener behavior separately. Before relying on route failover, verify the configured route and tracker state on the target platform.

## References

- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference, Tracker Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-tracker.html): endpoint grammar, option ranges, release history, and command examples.
- [Cisco Catalyst SD-WAN Systems and Interfaces Configuration Guide, IOS XE 17.x: Track Static Routes for Service VPNs](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/track-static-routes-for-service-vpns.html): feature history, Manager field ranges, CLI examples, service-VPN restrictions, and `ip route ... track name ...` association.

The separate [numeric VRF tracking form](tracked-static-routes.md#vrf-and-service-vpn-examples) references a numbered object. It has its own range and service VPN checks. The named tracker syntax above retains its explicit distance.
