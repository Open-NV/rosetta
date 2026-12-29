# SONiC proxy and gratuitous ARP projection

The SONiC profile projects only explicitly supplied ARP flags. `proxy_arp` is
supported on physical `INTERFACE` and `VLAN_INTERFACE` base rows.
`grat_arp` is supported on `VLAN_INTERFACE` rows only. Values must be the
CONFIG_DB strings `enabled` or `disabled`. Omission remains omission.

The following interface objects show the typed representation.

```json
{
  "name": "Ethernet0",
  "config": {
    "name": "Ethernet0",
    "sonic-proxy-arp": "enabled"
  }
}
```

```json
{
  "name": "Vlan214",
  "config": {
    "name": "Vlan214",
    "sonic-proxy-arp": "disabled",
    "sonic-grat-arp": "enabled",
    "sonic-ra": {
      "profile": "sonic",
      "interval-s": 60,
      "other-configuration": true
    }
  }
}
```

These map to `INTERFACE/Ethernet0/proxy_arp` and
`VLAN_INTERFACE/Vlan214/{proxy_arp,grat_arp}` respectively. They do not map to
`PORTCHANNEL_INTERFACE` or `VLAN_SUB_INTERFACE`.

The field definitions and accepted string patterns are pinned to community
SONiC buildimage commit
[`07b0b1a0c25ee58a97959932c46ac11afcce4982`](https://github.com/sonic-net/sonic-buildimage/tree/07b0b1a0c25ee58a97959932c46ac11afcce4982):
[physical interface YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-interface.yang#L127),
[VLAN YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vlan.yang#L145-L159).
No packet-forwarding behavior is implied by a successful projection.
The offline device checker adds `sonic-arp-control-behavior-review-required`
when either control is present. Review the platform-specific behavior and
operational effect on the target device.

The 12 offline typed expectations use the `arpcontrol-` vector prefix and map
to the `Neighbor discovery` feature. They cover physical proxy ARP, each SVI
flag independently, the four enabled/disabled combinations, and two scoped
physical/SVI cases with VRF membership and addresses. Omitted flags are not
expanded into `disabled`, and none of these cases adds router-advertisement
configuration.

## Isolated database readback

[All 12 inputs](../lab/sonic/campaign-arp-12.json) matched on the
[archived VS build](../fixtures/captures/sonic/campaigns/sonic-arp-12/manifest.json).
A second export reproduced the 12 case files and manifest byte for byte.
The unit tests compare each observed field and JSON type with the native
candidate and re-rendered model. Each database test started from an
isolated cleared CONFIG_DB. The [two-interface sample](../fixtures/captures/sonic/campaigns/sonic-arp-12/sonic-arp-scoped-enabled.json)
shows different proxy settings on Ethernet8 and Vlan214 in one VRF.

These are projections of the requested fields. They do not establish
whether a service consumed the settings, whether unrelated rows were
preserved or whether these flags survive a reboot. On an appropriate
switch, verify the addresses and VRF, listen for proxy replies and
gratuitous announcements from an isolated peer and compare enabled,
disabled and omitted controls independently. Check neighbor entries
before and after a restart. [Replay instructions](../lab/sonic/README.md#proxy-and-gratuitous-arp)
describe how to compare the stored fields again.