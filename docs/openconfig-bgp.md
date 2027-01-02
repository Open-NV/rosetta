# Move a BGP neighbor from Cisco IOS XE to Arista EOS or VyOS

Two companies want to exchange IPv4 routes over an Ethernet link. The local router belongs to AS 64512. Its neighbor at `192.0.2.102` belongs to AS 64513. After the move, the router should still send a keepalive every 20 seconds and use a hold time of 60 seconds.

## Try it offline

Start with the [IOS XE file](../examples/iosxe-bgp-peer.cfg).

```text
router bgp 64512
 bgp router-id 192.0.2.101
 neighbor 192.0.2.102 remote-as 64513
 neighbor 192.0.2.102 description EXTRANET-PEER
 neighbor 192.0.2.102 timers 20 60
 address-family ipv4
  neighbor 192.0.2.102 activate
 exit-address-family
!
```

Run these commands from the repository root after [installing Rosetta](../README.md#try-it-with-python-311-or-newer).

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-bgp-peer.cfg --openconfig > peer.json
.venv/bin/rosetta translate eos peer.json --openconfig > eos.cfg
.venv/bin/rosetta translate vyos peer.json --openconfig > vyos.set
```

The [full OpenConfig JSON](../fixtures/captures/eos/openconfig-bgp/openconfig.json) puts the local AS and router ID under `bgp.global.config`. The neighbor’s timers are in seconds. The last block explicitly turns on IPv4 unicast routes.

```json
{
  "neighbor-address": "192.0.2.102",
  "config": {
    "neighbor-address": "192.0.2.102",
    "peer-as": 64513,
    "description": "EXTRANET-PEER"
  },
  "timers": {
    "config": { "keepalive-interval": "20.0", "hold-time": "60.0" }
  },
  "afi-safis": {
    "afi-safi": [{
      "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
      "config": {
        "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
        "enabled": true
      }
    }]
  }
}
```

The [EOS output](../fixtures/captures/eos/openconfig-bgp/translated.cfg) uses `router-id` where IOS XE uses `bgp router-id`. VyOS splits the two timers into separate commands. Compare both translations with the original. Each comparison should print nothing.

```sh
.venv/bin/rosetta parse eos eos.cfg --openconfig > eos.json
.venv/bin/rosetta parse vyos vyos.set --openconfig > vyos.json
diff -u peer.json eos.json
diff -u peer.json vyos.json
```

## What happened in the lab

One isolated Arista cEOSarm switch running 4.35.8M kept [the translated settings](../fixtures/captures/eos/openconfig-bgp/observed.cfg). The [lab setup](../fixtures/captures/eos/openconfig-bgp/support.cfg) supplied Ethernet1, a discard route and the instruction to advertise that route. A local test peer played the second company.

| Check | [Recorded result](../fixtures/captures/eos/openconfig-bgp/exchange.json) |
|---|---|
| Session | The peer confirmed the router ID and AS number and exchanged keepalives. |
| Routes in both directions | EOS selected `203.0.113.0/24` through the peer. The peer received `198.51.100.0/24` from EOS. |
| Withdrawal | When the peer withdrew `203.0.113.0/24`, EOS removed its best path to that network. |

[Repeat the EOS check](../lab/eos/peer/README.md). The router exchanged route information. This check did not send application traffic, measure timer expiry or test a restart. The IOS XE input is a synthetic example.

We shut down EOS before starting VyOS 2026.12.24-0014 rolling. VyOS kept the [seven translated commands](../lab/vyos/bgp_review/candidate.set#L1-L7). We then added an IPv6 neighbor in AS 64514. [Two checks after each change](../fixtures/captures/vyos/openconfig-bgp/observations.json) matched all seven commands, then all nine. This router had no live peer. [Repeat the VyOS check](../lab/vyos/commit_review/README.md#reproduction).

For a maximum number of inbound routes, see [preserving BGP prefix limits](openconfig-bgp-limits.md). Warning percentages, restart times and overflow actions depend on the target OS.

For internal neighbors, see [route-reflector clients](openconfig-bgp-reflection.md) and the two-way route exchange between isolated peers.

## Where the conversion stops

- The [offline tests](../tests/opennv/test_openconfig_bgp_matrix.py) translate 31 saved configurations to all eight profiles and check every result against the original OpenConfig settings. [Additional tests](../tests/opennv/test_openconfig_bgp.py) cover four-byte AS numbers, multihop, multiple peers and explicit IPv4 and IPv6 unicast activation.
- A neighbor’s IP address identifies the connection. The address families specify which routes it can carry. Rosetta preserves explicit activation. If activation is missing, it stays missing. Check platform defaults before moving an existing session. See the [Cisco](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp3.html), [Arista](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) and [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) BGP references.
- Use individually numbered neighbors. For NX-OS, [the same neighbor address can appear in separate routing tables](nxos-bgp-vrf.md). The other profiles use the default table for this conversion. The same file can include [static routes](static-routes.md) in several tables. Rosetta can translate [paired prefix filters](openconfig-bgp-filters.md) on all eight profiles, including [IOS XR routing policies](openconfig-bgp-filters.md#how-ios-xr-evaluates-the-filters) and [SONiC route maps](openconfig-bgp-filters.md#how-sonic-applies-the-filters). [Check the same expected routes](openconfig-bgp-filters.md#check-specific-routes-before-a-migration) on both configurations. The OpenConfig conversion rejects other routing policies, network advertisements, inherited peer settings, disabled families and fractional timers. Preserve your import and export filters when planning a migration. Never remove a policy just to make a conversion pass.
- The bundled [network instance model](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) checks the qualified identity `openconfig-policy-types:BGP`. This keeps BGP settings out of a static routing section.

[Contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) if your device expresses a setting differently. Include the software release and what changed when you read the configuration back.
