# AsterNOS Routing & Gateway RIP on Ethernet

The [vendor CLI examples](../fixtures/distribution/sonic-asternos-rip.json) cover
interface selection, passive interfaces, timers and directional prefix-list
bindings for IPv4 RIP and RIPng. The profile name `asternos-routing-gateway`
identifies the documentation track. Verify the exact build and product before
deployment. These examples establish no support on Enterprise switches, other
distributions or the community CONFIG_DB interface.

## Extranet review

Use the last two fixtures to review a partner handoff on Ethernet16. The
incoming and outgoing list names are independent. A filter must reference
an interface selected under the same family. Repeating an interface and
direction fails validation, even if the list name differs. The model accepts
a conservative ASCII identifier of up to 63 characters starting with a
letter. Check the actual prefix-list definitions separately.

The [RIP command reference](https://docs.asternos.com/routing/command-line-reference/ip-unicast-routing/rip-configuration/)
documents an Ethernet selector from 1 through 16, passive operation, timer
triples and `distribute-list prefix`. The model preserves the configured
IPv4 version when present. The command description gives a default of 2,
while an operational example shows broader receive behavior. Rosetta never
infers the receive policy from an omitted version.

The [RIPng reference](https://docs.asternos.com/routing/command-line-reference/ip-unicast-routing/ripng-configuration/)
specifies `ipv6 distribute-list prefix` in its syntax and omits `ipv6` in
the example. The parser follows the formal syntax and rejects the ambiguous
spelling under RIPng. Verify the accepted command and stored spelling on
the chosen release. RIPng has no IPv4 version setting.

The three timer fields use the documented range of 5 through 2147483647
seconds each. A passive or filtered interface must also have a network
selector in this fragment. Prefix lists, addressing, authentication, split
horizon, redistribution, neighbor configuration and deletion commands are
outside the fragment. No peer behavior follows from a parser round trip.

## Offline replay

Save a fixture's native text to `partner.cfg` and use the dedicated commands.

```sh
rosetta parse-asternos-rip partner.cfg asternos-routing-gateway > partner.json
rosetta translate-asternos-rip partner.json asternos-routing-gateway
python -m pytest -q tests/opennv/test_sonic_asternos_rip.py
```

The [parser](../opennv_rosetta/sonic_asternos_rip.py) and
[YANG module](../opennv_rosetta/yang/opennv-sonic-asternos-rip.yang)
preserve the separate IPv4 and IPv6 processes. For each family, confirm
command acceptance and saved state, advertise an allowed and a forbidden
prefix in each direction, and verify installation, withdrawal and recovery.
Check passive interfaces for received updates and unexpected transmissions
including any explicitly configured unicast neighbors.
