# Ethernet breakout projection

This optional projection models a narrow set of global breakout statements. It does not claim that a selected lane mode is supported by every line card, optic, port group, or software release. Hardware qualification must check the exact platform and module documentation and verify the resulting child interfaces and forwarding state.

## Supported forms

For the Catalyst 9300, IOS XE 17.14 uses module 1 and stack members 1 through 8. The command selects a port or a contiguous ascending range. The model represents positions 1 through 4 because the C9300X-NM-4C allows four. The C9300-NM-2Q uses only 1 and 2. On C9300X-48HXN with C9300X-NM-2C, only port 1 supports breakout. The two C9300X modules exclude breakout with 100G QSFPs. The command alone does not identify the module. The [stack and module examples](../fixtures/hardware/iosxe.json) record their assumptions.

The [EOS examples](../fixtures/hardware/eos.json) target port group 1 on **DCS-7050Q-16**. Select `Et15/1-4` for the QSFP+ port or `Et17-20` for the SFP+ ports. Changing the selection can restart the forwarding agent and interrupt service. The EOS guide gives different port assignments for DCS-7050QX-32S in its layout table and command reference. That model remains unresolved. Group 2 also needs separate verification.

The adapter rejects unknown forms, duplicate EOS group declarations, and overlapping IOS XE port declarations for one switch and module. No `no` form or operational command is modeled. Round-trip validation checks representation only.

## References

- [Cisco Catalyst 9300 Series Switches, IOS XE 17.14 Interface and Hardware Components Configuration Guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-14/configuration_guide/int_hw/b_1714_int_and_hw_9300_cg.pdf#page=24)
- [Arista EOS 4.37 Ethernet Ports](https://www.arista.com/en/um-eos/eos-ethernet-ports)
- [Arista EOS User Manual, Ethernet port groups](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=1362)
