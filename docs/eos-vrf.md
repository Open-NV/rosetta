# Did the ports move to the right routing table?

In an [early cEOS test](../fixtures/captures/eos/rip-tagged/#moving-working-ports), traffic still flowed after we assigned both ports to the partner network. The switch listed both ports and routes in the default table. After we fixed the virtual lab, [the same commands moved both ports and routes](../fixtures/captures/eos/rip-tagged/trial-8/observations.json). Traffic alone could not tell those two outcomes apart.

`rosetta check-eos-vrf` compares the intended routing table (VRF) for each IPv4 link with two files from the switch. It runs offline and prints counts and issue codes. It never contacts a switch.

## Try the recorded example

[Ethernet2.17 and Ethernet3](examples/eos-vrf/default.cfg) started in the default table. The first check finds both ports and routes there.

```sh
cd docs/examples/eos-vrf
rosetta check-eos-vrf default.cfg membership.json routing.json
```

```json
{
  "checked_interfaces": 2,
  "matched_interfaces": 2,
  "issues": []
}
```

EOS then showed [both ports assigned to PARTNER](examples/eos-vrf/partner.cfg) in the running configuration. The [membership](examples/eos-vrf/membership.json) and [routing](examples/eos-vrf/routing.json) records for these ports were identical before, during and after the move. Try the second configuration against the same files.

```sh
rosetta check-eos-vrf partner.cfg membership.json routing.json
```

```json
{
  "checked_interfaces": 2,
  "matched_interfaces": 0,
  "issues": [
    "connected-route-in-other-vrf",
    "connected-route-missing",
    "interface-in-other-vrf",
    "ipv4-member-missing"
  ]
}
```

The second command exits with code 1. Now try the same partner configuration with [membership](examples/eos-vrf/partner-membership.json) and [routing](examples/eos-vrf/partner-routing.json) from the successful move.

```sh
rosetta check-eos-vrf partner.cfg partner-membership.json partner-routing.json
```

Both ports match and the command exits with code 0. When we moved the ports back, both connected routes returned to the default table.

## Check a private copy

1. Save a supported EOS configuration fragment with the intended interface names, IPv4 addresses, VRF declarations and routing commands. Include the routed parent for each tagged port.
2. From the same switch at the same point in time, save the JSON bodies from `show vrf | json` and `show ip route vrf all | json` in separate files. Include the default table. Omit prompts and API wrappers. Keep these files private.
3. Run `rosetta check-eos-vrf intent.cfg membership.json routing.json`. If a change is still settling, collect **both** files again and repeat. A file cannot establish its own freshness or origin.

| Exit | Meaning |
|---|---|
| 0 | Every checked port and connected network matched the supplied tables. |
| 1 | One or more ports, routes or IPv4 routing states disagree with the configuration. |
| 2 | An input was unreadable, incomplete or outside the supported format. |

## Limits

The checker expects the JSON fields observed on cEOSarm-lab 4.35.8M. Both files must list the same VRFs. It checks IPv4 routing state, membership in exactly one table and a directly connected, non-leaked forwarding route through the intended interface with the kernel and hardware flags set. Two companies can use the same subnet in different VRFs on different ports.

Use enabled routed Ethernet ports, single-tag subinterfaces and /32 loopbacks with one static IPv4 address per link. Include `no switchport` on physical ports and `ip routing` or `ip routing vrf NAME` for each table in use. Leave out unrelated ports, dynamic addressing and secondary IPv4 addresses. The example uses local unit 17 on VLAN 410. The two tables cannot verify the wire tag, the precise host address within a subnet, peer filters, physical hardware programming or which packets crossed a boundary.

Keep [agreement checks](ethernet-wan.md#named-routing-tables-on-eos) and [traffic tests](rip.md#tagged-eos-links-and-named-routing-tables) separate. Test allowed and excluded traffic, route withdrawals and recovery on the target release. See [Arista’s IPv4 and VRF guide](https://www.arista.com/en/um-eos/eos-ipv4) for the platform commands.
