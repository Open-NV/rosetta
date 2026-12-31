# Which VLANs come back after a restart?

**The saved VLANs came back.** On cEOSarm-lab 4.35.8M, an unsaved change moved untagged traffic from VLAN 222 to VLAN 223. Restarting the same virtual switch put it back on VLAN 222. Across the three stages the switch delivered 144 unicast frames and blocked 48 as expected. All 192 expected copies arrived, including the extra copies sent when a destination was unknown.

## Spot the unsaved change offline

Compare the [running commands](../../../fixtures/captures/eos/vlan-restart/unsaved.cfg) with the [startup commands](../../../fixtures/captures/eos/vlan-restart/startup.cfg). These are the VLAN and switchport sections we measured. The files exclude the rest of the device.

```sh
lab=fixtures/captures/eos/vlan-restart
.venv/bin/rosetta check-device eos "$lab/unsaved.cfg" --readback "$lab/startup.cfg"
```

The comparison exits with code 1. This excerpt from the [report](../../../docs/device-check.md#find-what-changed) identifies both differences without exposing any values.

```json
{
  "comparison": "different",
  "changed_fields": [
    "interfaces/interface/config/native-vlan",
    "interfaces/interface/config/trunk-allowed"
  ]
}
```

Compare the [commands after restart](../../../fixtures/captures/eos/vlan-restart/restarted.cfg) with the same startup file. This comparison exits with code 0.

```sh
.venv/bin/rosetta check-device eos "$lab/restarted.cfg" --readback "$lab/startup.cfg"
```

## How we checked delivery

We reused the [translated configuration and six private Ethernet links](../vlan_path/README.md). We saved the initial settings once with [`copy running-config startup-config`](https://www.arista.com/en/um-eos/eos-command-line-interface-cli), then changed Ethernet6 without saving. We restarted the same isolated container and waited for the ports to settle. We issued no configuration commands after restart.

| Stage | Allowed on Ethernet6 | Native VLAN | Untagged traffic to a learned address reached |
|---|---|---|---|
| [Saved](../../../fixtures/captures/eos/vlan-restart/saved.cfg) | 220–222 | 222 | Ethernet4 |
| Changed without saving | 220, 222–223 | 223 | Ethernet5 |
| After restart | 220–222 | 222 | Ethernet4 |

We used the same two synthetic addresses in four VLANs. After each round, the switch listed eight learned entries, one per address per VLAN. Removing VLAN 221 from Ethernet6 cleared that port’s entry for VLAN 221 while the other seven remained. After restart, none of our addresses appeared until we sent fresh traffic.

In each stage, 16 learning broadcasts preceded 64 unicast frames. Each group of four frames used one of three paths.

- For an unknown destination, we expected a copy on the matching access port and on the reference trunk.
- For a known destination, we expected only the matching access port to receive the frame.
- For replies from the four access ports, we expected only the trunk where the switch had learned the address for that VLAN.

Both destination tests included untagged frames and tags 220 through 224. A VLAN excluded from Ethernet6 had to produce zero copies. In the [recorded counts](../../../fixtures/captures/eos/vlan-restart/observations.json), `0` means untagged. The [counter](unicast.py) checks the full frame, restores tags reported separately by Linux and rejects duplicate deliveries.

## Repeat the check

Replay the recorded measurements with no network OS running.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_eos_vlan_restart.py
```

For a live run, use the [verified local image](../README.md) and stop other network OS labs first. The [runner](https://github.com/Open-NV/rosetta/tree/31a5e57ddc4f14b72ba033215e41290b8acf65f6/lab/eos/vlan_restart) uses one CPU, 3 GiB of memory and no external network. It removes the container on exit.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh vlan-restart
```

Review `$cache/captures/vlan-restart/observations.json`. The runner checks delivery against its plan. The [offline tests](../../../tests/opennv/test_eos_vlan_restart.py) independently check each counter, the switchport status and the settings returned by the guest. The [record of this run](../../../fixtures/captures/eos/vlan-restart/provenance.json) pins the image and scripts.

This trial leaves physical switch behavior, power loss, convergence time, traffic during restart and other software versions open. [Contribute a small sanitized example](../../../CONTRIBUTING.md#share-a-production-example) if you see different behavior on your equipment.
