# Did the translated VLANs keep traffic separate?

**Yes, for the traffic we tested on cEOSarm-lab 4.35.8M.** We sent 256 synthetic Ethernet broadcasts across six private links. We observed all 384 expected copies, including the expected VLAN tags. Forty-eight input frames were supposed to go nowhere and none appeared on any receiver. We saw no extra copies.

## Follow the configuration

The [original IOS XE example](../../../fixtures/openconfig-vlan-sources.json) is the synthetic `sonic-oc-vlan-xe-mixed` case. A previous trial saved its translation on [virtual SONiC](../../../fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/sonic-oc-vlan-xe-mixed.json). We read those saved settings into [OpenConfig](../../../fixtures/captures/eos/vlan-path/switched.json), renamed the ports and applied [the resulting EOS commands](../../../fixtures/captures/eos/vlan-path/translated.cfg) to Ethernet2 and Ethernet6.

The [complete lab configuration](../../../fixtures/captures/eos/vlan-path/initial.cfg) adds four reference ports. Ethernet2 through Ethernet5 are access ports for VLANs 220 through 223 in order. Ethernet7 allows all four VLANs with native VLAN 220. Ethernet6 is the trunk under test.

| Phase | Ethernet6 allowed VLANs | Where untagged frames from Ethernet6 appeared | VLAN 221 from Ethernet3 reached Ethernet6 |
|---|---|---|---|
| Initial translation | 220–222 | Ethernet4 untagged and Ethernet7 tagged 222 | 4 of 4 |
| Remove 221 and add 223 | 220, 222–223 | Ethernet4 untagged and Ethernet7 tagged 222 | 0 of 4 |
| Move the native VLAN to 223 | 220, 222–223 | Ethernet5 untagged and Ethernet7 tagged 223 | 0 of 4 |
| Restore the original settings | 220–222 | Ethernet4 untagged and Ethernet7 tagged 222 | 4 of 4 |

At every step Ethernet7 still received the VLAN 221 frames. This control confirms that Ethernet3 was sending while Ethernet6 excluded that VLAN. The [observations](../../../fixtures/captures/eos/vlan-path/observations.json) include both directions on the trunks and the four access ports. Each traffic row uses `0` for an untagged frame. We did not send priority-tagged VLAN 0 frames.

The [frame counter](frames.py) uses a private marker and compares each complete Ethernet frame. It restores tags reported separately by Linux through [packet socket auxiliary data](https://man7.org/linux/man-pages/man7/packet.7.html) and the [VLAN validity flags](https://github.com/torvalds/linux/blob/master/include/uapi/linux/if_packet.h). Only synthetic frame counts leave the guest.

## Recover an omitted access mode

The [saved configuration](../../../fixtures/captures/eos/vlan-path/observed.cfg) lists the access VLANs but omits the explicit access mode commands. The [selected switchport status](../../../fixtures/captures/eos/vlan-path/ports.json) reports static access in both administrative and operational mode. Use both files from the same switch and observation window.

```sh
lab=fixtures/captures/eos/vlan-path
.venv/bin/rosetta parse eos "$lab/observed.cfg" --openconfig --eos-switchports "$lab/ports.json"
```

The optional JSON file uses the exact `show interfaces EthernetN switchport` command as each key. Keep only the fields shown in the sample. Rosetta requires the same switched ports in both inputs. It checks the modes, access VLANs, native VLANs and trunk lists. Missing or conflicting evidence stops conversion. Without the file, an omitted mode remains unknown. Rosetta cannot verify the age or origin of the file.

## Repeat the test

From the repository root, replay the archived measurements without starting a switch.

```sh
.venv/bin/python -m pytest -q tests/opennv/test_eos_vlan_path.py tests/opennv/test_ethernet_pair_vlans.py
```

For a live run, use the [verified local image](../README.md), stop other network OS labs and run the following command. The [pinned runner](https://github.com/Open-NV/rosetta/tree/0ec9bc759031ed0e1ed8b138947e7143f122a925/lab/eos/vlan_path) creates a single isolated switch, uses only its own private links and removes it on exit.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh vlan-path
```

Review `$cache/captures/vlan-path/observations.json`. A completed run means the measurements finished. Compare the counts with the [independent expectations](../../../tests/opennv/test_eos_vlan_path.py).

This trial measures broadcast delivery after a settling period. A [follow-up trial](../vlan_restart/README.md) checked unicast forwarding and restart. Convergence during a change and physical switch behavior remain open. It does not test forwarding on the original Cisco or SONiC devices. [Share a short sanitized example](../../../CONTRIBUTING.md#share-a-production-example) if your switch reports different defaults or tagging.
