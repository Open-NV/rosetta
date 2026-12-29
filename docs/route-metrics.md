# Route metrics and BGP export policy

Start with the [eight device examples](../fixtures/devices/route-metrics/README.md) and [their regression tests](../tests/opennv/test_bgp_metric_exports.py). A configured metric and a received BGP multi-exit discriminator (MED) answer different questions. First check the selected statement, prefix scope and attachment. Then check the UPDATE received by a peer and inspect route selection independently.

## What the model preserves

| Profile | Native examples | Boundaries and source |
| --- | --- | --- |
| [IOS](../fixtures/research/ios.json) | `set metric 75`, `+10`, `-10`, five EIGRP values | The [IOS BGP command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp4.html) publishes a magnitude limit of 294967295. Rosetta applies that conservative limit to IOS scalar values. Check the actual train before widening it. |
| [Autonomous IOS XE](../fixtures/research/iosxe.json) | Absolute, signed and five-component forms | The [17.18.1 native route-map model](https://github.com/YangModels/yang/blob/main/vendor/cisco/xe/17181/Cisco-IOS-XE-route-map.yang) stores an unsigned 32-bit absolute metric and a signed string for a change. Rosetta limits the magnitude to 32 bits. The [routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_iri-ip-prot-indep-0.html) distinguishes scalar and EIGRP usage. |
| [Managed IOS XE](../fixtures/research/iosxe_sdwan.json) | `set metric 5` inside a qualified CLI route map | The [qualified command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-routemap.html) gives an absolute example. Rosetta accepts an unsigned 32-bit representation, pending Manager preview, deployment and cEdge readback. Signed changes and vectors are outside this profile. |
| [NX-OS](../fixtures/research/nxos.json) | `set metric +10`, `set metric -10`, absolute and vector forms | The [Nexus route-map guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/unicast/configuration/guide/b-cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-93x/b-cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide-93x_chapter_0100000.html) documents zero through 4294967295 and separate EIGRP component ranges. |
| [IOS XR](../fixtures/research/iosxr.json) | `set med 75`, `+ 10`, `- 10`, `igp-cost`, `max-reachable` | [Cisco 8000 RPL](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/routing/cumulative/command/reference/b-routing-cr-cisco8000/m-rpl-commands-1.html) specifies 32-bit values. The keyword `max-reachable` carries reachability semantics. A numeric maximum remains a different input. An IGP-cost policy requires an outbound BGP attachment. Parameter references and arbitrary control flow remain outside this subset. |
| [EOS](../fixtures/research/eos.json) | `set metric 75`, `set metric + 10`, `set metric - 10` | The [EOS set command](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) documents positive amounts up to 4294967295 and separate sign tokens. |
| [SONiC](../fixtures/research/sonic.json) | `set_med` as a decimal string in `ROUTE_MAP` | Preserve the [CONFIG_DB field types](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-route-map.yang), ordered inline communities, `set_local_pref` and explicit set membership. The BGP example requires the named set and a statement. |
| [VyOS](../fixtures/research/vyos.json) | `set metric 0`, `+10`, `-10`, `rtt`, `+rtt`, `-rtt` | The [route-map reference](https://docs.vyos.io/en/rolling/configuration/policy/route-map.html) lists these forms. The model bounds numeric magnitudes to 32 bits and preserves the RTT operand. Verify the particular rolling image and generated FRR policy. |

## Safety checks and assumptions

* A scalar amount and its operation have separate fields in [YANG](../opennv_rosetta/yang/opennv-rosetta.yang). The parser preserves the native profile, rejects mixed forms in the same map and requires review of a metric-bearing policy replacement as a unit. There is no automatic conversion between IOS XR RPL, SONiC CONFIG_DB fields and CLI route maps.
* A [five-component EIGRP action](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_eigrp/command/ire-cr-book/ire-s1.html) carries bandwidth in kilobits per second, delay in tens of microseconds, reliability, loading and MTU in bytes. The first two fields use unsigned 32-bit storage. Reliability and loading use 8 bits. IOS admits zero loading and MTU per the CLI reference. XE and Nexus require at least one for each. Nexus MTU tops out at 16777215. The model accepts unsigned delay only. It computes no composite cost.
* [Cisco's EIGRP route-map guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_eigrp-route-map.html) warns that a signed change can lose its sign during redistribution. [The redistribution guidance](https://www.cisco.com/c/en/us/support/docs/ip/border-gateway-protocol-bgp/49111-route-map-bestp.html) explains why a valid CLI line can have a different effect in another protocol. Rosetta rejects scalar metrics on the modeled EIGRP static redistribution binding and a vector used as a BGP attribute. An unattached fragment still needs protocol review.
* A route-map continuation can change what ultimately reaches a peer. The [EOS peer test](../lab/eos/policy/README.md) inspects the final outbound permit, checks each received IPv4 announcement and requires withdrawal of the accepted inbound route. Per-prefix policy arithmetic, multiple peers, failover and hardware forwarding need their own tests.

## Offline replay

```sh
python3 -m pytest -q tests/opennv/test_route_metric.py tests/opennv/test_xr_rpl_med.py \
  tests/opennv/test_bgp_metric_exports.py tests/opennv/test_eos_policy_med.py \
  tests/opennv/test_eos_med_wire.py tests/opennv/test_c8000v_policy_runner.py \
  tests/opennv/test_vyos_metric_runner.py tests/opennv/test_sonic_metric_runner.py
```

The [inventory](../inventory/qualification.md) counts each family once per platform. One working spelling leaves other releases, directions and combinations open.
