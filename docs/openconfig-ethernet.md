# Move Ethernet port settings through OpenConfig

Two ports can both say **100 Mbps, full duplex** and still disagree about whether to negotiate. Rosetta preserves that distinction when it translates the settings.

| Configuration | Speed | Duplex | OpenConfig `auto-negotiate` |
|---|---|---|---|
| [IOS XE input](../examples/iosxe-fixed-port.cfg) · [JSON](../examples/iosxe-fixed-port.json) | `speed 100` | `duplex full` | `false` |
| [EOS output](../examples/eos-fixed-port.cfg) · [JSON](../examples/eos-fixed-port.json) | `speed 100full` | Full | `false` |
| [EOS with negotiation](../examples/eos-advertised-port.cfg) · [JSON](../examples/eos-advertised-port.json) | `speed auto 100full` | Full | `true` |

## Try a Cisco to Arista conversion

Assume copper ports that support 100 Mbps. Run from the repository root after [installation](../README.md#try-it-with-python-311-or-newer).

```sh
rosetta parse iosxe examples/iosxe-fixed-port.cfg --openconfig > port.json
rosetta validate port.json --openconfig --target eos --rename-interface GigabitEthernet1/0/1=Ethernet1
rosetta translate eos port.json --openconfig --rename-interface GigabitEthernet1/0/1=Ethernet1 > port.cfg
diff -u examples/eos-fixed-port.cfg port.cfg
```

The two IOS XE commands become one EOS command. The comparison should show no differences.

```text
interface Ethernet1
 speed 100full
!
```

Both [OpenConfig files](../examples/eos-fixed-port.json) contain the following Ethernet settings. The interface name changes from `GigabitEthernet1/0/1` to `Ethernet1`.

```json
{
  "openconfig-if-ethernet:ethernet": {
    "config": {
      "auto-negotiate": false,
      "port-speed": "openconfig-if-ethernet:SPEED_100MB",
      "duplex-mode": "FULL"
    }
  }
}
```

Try comparing the two EOS examples as opposite ends of a link.

```sh
rosetta check-ethernet-pair eos examples/eos-fixed-port.cfg eos examples/eos-advertised-port.cfg
```

Expect exit 1 and `autonegotiation-mismatch`. The second port offers 100 Mbps during negotiation. The first port forces it. Review both ports and the physical media before making a change.

## What Rosetta can preserve

The [bundled Ethernet model](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ethernet.yang) uses one speed identity. When a speed or duplex is present, Rosetta requires an explicit `auto-negotiate` value in OpenConfig. This prevents an omitted field from turning a fixed speed into an advertisement. Specify the target OS when importing or validating. Include any required port renames.

| OS | Translation and assumptions |
|---|---|
| [Cisco IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-2_3_e/command/reference/cr_2960/cli3.pdf#page=74) | On supported copper ports, a 10 or 100 Mbps speed with full or half duplex means a fixed setting. A pair of automatic settings requests negotiation. A single rate following `speed auto` restricts the offer. |
| [Standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9400/software/release/26-x/command_reference/b_26x_9400_cr/interface_and_hardware_commands.html) | The [RJ45 command rules](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/interface/command/ir-xe-3se-3850-cr-book.pdf#page=184) apply to the example above. Rosetta also recognizes explicit negotiation and combined settings. It can write separate commands for an equivalent combined request. |
| [SD-WAN managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) | Negotiation controls and selected 26.2.1 RJ45 `port-settings` combinations. Fixed rates require explicit negotiation off. A single `speed auto-list` rate is an offer. Verify Manager preview and deployed YANG configuration on the actual module. |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-105x/m_configuring_basic_interface_parameters_93x.html) | `negotiate auto 25000` on eligible native 25G copper ports. Disabling it does not force 25G. The negative form stays in Rosetta's native model. Check FEC and exclude breakout ports. |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/ethernet-interface-commands.html) | Explicit Gigabit Ethernet negotiation on or off. A forced 10, 100 or 1000 Mbps setting assumes negotiation off and a compatible copper SFP and line card. A fixed duplex command cannot be inferred. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-ethernet-ports) | Separate forced and negotiated modes, including 10 and 100 Mbps copper forms and selected explicit higher speeds. An explicit `forced 1000full` or `forced 1000half` requires a [compatible port](../fixtures/hardware/eos.json). Rosetta refuses to drop lane counts or a transceiver selector. |
| [SONiC](sonic-advertised-speeds.md) | With `autoneg` off, `speed` is the fixed rate. With it on, one numeric `adv_speeds` value is an offer. Preserve multiple rates, `all`, or a separate fallback speed in the native model. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) | Paired `auto` settings request negotiation. A numeric rate with explicit duplex requests manual operation. Verify [driver behavior](https://github.com/vyos/vyos-1x/blob/current/python/vyos/ifconfig/ethernet.py) and NIC support. |

**Flow control.** The OpenConfig switch `enable-flow-control` maps to explicit matching send and receive values on supported IOS, standalone IOS XE and EOS ports. See [the 10G fiber example and the cEOS counter results](ethernet-pause.md). VyOS can express an explicit disable. Keep asymmetric directions, a single direction or Cisco `desired` in [Rosetta's native model](ethernet-controls.md#ethernet-pause). Omission leaves the OpenConfig field absent.

**Multiple speeds.** The native model keeps each list in its original order. The pair check looks for at least one common rate when both sides provide explicit offers. A missing or unrestricted SONiC list leaves the available rates unknown. A dormant fixed rate cannot establish agreement. A common offer still requires a link test.

## What the labs verified

- [Four cEOS cases](../fixtures/captures/eos/link/trial-4.json) retained the two 100 Mbps forms and both symmetric flow-control settings. An earlier [1000full rejection](../fixtures/captures/eos/link/trial-1.json) remains in the record.
- [Seven SONiC cases](../fixtures/captures/sonic/campaigns/sonic-port-rates-7/manifest.json) preserved the supplied strings in CONFIG_DB. They establish storage only.
- [Automated tests](../tests/opennv/test_openconfig_ethernet.py) check the JSON, regenerated commands and rejection of lossy translations. Cisco and VyOS examples in this comparison were checked offline.

The virtual ports had no physical negotiation partner. Verify port mode, negotiated rate, duplex, error counters and [pause behavior](ethernet-controls.md#physical-verification) on the intended hardware before rollout.
