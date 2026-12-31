# What happens when EOS reorders addresses?

On cEOSarm-lab 4.35.8M we configured a primary and two secondary IPv4 addresses on a routed Ethernet port and a tagged subinterface. EOS changed the order of the secondary lines on the tagged interface. The primary stayed the same. All six connected networks pointed to the expected interfaces.

| Change on both ports | Ethernet2.17 primary on VLAN 410 | Ethernet3 primary | Connected test networks |
| --- | --- | --- | ---: |
| Add primary | 203.0.113.161/27 | 198.51.100.193/27 | 2 |
| Add two secondaries | 203.0.113.161/27 | 198.51.100.193/27 | 6 |
| Remove one secondary | 203.0.113.161/27 | 198.51.100.193/27 | 4 |
| Replace primary and add both secondaries | 192.0.2.33/27 | 203.0.113.33/27 | 6 |
| Restore original roles | 203.0.113.161/27 | 198.51.100.193/27 | 6 |
| Clear addresses | None | None | 0 |

For the second row we sent `198.51.100.65/27` and then `192.0.2.33/27` as secondaries on Ethernet2.17. The [running configuration](../../../fixtures/captures/eos/secondary/observations.json) returned them in reverse order. [Rosetta’s device comparison](../../../docs/device-check.md#find-what-changed) now accepts that difference on EOS Ethernet interfaces when IPv4 networks do not overlap. It still flags a new primary even if the route list is unchanged.

[Reproduce the OpenConfig conversion](../../../docs/openconfig.md#keep-the-primary-address-when-moving-a-port) using the [IOS XE input](../../../examples/iosxe-secondary.cfg) and [EOS output](../../../examples/eos-secondary.cfg). The [Arista IPv4 guide](https://www.arista.com/en/um-eos/eos-ipv4) documents the secondary address command. Check the target release and port mode before use.

## Replay or repeat the test

The [offline tests](../../../tests/opennv/test_eos_secondary.py) compare each accepted command, both reads of the address lines, and two queries for the selected connected routes. They also check withdrawal, a different primary, overlapping networks and an altered prefix length. Run them without a guest.

```sh
python -m pytest -q tests/opennv/test_eos_secondary.py
```

To repeat the switch trial, use the [isolated EOS lab](../README.md) with a licensed local image. Stop other network OS guests first. Run `bash lab/eos/run.sh secondary` from the repository root. The [probe](probe.py) uses one disposable switch and disconnected Ethernet pairs. It removes the old addresses before replacing the primary. This can interrupt service on a real port.

The [trial record](../../../fixtures/captures/eos/secondary/provenance.json) identifies the image, runner and resource limits. The report records the submitted setup and the selected address lines returned by the switch. It does not independently confirm tag handling on the wire, forwarding, application source selection or persistence after restart.
