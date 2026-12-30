# Comparing Ethernet MTUs

A Cisco IOS XR port set to `mtu 1514` and a routed Arista EOS port set to `mtu 1500` can carry the **same 1,500-byte IP packet**. In this example IOS XR counts the 14-byte Ethernet header. EOS counts the IP packet. Copying 1500 from EOS to the IOS XR frame setting would leave room for just 1,486 IP bytes.

Try the [IOS XR](../examples/mtu-iosxr.cfg) and [EOS](../examples/mtu-eos.cfg) files together.

```sh
.venv/bin/rosetta check-ethernet-pair iosxr examples/mtu-iosxr.cfg eos examples/mtu-eos.cfg
```

The result lists `ipv4-mtu` and `speed-mbps` under `compared`. The two numbers agree after accounting for the header. Change 1514 to 1500 in a private copy of the IOS XR file and the same check reports `ipv4-mtu-mismatch`.

## What Rosetta compares

- On the same OS, Rosetta compares matching explicit MTU settings. When only one side sets a limit or the settings cover different layers, the check remains open.
- Between IOS XR and EOS, the check needs two physical ports, an explicitly routed EOS port and addresses in the same IP family. An explicit IOS XR IP limit takes precedence for that family. Otherwise the check uses the main Ethernet frame limit minus 14 and reports the assumption. An explicit IP limit that exceeds the available payload raises a separate warning.
- For other cross-platform pairs with an MTU, Rosetta withholds a pass. The same applies to a port with explicit bundle membership. Review bundle limits and the vendor's counting rules separately. No check here measures the traffic path.

The [Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/interfaces-and-hardware-component/configuration-guide/interfaces-and-hardware-component-config-cisco8000/mtu-overview/ip-mtu.html) describes how main ports account for tags and how enforcement varies by forwarding chip. Never apply the 14-byte rule blindly to a tagged service, a tunnel or a bridge. The [ASR 9000 IP commands](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/ip-addresses/command/reference/b-ip-addresses-cr-asr9000/b-ipaddr-cr-asr9k_chapter_01000.html) and [Ethernet command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/Interfaces/b-interfaces-hardware-component-cr-8000/global-interface-commands.html) describe syntax bounds. Hardware limits can be much lower. The [12 IOS XR examples](../fixtures/research/iosxr.json) are based on documentation. They still need a router trial. The [EOS lab](eos-ethernet-limits.md) demonstrated that a saved IP MTU can exceed the active limit.

## What the SONiC virtual switch accepted

The [12 database reads](../fixtures/captures/sonic/campaigns/sonic-mtu-12/manifest.json) matched the supplied settings. In a second, separate run, [the image's own validator](../fixtures/captures/sonic/mtu-schema/trial-1/observations.json) accepted all 12 examples and rejected the six out-of-range controls.

| Table | Accepted range in the model | Rejected controls |
|---|---:|---:|
| [PORT](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-port.yang) | 68–9216 | 67 and 9217 |
| [PORTCHANNEL](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-portchannel.yang) | 1–9216 | 0 and 9217 |
| [VLAN](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vlan.yang) | 1–9216 | 0 and 9217 |

The switch accepted [a bundle configured for 1,500 bytes that advertises 9,000 to IPv6 hosts](../fixtures/captures/sonic/campaigns/sonic-mtu-12/sonic-mtu-portchannel-ra-larger.json). Rosetta flags that conflict. It also flags an advertisement below the [IPv6 minimum of 1,280](https://www.rfc-editor.org/rfc/rfc8200.html#section-5), a VLAN larger than its member, a difference between bundle and member, and a setting below 68 bytes. [Host processing rules](https://www.rfc-editor.org/rfc/rfc4861.html#section-6.3.4) and [SONiC bundle behavior](https://github.com/sonic-net/SONiC/blob/master/doc/incremental-update-ip-lag/Incremental%20IP%20LAG%20Update.md) matter when interpreting a warning.

Both SONiC runs used the same [pinned image](../fixtures/captures/sonic/mtu-schema/trial-1/provenance.json). Neither sent packets. Before deployment, compare configured and active sizes on both devices, verify host advertisements and send traffic at and just above the limit in both directions. Repeat for tagged links, individual bundle members and rollback. [Share a sanitized example](../CONTRIBUTING.md#share-a-production-example) if you see different behavior.

## Updating saved Rosetta data

Reparse older native configurations before translating them. In Rosetta's own JSON, IOS XR `mtu` now maps to `xr-frame-mtu`. The two IP commands map to `xr-ipv4-mtu` and `xr-ipv6-mtu`. Cross-platform translation stops when it would have to guess which unit to use for IOS XR.

A SONiC physical port keeps `config.mtu`. A PortChannel uses `config.sonic-portchannel.mtu` with `profile` set to `sonic`. A VLAN uses `config.sonic-mtu`. The IPv6 advertisement stays in `config.sonic-ra.nd-mtu`. These fields belong to Rosetta’s model. The [OpenConfig option](openconfig.md) covers a smaller set of settings.

Replay the saved cases without Docker.

```sh
python -m pytest -q tests/opennv/test_ethernet_mtu.py tests/opennv/test_sonic_link_mtu.py
```
