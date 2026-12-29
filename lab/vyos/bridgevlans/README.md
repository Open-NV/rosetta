# VyOS bridge VLAN configuration probe

On the signed VyOS 2026.12.24-0014 rolling ISO the
[ten inputs](candidate.set) committed and matched the
[observed commands](../../../fixtures/captures/vyos/bridgevlans/running-readback.set).
The device changed order and quoted values. The
[comparison](../../../tests/opennv/test_vyos_bridgevlans_capture.py)
checks both token sets and typed models. The
[run record](../../../fixtures/captures/vyos/bridgevlans/provenance.json)
identifies the boot image and runner files. It uses only two synthetic Ethernet members. The
[VyOS 1.5 bridge guide](https://docs.vyos.io/en/1.5/configuration/interfaces/bridge.html)
documents VLAN-aware bridges, native and allowed VLANs, bridge VIF addresses,
STP and interface MTU. Its `br100` example explicitly places tagged and
untagged members on the VLAN-aware bridge and configures an IP address on a
VIF. It describes the VIF as the L3 interface on that VLAN, the supported IRB
form in this profile. The profile has no separate global VLAN database object;
VLAN membership is under the bridge and VLAN interfaces are `vif` entries.

The fixed candidate checks these settings:

* `br100`: VLAN-aware bridge, STP with the documented 2-second hello timer,
  MTU 1500, `eth0` trunk allowing VLANs 10–20, `eth1` access/native VLAN 10,
  and IPv4 VIF gateways on VLANs 10 and 20.
* `br101`: MTU 1400 and explicit administrative disable.

The test scope is **commit and exact configuration readback only**. The
isolated guest has one vCPU, two QEMU internal hubs and Docker network mode
`none`; the experiment generates no traffic and makes no forwarding, STP
convergence, VLAN isolation or MTU dataplane claim. The `br101` row is
intentionally down to make administrative state explicit while `br100`
remains enabled. The two bare Ethernet entries were unchanged. If a guest includes hardware
identifiers, the sanitizer checks that they stay unchanged and omits them
from the exported configuration.

`preflight.py` binds the candidate to a SHA-256 digest, a hand-written model
oracle and Rosetta's parse/render round trip. `sanitize.py` accepts only the
exact release, ordered commands, two initial Ethernet identities and exact
final readback; it deletes the private raw transcript after export. The
sanitizer compares other configuration against the initial state and
keeps the device's ordering and quoting for the scoped commands.

Follow the [isolated runner prerequisites](../README.md#requirements).
From the repository root, run `sh lab/vyos/run.sh bridgevlans` with no
other lab guest present. The launcher checks the candidate before starting
and the container checks the ISO signature and digest before booting.
Read the output in the new directory under `.lab-cache/vyos-bridgevlans/`.

The current local typed profile cannot represent per-VIF MTU or per-member
administrative state, so this candidate does not claim those rows. Bridge MTU
and bridge-level administrative state are represented and tested.
