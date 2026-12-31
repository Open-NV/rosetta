# Cisco IR800 application hosting on classic IOS

On the IR809 and IR829, a Linux guest runs applications alongside Cisco IOS. Rosetta reads and writes the guest's Ethernet connection, CPU share, login list, Host Device Management setting and recovery timer. The [18 examples](../fixtures/hardware/ios.json#L651) are based on documentation and published configurations. **We have not tested them on an IR800.**

The [Services-Ready Engine](https://www.cisco.com/c/en/us/products/collateral/routers/1900-series-integrated-services-routers-isr/data_sheet_c78-553913.html) in other IOS routers is a separate module. These examples cover the IR800 guest only.

## Check a guest connection

On an IR829, the internal guest port is GigabitEthernet5. An IR809 uses GigabitEthernet2. The following [IR829 example](../fixtures/hardware/ios.json#L804) gives the guest a small IPv4 subnet and enables IPv6 on the internal link.

```text
interface GigabitEthernet5
 ip address 192.0.2.1 255.255.255.252
 ipv6 address autoconfig
 ipv6 enable
 no shutdown
iox client enable interface GigabitEthernet5
no iox recovery-enable
ip dhcp pool LAB-IOX
 network 192.0.2.0 255.255.255.252
 default-router 192.0.2.1
```

The guest requests an IPv4 lease from IOS. The [IPv6 settings](address-clients.md#ipv6-autoconfiguration-on-ios-and-standalone-ios-xe) apply to the IOS end of the link. Cisco's [IR800 guest guide](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/b_guestos.html) requires IPv6 on both ends for registration. The offline check reports a missing interface, explicit shutdown or missing IPv6 configuration. Check guest registration separately on the router.

The [IR809 lab example](https://community.cisco.com/kxiwq67737/attachments/kxiwq67737/docs-iot/45/1/EI-4-IA-Test-POC.pdf#page=9) and [IR829 community example](https://community.cisco.com/t5/routing-and-sd-wan/ir829-how-to-configure-nat/td-p/3893776) show the interface bindings and explicit disabled settings. We used synthetic addresses. The examples omit credentials, external connectivity and application installation.

## Interpret the settings

| IOS command | What to check |
| --- | --- |
| `iox hypervisor sched-policy 30` | VDS gets 30% of one shared CPU core. The guest gets the remaining 70%. The [earlier Cisco guide](https://www.cisco.com/c/en/us/td/docs/routers/access/800/829/software/configuration/guide/b_IR800config/guestos.html) lists 10 through 90 in steps of 10. Check the installed release before using those values. |
| `iox aaa authentication LAB-IOX` | Look for `aaa new-model` and the matching login method list. Test both authentication and fallback on a lab router with a recovery path. |
| `iox hdm-enable` | Check that the Host Device Management service package is installed. Rosetta preserves `no iox hdm-enable` separately from an omitted setting. |
| `iox recovery-enable` | **This can reinstall the guest OS** if it fails to register. Cisco documents a default timeout of five minutes and a maximum of 15. Rosetta distinguishes an omitted timeout from an explicit five. |
| `no iox recovery-enable` | Records explicit disablement. Rosetta never adds this command to fill in a missing setting. |

Use recovery examples for offline review only. We assumed positive whole minutes from 1 to 15 for an explicit timer. Confirm the minimum on the target release. A missing registration can indicate a networking issue even when the guest disk is healthy.

## Reproduce the offline checks

```sh
python -m pytest -q tests/opennv/test_ios_ir800.py tests/opennv/test_address_client.py
```

The [tests](../tests/opennv/test_ios_ir800.py) compare the parsed settings with [saved expectations](../fixtures/hardware-baseline/ios.json), check references, and reject ambiguous inputs. The IOx settings use the [OpenNV model](../opennv_rosetta/yang/opennv-rosetta.yang). Rosetta stops if a conversion to OpenConfig or another operating system would lose those settings. [IOS XE IOx enablement](iox.md) has a different command and scope.

To help verify this on hardware, [share a sanitized excerpt](../CONTRIBUTING.md#share-a-production-example) with the router model, IOS and guest versions, and whether the guest registered. Check CPU allocation against the running hypervisor. Keep passwords, raw logs and guest images private.
