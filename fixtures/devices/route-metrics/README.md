# BGP export metric regression inputs

Each file associates a metric of 75 with the outbound policy for the synthetic eBGP peer 192.0.2.2 in AS 64513. The local AS is 64512. These partial inputs omit interface provisioning, peer authentication and route origination. Use them offline.

| Input | Attachment to verify |
| --- | --- |
| [IOS](ios.cfg) | Global neighbor route map |
| [Autonomous IOS XE](iosxe.cfg) | IPv4 unicast neighbor with activation |
| [Managed IOS XE](iosxe_sdwan.cfg) | IPv4 service VRF 10 and the referenced VRF definition |
| [NX-OS](nxos.cfg) | IPv4 unicast inside the neighbor |
| [IOS XR](iosxr.cfg) | RPL destination condition, pass and explicit drop |
| [EOS](eos.cfg) | Global neighbor export map |
| [SONiC](sonic.json) | BGP neighbor family list, explicit map set and string-valued MED |
| [VyOS](vyos.set) | IPv4 unicast export with a named route map |

**The SONiC file is an unfiltered permit for isolated CONFIG_DB testing.** Never attach this example to a live peer. The other inputs select 198.51.100.0/24 and explicitly deny or drop unmatched routes. Do not infer equivalent forwarding or export sets across these examples.

[The tests](../../../tests/opennv/test_bgp_metric_exports.py) vary the amount across five values, compare a one-unit change and break the attachment independently. Each file must resolve its own references before either mutation. [Sources, limits and lab evidence](../../../docs/route-metrics.md) describe what has been checked.
