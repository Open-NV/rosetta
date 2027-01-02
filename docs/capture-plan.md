# Checking a Cisco packet capture before you run it

Rosetta reads a temporary capture setup, shows the selected traffic as structured data and rebuilds the setup commands. It never starts recording or exports a packet. Use the offline audit for a shareable review that omits names, addresses and ports. The structured data and rebuilt commands **do contain** those details.

## Try it with an Ethernet port

From the repository root, run the following commands with Rosetta installed.

```sh
rosetta parse-capture-setup iosxe docs/examples/cisco-capture/iosxe.txt > setup.json
rosetta translate-capture-setup iosxe setup.json > setup.txt
rosetta audit-operation capture-setup iosxe setup.txt
```

The [input](examples/cisco-capture/iosxe.txt) selects packets entering the first port from one host to another. The [structured result](examples/cisco-capture/iosxe.json) preserves the two hosts in order, a 5 MB circular buffer and a 60 second limit. Reversing the hosts changes the filter. An audit can pass the conversion while keeping deployment blocked.

| Profile | Raw setup | Structured example | What to check |
|---|---|---|---|
| `ios` | [Classic IOS](examples/cisco-capture/ios.txt) | [IPv6 CEF point](examples/cisco-capture/ios.json) | The point refers to the intended buffer. |
| `iosxe` | [Standalone XE](examples/cisco-capture/iosxe.txt) | [IPv4 ingress](examples/cisco-capture/iosxe.json) | The interface, direction and host order agree. |
| `iosxe_sdwan` | [Managed XE](examples/cisco-capture/managed-xe.txt) | [IPv6 DNS](examples/cisco-capture/managed-xe.json) | The destination port is 53 and return traffic is selected. |

The [OpenNV YANG model](../opennv_rosetta/yang/opennv-cisco-capture-setup.yang) describes temporary setup separately from running configuration. `opennv_rosetta.capture_setup.parse(profile, text)` and `render(profile, tree)` provide the same conversions in Python. The existing `capture_plan` functions retain their compact dictionaries, including the single `capture` field for one point and `captures` for multiple autonomous points. Each conversion checks the selected dialect. An unrelated command or activation request rejects the whole input.

For full, fixed example procedures with cleanup, see the separate [Cisco EPC procedure guide](cisco-ethernet-capture.md).

## What the virtual router recorded

The [Catalyst 8000V test](../lab/c8000v/README.md#second-attempt) compared inbound, outbound and reverse traffic on two isolated Ethernet links. All nine intended packets and all twelve controls reached their peers. Each capture stayed at zero after the four controls, then counted the three matching packets. After clearing each buffer, the count was zero.

**One configuration difference remains open.** The second parameter view for the reverse filter contained one extra unrecognized item. The status views also contained text Rosetta could not classify. The regression suite preserves those findings even when the traffic counts match. This test used standalone IOS XE 17.18.05. It does not qualify managed XE, classic IOS or physical switching hardware.

## Compare the setup with what the router reports

For standalone IOS XE, save two parameter views from the same temporary point. Keep only complete setup commands. Exclude the terminal prompt, status text and packet output. The [first 8000V trial](../fixtures/captures/iosxe/c8000v-epc/trial-1/partial.txt) reported the buffer size before the word `circular`. The comparison recognizes both orders and the optional space in an Ethernet port name.

```sh
rosetta check-capture-setup iosxe setup.txt --readbacks first.txt second.txt
```

The command returns 0 if both views agree with the request, 1 if settings differ and 2 if an input cannot be checked. The report gives field names for each difference and for any change between the reads. It omits addresses and capture names. Two identical views can both be wrong. Their agreement alone never proves the requested filter is in effect.

## Classic IOS

Each buffer has a size in KiB and a maximum packet size in bytes. The setup links one explicit buffer to one IPv4 or IPv6 CEF point on an Ethernet interface. Rosetta checks the association against both names. It supports circular and linear buffers and `in`, `out` and `both` directions. See the [IOS 15.1SG EPC guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/15-1sg/epc-15-1sg-book/nm-packet-capture.html) and [Cisco command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html). Process-switched points are outside this model.

## Autonomous IOS XE EPC

Each name needs an Ethernet port and direction, an explicit buffer mode and size in MB, and one filter. The parser groups interleaved lines by name and preserves the order in which names first appeared. This lets you compare several setups. It says nothing about how many the device can run at once.

| Setting | Supported examples and checks |
|---|---|
| Inline IPv4 | Hosts, network prefixes or `any`, with optional TCP, UDP or ICMP. |
| Inline IPv6 | Hosts, prefixes or `any`, with optional TCP or UDP. Verify protocol and prefix support on the target. |
| Ethernet | An ordered MAC pair or one MAC and `any`. A combined interface and filter line expands to two commands. |
| Named access list | Review the existing list and its rule order separately. The audit flags the reference. |
| All frames | The audit flags `match any` and `match mac any any` as unfiltered. It also warns when a match selects an entire IP family. |
| Limits | Duration, sampling interval, stored packet length, packet count and packets per second. Duplicate limits are rejected. |

The [router guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ntw-servs/b-network-services/m_nm-packet-capture-xe.html) shows an existing access list as a filter. The [Catalyst 9300 command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-12/command_reference/b_1712_9300_cr/network_management_commands.html) covers inline IP and MAC filters. Cisco also shows a [MAC source filter attached directly to an Ethernet interface](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-9300-switch/222771-understand-unexpected-mac-learning-on-ca.html).

The [EPC limit command](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html) gives ranges for duration and rate of 1 to 1,000,000 and a sampling interval of 2 to 100,000. Packet length and count use positive 16-bit and 32-bit model fields. Actual limits can be smaller. Verify the combination, memory use, capture permissions and stop conditions before activation. The device can keep recording until stopped when duration is omitted.

On an [earlier 8000V run](iosxe-management.md#inactive-capture-points), both queries failed to find `LAB-CAP` but returned parts of `ROSE2`. Several settings changed between those trials. The reason for the difference is still open. Rosetta flags autonomous point names longer than eight characters or containing characters outside letters, numbers and underscores.

## Catalyst SD-WAN

Managed XE uses its own privileged EXEC commands. Rosetta reads a single filter with an optional Ethernet attachment. The [qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) dates IPv4 matching to 17.7.1a and IPv6, access list and class map selectors to 17.9.1a. Compare the [monitoring guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.html) with the exact edge release.

- Source and destination each accept a host, prefix or `any`. An explicit `bidirectional` keeps both directions.
- IPv6 supports protocol numbers as well as TCP and UDP names. TCP and UDP accept independent source and destination comparisons, including `eq`, `lt`, `gt`, `neg` and `range`. Numeric ports run from 0 to 65535. The two ordered range endpoints and the spelling `neg` need confirmation on a managed edge.
- The parser accepts a named access list or class map in place of an inline filter. The audit flags external definitions for review. It rejects configurations that replace an earlier selector in the same input.

These are documentation examples. They need an onboarded edge to verify configuration and traffic.

## Run the saved examples

```sh
python -m tools.replay_snippets --feature 'Packet capture' --jobs 3
```

The replay checks the original setup, [expected fields](../fixtures/operation-models.json), YANG validation and regenerated commands. The normal running configuration parser continues to reject these temporary commands. See the [isolated traffic test](../lab/c8000v/README.md#check-temporary-capture-filters-on-two-ethernet-ports) for evidence about their effects.
