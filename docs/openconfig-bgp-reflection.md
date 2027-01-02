# Move BGP route-reflector clients between operating systems

A route reflector shares routes between internal BGP peers. If a conversion drops the client setting, the neighbors can still connect while the routes they need disappear.

The [Cisco IOS XE example](../examples/iosxe-bgp-reflector.cfg) makes two neighbors in AS 64512 clients of one reflector. These commands convert the file to [OpenConfig JSON](../examples/iosxe-bgp-reflector.json), then generate [Arista EOS commands](../fixtures/captures/eos/bgp-reflector/translated.cfg).

```sh
work=$(mktemp -d)
rosetta parse iosxe examples/iosxe-bgp-reflector.cfg --openconfig > "$work/clients.json"
rosetta translate eos "$work/clients.json" --openconfig > "$work/eos.cfg"
cat "$work/eos.cfg"
```

For the first client, [IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-int-features-0.html) puts the client setting inside the IPv4 address family.

```text
 address-family ipv4 unicast
  neighbor 192.0.2.102 activate
  neighbor 192.0.2.102 route-reflector-client
```

The [OpenConfig model](../ntc_rosetta/yang/openconfig/release/models/bgp/openconfig-bgp-common.yang) puts the role on the neighbor. This is the relevant part of that neighbor's JSON.

```json
{
  "route-reflector": {
    "config": { "route-reflector-client": true }
  }
}
```

[EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) sets the role on the session. IPv4 activation stays under the address family.

```text
 neighbor 192.0.2.102 remote-as 64512
 neighbor 192.0.2.102 route-reflector-client
 address-family ipv4
  neighbor 192.0.2.102 activate
```

## Which configurations can move

| Platform | Where Rosetta writes the client setting |
| --- | --- |
| Cisco IOS and standalone IOS XE | Under each explicitly enabled IPv4 or IPv6 unicast family |
| Cisco IOS XR and NX-OS | Under each unicast family within the neighbor |
| Arista EOS | On the neighbor |
| SONiC | In [BGP_NEIGHBOR_AF](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-neighbor.yang) as `rrclient` |
| VyOS | Under the neighbor's IPv4 or IPv6 unicast family |

Use individually numbered internal peers in the default routing table or in [a named NX-OS routing table](nxos-bgp-vrf.md). A client can carry both IPv4 and IPv6 routes. Both families must agree about the role. An IPv4 client and an ordinary IPv6 peer on the same session cannot share one OpenConfig flag. Rosetta stops the conversion in that case. It also rejects a client with an external AS, an unrepresentable cluster ID, and a target that needs address-family information the input omits.

An explicit SONiC `false` stays distinct from an omitted flag. Only SONiC can receive that explicit value. Per-family [prefix limits](openconfig-bgp-limits.md) stay with their own address family. The EOS target cannot preserve that limit scope. Check default family activation and peer reachability on the target release.

**Managed IOS XE remains open.** Cisco's [troubleshooting reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) displays a client flag in a VPNv4 policy example. That display alone cannot tell us which default-table commands a Manager template accepts. We need a Manager preview, applied configuration and observed routes from an onboarded router. OMP route distribution is a separate function.

## What the two labs showed

The [parallel run](../fixtures/captures/batch/bgp-reflector.json) took 60.5 seconds, including startup and cleanup. The two guests had no external network or connection to each other.

- **Arista cEOS 4.35.8M** returned the [translated configuration](../fixtures/captures/eos/bgp-reflector/observed.cfg) with the neighbors in a different order. Two isolated software peers exchanged these updates through EOS. Each peer then received the withdrawal of the other peer's route.
- **SONiC VS** returned all six [saved database configurations](../fixtures/captures/sonic/campaigns/sonic-reflector-6/manifest.json) exactly. They cover two clients, a mix of client and ordinary peers, IPv6, both families, a receive limit and an explicit false value. The database comparison did not check BGP sessions on SONiC.

| Sender | Route received by the other peer | Originator and next hop | Cluster list | Withdrawal received |
| --- | --- | --- | --- | --- |
| 192.0.2.102 | 203.0.113.0/24 | 192.0.2.102 | 192.0.2.101 | Yes |
| 192.0.2.99 | 198.51.100.0/24 | 192.0.2.99 | 192.0.2.101 | Yes |

The [recorded exchange](../fixtures/captures/eos/bgp-reflector/observations.json) covers IPv4 routing updates. Packet forwarding, redundant reflectors, loop handling in a larger topology and behavior after a restart still need separate tests.

## Repeat the checks

For a parser change, replay the saved configurations. The [lab regression tests](../tests/opennv/test_bgp_reflector_lab.py) also check the captured roles, attributes, withdrawals and database values.

```sh
python -m tools.replay_snippets --feature 'Route reflection'
python -m pytest -q tests/opennv/test_openconfig_reflector.py tests/opennv/test_bgp_reflector_lab.py tests/opennv/test_eos_reflect_wire.py
```

With both images available, use the [parallel runner](../lab/README.md#parallel-lab-batches). Remove `--plan` to start the disposable labs.

```sh
python -m lab.batch --eos bgp-reflector --sonic campaign-reflector-6.json --plan
```
