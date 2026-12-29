# Cisco IOS and IOS XE Ethernet capture examples

These are offline, typed procedure examples for classic Cisco IOS EPC and autonomous Cisco IOS XE 17 EPC. They do not open a session, execute commands, create packet data, or configure a device. The parsers accept only complete fixed-order sequences with start, stop, and explicit cleanup.

The XE fixture is [`fixtures/operational/cisco-ethernet-capture.json`](../fixtures/operational/cisco-ethernet-capture.json); the classic IOS fixture is [`fixtures/operational/cisco-ethernet-capture-ios.json`](../fixtures/operational/cisco-ethernet-capture-ios.json). Both use synthetic RFC 5737 documentation addresses. Only the two sample interface names `GigabitEthernet0/0/1` and `GigabitEthernet0/0/2` are accepted. XE bounds are 1–60 seconds, 1–500 packets, 64–256 bytes per stored packet, and 1–10 MB of circular buffer. Classic IOS bounds are 1–60 seconds, a 246–2048 KiB circular buffer, and 68–256 bytes per stored packet. Each output is a reviewable sample, not an execution plan for an unknown platform.

## Classic IOS sequence

```text
configure terminal
ip access-list extended DOC-CAP-FILTER
permit ip host 192.0.2.10 host 198.51.100.20
permit ip host 198.51.100.20 host 192.0.2.10
exit
end
monitor capture buffer DOCBUF size 1024 max-size 128 circular
monitor capture buffer DOCBUF filter access-list DOC-CAP-FILTER
monitor capture buffer DOCBUF limit duration 10
monitor capture point ip cef DOCPOINT GigabitEthernet 0/0/1 both
monitor capture point associate DOCPOINT DOCBUF
monitor capture point start DOCPOINT
monitor capture point stop DOCPOINT
monitor capture buffer DOCBUF clear
monitor capture point disassociate DOCPOINT
no monitor capture point ip cef DOCPOINT GigabitEthernet 0/0/1 both
no monitor capture buffer DOCBUF
configure terminal
no ip access-list extended DOC-CAP-FILTER
end
```

This classic IOS profile uses its buffer filter and capture point model. `end` exits ACL/global configuration before the privileged EXEC EPC commands. The ACL contains both directions between the synthetic hosts. Cisco's classic command reference gives a 246 KB minimum buffer and 68-byte minimum packet element; the finite buffer, packet length, and 10-second duration bound this sample. The buffer `limit` grammar takes one limit argument at a time, so this sequence sets duration and relies on the finite buffer for a second bound. Cleanup clears contents, disassociates the point from its buffer, removes the point and buffer, then removes the temporary ACL.

## Rendered sequence

```text
monitor capture DOC-CAP interface GigabitEthernet 0/0/1 both
monitor capture DOC-CAP match ipv4 host 192.0.2.10 host 198.51.100.20
monitor capture DOC-CAP limit duration 10 packet-length 128 packets 100
monitor capture DOC-CAP buffer circular size 1
monitor capture DOC-CAP start
monitor capture DOC-CAP stop
monitor capture DOC-CAP clear
no monitor capture DOC-CAP
```

The filter and limits are deliberately narrow. Cisco documents inline EPC filtering, capture duration, packet length, packet count, buffer sizing, start/stop, and the `no monitor capture <name>` removal form. Cisco warns that capture resource availability and supported capture points vary by platform. The sample therefore records IOS XE 17 EPC syntax, but does not claim every IOS XE 17 platform supports the same interface or feature set. See Cisco's [IOS XE 17 EPC guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book/nm-packet-capture-xe.html) and [EPC command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html).

The XE `clear` step removes packet contents after stopping, and `no monitor capture DOC-CAP` removes the named capture. The classic IOS sequence clears the buffer, removes the capture point and buffer, then removes the temporary named ACL. Neither fixture contains export, buffer-dump, debug, or arbitrary CLI commands. Cisco documents buffer dump as displaying captured packet bytes, so it is excluded.

## Profile boundary

The classic profile uses the older IOS buffer/point/association command family. Cisco's support example lists IOS 12.4(20)T or later and demonstrates removing the capture point and capture buffer after use. Cisco's command reference lists the generic `monitor capture` command from IOS 12.2(33)SXI and the named buffer command from IOS 12.4(20)T. These sources establish syntax families, not a claim for every IOS 15 image or platform. The XE profile uses autonomous IOS XE named captures. Cisco's XE 17 guide describes EPC and its platform caveats; the named capture command reference lists XE 3.7S introduction. Product-specific support still needs confirmation for target hardware and release. Neither profile applies to managed Catalyst SD-WAN.

See Cisco's [classic and XE EPC configuration example](https://www.cisco.com/c/en/us/support/docs/ios-nx-os-software/ios-embedded-packet-capture/116045-productconfig-epc-00.html), [IOS EPC command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html), and [IOS XE 17 EPC guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book/nm-packet-capture-xe.html). The XE guide example shows `GigabitEthernet 0/0/1`; the renderer preserves that type/number token separation.

Run the isolated offline tests with:

```sh
.venv/bin/python -m pytest -q tests/opennv/test_cisco_ethernet_capture.py
```

## Replay from a checkout

The [IOS](../fixtures/operational/cisco-ethernet-capture-ios.txt) and
[XE](../fixtures/operational/cisco-ethernet-capture.txt) command files
are regression data. Review the resulting text locally. The adjacent start
and stop commands represent separate steps, with synthetic traffic between
them in an eventual lab. The examples assume unused object names, a clean
disposable image and independent checks that each step succeeded. No traffic
was collected. Never remove an existing capture or ACL to make room for
an example.

```sh
rosetta parse-cisco-epc fixtures/operational/cisco-ethernet-capture-ios.txt ios-classic-epc
rosetta translate-cisco-epc fixtures/operational/cisco-ethernet-capture-ios.json ios-classic-epc
rosetta parse-cisco-epc fixtures/operational/cisco-ethernet-capture.txt iosxe-17-epc
rosetta translate-cisco-epc fixtures/operational/cisco-ethernet-capture.json iosxe-17-epc
```

Parsing produces a [separate YANG instance](../opennv_rosetta/yang/cisco-ethernet-capture.yang).
Translation accepts that envelope or the flat example with an explicit
matching profile. Neither procedure is a startup configuration or a
managed cEdge template.
