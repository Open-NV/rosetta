# Cisco embedded packet capture setup plans

`opennv_rosetta.capture_plan` parses a bounded setup plan separately from
device configuration. `parse_capture_plan(profile, native)` returns a typed
dictionary. `render_capture_plan(profile, data)` returns only the canonical
setup commands. A plan never starts or stops capture, displays or exports a
buffer, or contains packet data. Profile names are explicit because the three
command families are not interchangeable.

## Offline check

Use `rosetta audit-operation capture-setup iosxe setup.txt` with an ASCII file containing one setup. A successful report omits capture names, ports and endpoints and keeps deployment blocked. Choose `ios` or `iosxe_sdwan` for the corresponding variants.

## IOS 15.1SG Ethernet capture

The supported IOS shape consists of one explicit buffer, one CEF capture point
on an Ethernet interface, and one reference association.

```text
monitor capture buffer LABBUF size 256 max-size 192 circular
monitor capture point ip cef LABPOINT FastEthernet0/1 both
monitor capture point associate LABPOINT LABBUF
```

The model records buffer size in KiB and maximum element size in bytes. It
supports explicit circular or linear buffer mode, IPv4 or IPv6 CEF points, and
`in`, `out`, or `both` direction. Buffer/point names and the association must
match. Process-switched capture points are outside this subset.

Cisco's [IOS 15.1SG EPC guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/15-1sg/epc-15-1sg-book/nm-packet-capture.html)
documents buffer, capture-point and association commands separately from
`monitor capture point start`. The [IOS EPC command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html)
documents circular and linear buffers and the maximum element-size range.
The supported interface and resource choices do not establish availability on
every IOS platform or release.

## Autonomous IOS XE EPC

The autonomous XE form groups interface, filter, and buffer settings under a
capture name. The vector uses a simple ICMP filter. The bounded parser also
accepts IPv4 TCP/UDP filters with explicit `any`, host, or network endpoints.
Command order may vary, but the three settings must use one capture name.

```text
monitor capture LAB_CAP interface GigabitEthernet0/0/0 both
monitor capture LAB_CAP match ipv4 protocol icmp any any
monitor capture LAB_CAP buffer circular size 10
```

Cisco's [IOS XE 17 EPC guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book/nm-packet-capture-xe.html)
documents the named capture interface, inline match and circular buffer
commands. The model expresses the buffer size in MB for this XE syntax. The
guide's interface and platform support notes still apply. This parser makes no
hardware qualification claim.

Cisco’s [Catalyst capture guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/mgmt/management-configuration-guide/embedded-packet-capture.html) limits a capture name to eight letters, digits or underscores. Rosetta warns about longer names or other characters in autonomous IOS XE plans. It can still read saved examples from other releases, including earlier failed trials.

On a [Catalyst 8000V](iosxe-management.md#inactive-capture-points), a point named `LAB-CAP` was unavailable on both queries. Both reads found a second point named `ROSE2`. The port, direction and buffer size also differed between attempts, so this test cannot isolate the effect of the name.

## Catalyst SD-WAN inline filters

Managed XE has a distinct privileged-EXEC inline filter form. The current
subset accepts IPv4 or IPv6 endpoint filters, optional Ethernet attachment and
direction, optional TCP/UDP protocol, and an IPv6 `bidirectional` selector.
Endpoint selectors are `any`, `host address`, or a canonical network prefix.

```text
monitor capture cedge_flow match ipv4 192.0.2.0/24 host 198.51.100.10
monitor capture edge6 interface GigabitEthernet 3 both match ipv6 protocol tcp host 2001:db8:34::10 host 2001:db8:62::20 bidirectional
monitor capture path6 interface GigabitEthernet 4 in match ipv6 2001:db8:34::/64 2001:db8:62::/64
```

Cisco's [Catalyst SD-WAN monitor and maintain guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.html)
and [qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html)
document the inline IPv4 and IPv6 filter commands. The qualified reference
records IPv4 support in 17.7.1a and IPv6 support in 17.9.1a. Those command
history entries do not establish support on every managed XE device or
software release.

## Bounds

The parser rejects unknown commands, mixed capture names, profile-crossed
syntax, malformed or noncanonical endpoints, duplicate components, mismatched
IOS point/buffer references, separators or command terminators that the
general CLI inspector would otherwise discard, and extra lines inside a
capture setup. It has no model keys for start, stop, export, access-list
creation, saved packet data, or device activation. The small independent
examples are in [operation models](../fixtures/operation-models.json).
Offline regression tests are in [test_capture_plan.py](../tests/opennv/test_capture_plan.py).
