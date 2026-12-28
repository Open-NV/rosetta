# Ethernet WAN and RIP families on VyOS

The [candidate](candidate.set) uses an untagged IPv4 /31 and VLAN 410 with an IPv4 /31 and IPv6 /127. RIPv2 selects the tagged transit network, sends and accepts version 2 on the VLAN interface, and uses timeout and garbage collection values of 195 and 125 seconds. RIPng selects the IPv6 /127 and uses 205 and 135 seconds.

All 11 commands matched the [committed configuration](running-readback.set) on the signed rolling ISO identified in [provenance](provenance.json). The lab compared quoted values as command tokens and excluded verified unchanged boot identities. The [runner](../../../../lab/vyos/run.sh) used one software-emulated vCPU in an isolated live guest. No neighbor, tag forwarding, installed route or reboot persistence was tested.

Reproduce with `lab/vyos/run.sh wan` on an idle lab host. The [VyOS Ethernet guide](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) describes VLAN interfaces. The [command coverage report](https://docs.vyos.io/en/rolling/coverage.html) identifies several RIPng paths as undocumented. The captured evidence applies to this build.
