# BGP Link-State on Cisco and VyOS

On autonomous IOS XE, the BGP process owns the global `address-family link-state link-state` and its explicit neighbor activation. The OSPF process owns `distribute link-state` and optional instance/throttle values. On IOS XR, the BGP neighbor owns its nested `address-family link-state link-state` stanza. Existing BGP neighbor remote-AS settings remain in the shared neighbor model.

## Supported syntax

### Autonomous IOS XE

```text
router ospf 10
 distribute link-state instance-id 33 throttle 6
router bgp 64512
 neighbor 192.0.2.2 remote-as 64512
 address-family link-state link-state
  neighbor 192.0.2.2 activate
 exit-address-family
```

For [IS-IS topology export](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html), keep the setting in the IS-IS process. The model accepts the bare command, a level 1 selector, an instance ID from 32 through 4294967294 or a delay of 5 to 20 seconds. It rejects a level 1 export from a level 2 only process. Combined IS-IS selectors still need examples. OSPF keeps its own timer range and supports a combined instance and delay.

```text
router isis LAB-CORE
 net 49.0001.0000.0000.0102.00
 is-type level-1
 metric-style wide
 distribute link-state level-1
```

See the [standalone IOS XE experiment](iosxe-transport.md) for the device checks.

### IOS XR

```text
router bgp 64512
 neighbor 192.0.2.70
  remote-as 64513
  address-family link-state link-state
```

The IOS XE distribution command is documented in Cisco's [IOS XE 17.x IP Routing Configuration Guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_segment-routing-bgp-ls.html). Cisco notes that instance IDs should be unique per OSPF instance. The command's instance and throttle arguments are optional. The AF and peer example is documented in the same guide. IOS XR's peer AF syntax and platform/release caveats are documented in Cisco's [Cisco 8000 BGP Configuration Guide, BGP Link-State](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/bgp-config-cisco8000/r-wrapper-bgp-link-state-mechanisms-and-update-groups/bgp-link-state.html). Cisco's current guide lists BGP-LS availability only on selected Cisco 8000 hardware and software releases.

## Scope and limits

For autonomous IOS XE 17.x OSPF distribution, an explicit instance ID ranges from 32 through 4294967295. Omitting it selects the default 0. The throttle ranges from 1 through 3600 seconds with a default of 5. The model keeps omissions explicit and rejects reused distribution instances. IS-IS has separate requirements.

XE uses explicit peer activation in a global family. The XR subset handles the neighbor family. Domain distinguishers and per-family export policies need additional modeling. For [Nexus 9000](nxos-segment.md), enable the shared family and the selected peers under the same process. Activation leaves session establishment, export authorization, topology contents and controller acceptance unverified.

## VyOS

The [VyOS BGP guide](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) describes the topology family. The pinned interface definitions contain independent flags for [per-neighbor activation](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/bgp/neighbor-afi-link-state.xml.i) and [IS-IS distribution](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/isis/protocol-common-config.xml.i#L52-L64). The parser preserves each one separately. A topology peer requires an explicit remote AS. Confirm the topology source and peer filters before enabling any export.
