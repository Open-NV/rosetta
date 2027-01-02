# Cisco WAN optimization with AppNav and WAAS

AppNav selects traffic and sends it to a WAAS service node. Rosetta can read and write two different sets of IOS XE commands. Choose the mode that owns the configuration. Rosetta keeps the two models separate and refuses to translate one directly into the other.

| Router mode | What the example records | What still needs a lab |
|---|---|---|
| [Standalone IOS XE](../fixtures/devices/appnav/iosxe.cfg) | A controller on Loopback0, traffic classification, an ordered primary and backup pair, a service context and Ethernet WAN interception | Check support on the exact release. Observe new flows with the primary available, unavailable and restored. |
| [SD-WAN managed IOS XE](../fixtures/devices/appnav/managed.cfg) | Two controller addresses in VRF 2, a node group, a reference to policy P1 and interception on Tunnel2 and Tunnel3 | Supply the policy and VRF. Confirm the Manager preview, VPN 0 tunnels and actual traffic on an onboarded edge. |

## Check the files offline

Run these commands from the checkout after [installing Rosetta](../README.md#try-it-with-python-311-or-newer).

```sh
rosetta parse iosxe fixtures/devices/appnav/iosxe.cfg > standalone.json
rosetta translate iosxe standalone.json > standalone.cfg
rosetta parse iosxe_sdwan fixtures/devices/appnav/managed.cfg > managed.json
rosetta translate iosxe_sdwan managed.json > managed.cfg
python -m tools.replay_snippets --feature 'Application optimization' --jobs 2
```

The JSON uses the [Rosetta YANG model](../opennv_rosetta/yang/opennv-rosetta.yang). Under `xe-appnav`, the order in `distribute` determines which group is primary. Reversing the list changes the policy. A rule can pass traffic through or distribute it to one or two groups. Cisco permits one load monitor at a time.

For `managed-waas`, Rosetta associates bare group definitions with the WAAS context that names them. It keeps AppQoE separate. A managed service policy name alone leaves its contents unknown. The example shows a reference to P1 without a policy definition.

```sh
rosetta check-device iosxe fixtures/devices/appnav/iosxe.cfg --readback standalone.cfg
rosetta check-device iosxe_sdwan fixtures/devices/appnav/managed.cfg --readback managed.cfg
```

Both checks deliberately return exit code 1 for review, even if the files agree. Here the second file came from Rosetta. For an independent check, replace it with an authorized, sanitized configuration saved from the device. Keep credentials and authentication keys out of examples.

## What the Cisco guides establish

* [Cisco's standalone CSR and ASR guide](https://www.cisco.com/c/en/us/td/docs/routers/access/4400/appnav/csr-asr/appnav-book/csr_detail_config.html) describes classification by ACL, protocol or peer, a group of up to four controllers with exactly one local address, service nodes, per-context VRF selection and Ethernet interception. Service node discovery is specific to the CSR in this guide. The port-channel source address swap is a global setting.
* [Cisco's qualified Catalyst SD-WAN commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appnav-commands.html) show controller addresses with a VRF, the WAAS/1 context and global interception commands for transport tunnels. This example follows the 17.2.1v CLI template syntax. Verify later release support before use.

**Keep the reload delay example in a disconnected lab.** Cisco documents that it can drop TCP traffic, including BGP, and interrupt OSPF and EIGRP while the controllers synchronize. The [standalone plan](../fixtures/hardware/iosxe.json) describes the second controller and recovery checks. The [managed plan](../fixtures/hardware/iosxe_sdwan.json) describes what to verify on a controller.

## Catalyst 8000V trial

**Catalyst 8000V 17.18.05 rejected all six AppNav probes we could send.** The controller group, node group, class, policy, context and Ethernet interception failed. Eight dependent commands were skipped. Only the ordinary interface appeared in both reads. This test leaves the CSR, ASR and managed edge unverified. [See the recorded outcomes](../fixtures/captures/iosxe/c8000v-appnav/projection.psv) and [image and script checksums](../fixtures/captures/iosxe/c8000v-appnav/provenance.json).

Replay the result without booting the router.

```sh
python -m lab.c8000v.replay_appnav fixtures/captures/iosxe/c8000v-appnav/projection.psv
```

The [fixed plan](../lab/c8000v/appnav.psv) configures a local address, then tries the group, class, policy, context and Ethernet commands. It leaves the context disabled. The probe skips the commands inside a section if the router did not enter it. Two reads record only exact matches to the approved lines. The Ethernet interface can exist without WAAS.

Run `python -m lab.batch --iosxe appnav --plan` to inspect resource requirements. The [isolated runner](../lab/c8000v/README.md#appnav-xe-and-waas) needs a licensed local image. The public fixtures contain no Cisco software or raw console logs.
