# Which details can an Ethernet neighbor see?

Cisco Discovery Protocol (CDP) announces information to devices on the same link. On IOS and standalone IOS XE, a named list specifies fields to **hide** from outgoing announcements. A port with its own list uses that list **in place of the global list**.

## An exception that can reveal a software version

This example hides the platform and software version globally. A partner port uses a separate list that hides only the management address.

```text
cdp tlv-list DEFAULT
 platform
 version
!
cdp tlv-list PARTNER
 mgmt-address
!
cdp filter-tlv-list DEFAULT
interface GigabitEthernet1
 cdp filter-tlv-list PARTNER
!
interface GigabitEthernet2
 cdp enable
!
```

| Port | Selected list | Fields the list suppresses |
| --- | --- | --- |
| GigabitEthernet1 | PARTNER | Management address |
| GigabitEthernet2 | DEFAULT | Platform and software version |

**The partner list leaves the platform and software version unfiltered.** To suppress all three fields, also put `platform` and `version` in PARTNER. The management address field is distinct from the mandatory Address field. To keep a port silent, review CDP activation and [both LLDP directions](lldp.md) separately.

## Check a saved file offline

Save the example as `handoff.cfg`. The following code prints the list selected for each port and produces a classic IOS configuration.

```python
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.cdp import selected_filter

device = parse("iosxe", Path("handoff.cfg").read_text())
for port in ("GigabitEthernet1", "GigabitEthernet2"):
    print(port, selected_filter(device, port))
print(translate("ios", device))
```

For GigabitEthernet1, the lookup returns the following selection.

```json
{"scope": "interface", "name": "PARTNER", "blocked-tlv": ["mgmt-address"]}
```

Run `rosetta check-device iosxe handoff.cfg` to review a candidate. The warning `cdp-port-list-leaves-global-fields-unfiltered` means a port list omits at least one field hidden by the global list. `cdp-filter-global-activation-unconfirmed` means the supplied configuration does not explicitly enable CDP globally. Verify the current device state.

A declared port without either binding returns `None`. An undeclared port raises an error. This lookup reports configuration only. It cannot tell whether a device actually sent a packet.

Rosetta stores named lists under `system/config/cdp-tlv-list`. The `cdp-filter-tlv-list` reference can appear in system or interface configuration. These fields use [Rosetta’s YANG model](../opennv_rosetta/yang/opennv-rosetta.yang). Exporting a filtered configuration to OpenConfig or a profile without an equivalent mapping fails so the filter cannot disappear silently.

## What to check before deployment

- Supply every referenced list, including at least one member. Rosetta accepts names of 1–64 letters, digits, underscores, dots or hyphens, starting with a letter, digit or underscore. This is a conservative input rule.
- Compare the switch's available members with the [Cisco Secure CDP examples](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/configuration/15-mt/cdp-15-mt-book/cdp-15-mt-book_chapter_01.html). Cisco's examples mention `address`, but the same guide identifies Address and Device ID as mandatory. Rosetta rejects both as filter requests. It accepts `mgmt-address` as a separate option.
- Check the actual release. Cisco lists [IOS 15.4(1)T](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/configuration/15-mt/cdp-15-mt-book/nm-cdp-secure-cdp.pdf#page=15) and [IOS XE 3.10S](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cdp/command/cdp-cr-book/cdp-cr-a1.html). The command reference describes one binding per interface, port precedence and limitations after reload or failover. Translation gives a complete configuration. Replacing an existing binding on a running router can require explicit removal first.
- Observe the receiving peer before and after the change. Check phone VLAN selection, power negotiation and any topology tool that relies on the blocked fields. Repeat after reboot and after switching to the standby router if applicable.

The [IOS](../fixtures/research/ios.json) and [IOS XE](../fixtures/research/iosxe.json) files include 12 and 17 cases respectively with `cdp-filter` in the ID. They cover 18 member names, activation, port ranges, standalone definitions and overrides. The comparison ignores member ordering and flags missing fields and changed bindings.

## What the Cisco image did

On a fresh Catalyst 8000V running IOS XE 17.18.05, the [first attempt](../fixtures/captures/iosxe/c8000v-cdp-filter/trial-1/projection.psv) saved both list definitions and all six fields. Both attempts to apply a list returned errors.

On a [second boot](../fixtures/captures/iosxe/c8000v-cdp-filter/trial-2/projection.psv), `show cdp` reported that discovery was disabled. After `cdp run`, it reported an advertisement interval. This time the router accepted both bindings. The global binding appeared in two reads. The exact interface binding did not match either time.

The [first command plan](../lab/c8000v/cdp-filter.psv) is unchanged between the two trials. To reproduce the second trial, use `python -m lab.batch --iosxe cdp-filter-active`. A command prompt alone cannot tell us what a neighbor sees.

## What actually reached the two neighbors

The [first two-link run](../fixtures/captures/iosxe/c8000v-cdp-filter/trial-3/provenance.json) timed out while changing the router hostname, before any CDP commands ran. The [repeat](../fixtures/captures/iosxe/c8000v-cdp-filter/trial-4/projection.psv) used the factory prompt and explicitly enabled CDP and both Ethernet links. This time the interface binding appeared in the selected running configuration. Several setup details changed, so the earlier missing line remains unexplained.

The global list hid capability and platform. The port list hid software version. The observer checked those three fields on both links in each of five 22-second windows. The table lists which of the three fields were visible in **every** advertisement in each window.

| Change | GigabitEthernet1 | Frames | GigabitEthernet2 | Frames |
| --- | --- | ---: | --- | ---: |
| Start without filters | All three | 5 | All three | 5 |
| Apply global list | Version | 5 | Version | 5 |
| Override port 1 | Capability and platform | 4 | Version | 5 |
| Remove the override | Version | 4 | Version | 5 |
| Remove global binding | All three | 5 | All three | 5 |

The exception replaced the global filter. It let capability and platform through on port 1 again. All 48 CDPv2 frames matched the predictions. This checks outgoing announcements only. The test did not measure the other fields, forwarding, failover or persistence.

Run `python -m lab.batch --iosxe cdp-wire` for this two-link test. The [test plan](../lab/c8000v/run-c8000v-cdp-wire.exp) uses one boot for all five stages. The [saved record](../fixtures/captures/iosxe/c8000v-cdp-filter/trial-4/provenance.json) links each stage to an IOS XE example. To review the counts without starting Docker, run `python -m lab.c8000v.replay_cdp_wire fixtures/captures/iosxe/c8000v-cdp-filter/trial-4/projection.psv`.

## What the Arista image did

Arista describes [VM Tracer discovery for VMware hosts](https://www.arista.com/en/um-eos/eos-vm-tracer). Rosetta preserves the Ethernet setting `vmtracer vmware-esx` and its explicit `no` form in the EOS field `eos-vmtracer-vmware-esx`. The [four examples](../fixtures/supplements/eos-vmtracer.json) stay separate from general CDP coverage.

An isolated cEOSarm-lab 4.35.8M switch [rejected the command](../fixtures/captures/eos/vmtracer/observations.json) on Ethernet1. The peer saw three LLDP frames in the first 12 seconds and two in the 12 seconds after rejection. It saw zero CDP frames in both windows. No VMware host or vCenter session was present. The test never reached an enabled state. General EOS CDP configuration remains unconfirmed.

## Repeat the checks

Replay the saved snippets with `python -m tools.replay_snippets --feature CDP --feature LLDP --jobs 3`. The [parser tests](../tests/opennv/test_cdp_filters.py) also check wrong targets, missing definitions and conflicting settings.

For new live trials, use the [Cisco](../lab/c8000v/README.md) and [Arista](../lab/eos/README.md) image setup instructions. Check the schedule first.

```sh
python -m lab.batch --iosxe cdp-filter --eos vmtracer --plan
python -m lab.batch --iosxe cdp-filter --eos vmtracer
```

The scheduler groups guests according to available memory. A completed Arista trial with a rejected command reports one failed activation. The [observer](../lab/eos/vmtracer/frames.py) counts incoming, untagged frames on the private peer end. If activation succeeds, it checks the running configuration, listens for 70 seconds and tries removal. A positive LLDP control is required in each window. Only counts and selected commands are saved.
