# Check Ethernet pause on a 10G link

A congested port can ask the other end of a link to pause transmission. A sender needs a peer that honors its requests. **IEEE 802.3x pauses the whole link.** Priority flow control (PFC) has separate settings for individual traffic classes. This check does not establish PFC support or guarantee zero packet loss.

## Convert an IOS port to EOS

The [Catalyst 6500 example](../fixtures/devices/ethernet/ios-10g-pause.cfg) enables both directions on a fixed-rate fiber port.

```text
interface TenGigabitEthernet1/2
 flowcontrol send on
 flowcontrol receive on
```

From the checkout with Rosetta installed, run these commands offline.

```sh
rosetta parse ios fixtures/devices/ethernet/ios-10g-pause.cfg --openconfig > pause.json
rosetta translate eos pause.json --openconfig --rename-interface TenGigabitEthernet1/2=Ethernet1
```

The [OpenConfig JSON](../fixtures/devices/ethernet/ios-10g-pause.json) contains `"enable-flow-control": true`. The [EOS result](../fixtures/devices/ethernet/eos-10g-pause.cfg) sets each direction explicitly.

```text
interface Ethernet1
 flowcontrol receive on
 flowcontrol send on
!
```

Use the native model without `--openconfig` when only one direction is present or the two settings differ. Rosetta refuses to reduce those cases to a single boolean. If an option is absent, Rosetta leaves it unspecified.

| Device | Scope and remaining check |
|---|---|
| [Catalyst 6500, classic IOS](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst6500/ios/15-4SY/config_guide/sup2T/15_2_sy_swcg_2T/configuring_interfaces.html) | Use explicit `on` or `off` on the documented 10G fiber ports. Reserve `desired` for Gigabit Ethernet. |
| [Catalyst 4500, standalone IOS XE](https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/catalyst4500/XE3-11-0E/configuration/guide/xe-311-cg.pdf#page=466) | The guide describes separate 10G defaults and shows both directions active on a 10G link. Its send command example uses a Gigabit interface. Confirm send support on your exact line card before using [this example](../fixtures/devices/ethernet/iosxe-10g-pause.cfg). |
| [Managed IOS XE](ethernet-controls.md#ethernet-pause) | The managed example records negotiation. Rosetta does not infer explicit send or receive controls from it. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-ethernet-ports) | Both administrative settings survived the virtual test. The operating mode and hardware response still need verification. |

For the new Cisco send cases, use `TenGigabitEthernet<slot>/<port>` without independent speed, duplex or negotiation commands. Check the actual module and optic. A port name alone does not establish its speed or media. Rosetta keeps the physical review open even if the configuration converts successfully.

## Compare before and after readings

The following [synthetic Gigabit examples](../fixtures/devices/ethernet/) have explicit rates and separate administrative and operating columns. The original totals differ. During the sample interval the sender advances from 38 to 42 and the receiver from 34 to 38. Both saw **four additional frames** in the same direction.

```sh
cd fixtures/devices/ethernet
rosetta check-ethernet-pair ios ios-pause.cfg iosxe iosxe-pause.cfg \
  --left-flowcontrol-before ios-pause-before.txt --left-flowcontrol ios-pause.txt \
  --right-flowcontrol-before iosxe-pause-before.txt --right-flowcontrol iosxe-pause.txt
```

Use only the table, including headers and separator, without the prompt. Supported formats include [IOS port counters](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/lanswitch/command/lsw-cr-book/lsw-s1.html), [IOS XE Gi and Te rows](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst4500/XE3-10-0E/command/reference/xe-310-cmd/show1.html) and EOS Et rows. The compact IOS `Interface Send Receive` display supports a settings check only. Use the counter tables to measure changes.

* With one reading per side, Rosetta compares the sender’s operating state with the other port’s receiver when both report it.
* With two readings per side, Rosetta also checks each transmitter’s increase against the opposite receiver’s increase. Capture the same time window at both ends. A difference can reflect collection timing, so check the timestamps before diagnosing loss.
* Missing readings, a counter decrease or changed modes invalidate the interval. Collect new readings after a reset or wrap. A direction with zero activity still needs a traffic test.
* An operating state of `unknown` remains unverified. Matching totals cannot demonstrate that the transmitter actually stopped. The pair check also requires a comparable port rate to pass.

## What happened in the lab

The [saved cEOS 4.35.8M observations](../fixtures/captures/eos/link/pause.json) cover five steps. The switch retained both directions on, send only, both directions off, receive only and both on again. Rosetta converted the symmetric inputs from IOS and IOS XE through OpenConfig. The asymmetric inputs used EOS commands directly.

The isolated peer sent three [zero-time MAC control frames](https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/802.3-Pause-Frame-Transmission) at each of three steps. A zero value requests that transmission resume. The switch-side virtual Ethernet interface saw **all nine**. EOS reported zero in each pause counter and `unknown` for each operating direction. We could verify arrival at the virtual interface only.

With the [private cEOS image prepared](../lab/eos/README.md), run `bash lab/eos/run.sh pause-link` to reproduce the isolated test. On physical equipment, use a spare pair of ports. Record both directions, queue depth, drops and recovery during controlled load. [Contribute sanitized observations](../CONTRIBUTING.md) with the device model, release, module and optic.
