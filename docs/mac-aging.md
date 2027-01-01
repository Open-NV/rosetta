# Dynamic MAC aging timers

This projection models dynamic MAC address-table aging timers for the `ios`,
autonomous `iosxe`, `nxos` (Nexus 9000 NX-OS 10.3), and `eos` profiles. It does
not model secure MAC aging, interface-level NX-OS timers, or reset commands.
Timer `0` disables dynamic aging. Static entries are separate from these
timers.

IOS and IOS XE accept a global timer and per-VLAN timers, each in the range
10–1,000,000 seconds or `0`. IOS XE also accepts a routed-MAC timer in that
range. These scopes render as distinct commands. EOS supports a global timer
in the same range. NX-OS 9K 10.3 supports
the global timer in the range 120–918,000 seconds or `0`. Other NX-OS releases
and platforms can differ. Vendor defaults are 300 seconds for IOS, IOS XE,
and EOS, and 1,800 seconds for NX-OS 9K 10.3. Defaults are not emitted by this
projection.

[OpenConfig conversion](openconfig-fdb.md#when-to-keep-the-native-settings) preserves positive global timers through 65,535 seconds when both platforms support the value.

### IOS example

```text
mac address-table aging-time 600
mac address-table aging-time 0 vlan 120
```

### IOS XE example

```text
mac address-table aging-time 120
mac address-table aging-time 0 routed-mac
mac address-table aging-time 600 vlan 240
```

The [EOS trial capture](../fixtures/captures/eos/mac-aging/trial-1.json)
records successful CLI acceptance and exact configuration readback for global
timers of `120`, `0`, `10`, and `1000000` seconds. It also records VLAN 240
and the static unicast drop entry `0200.0000.0240`. The trial checked
configuration readback only and sent no traffic.

## Vendor references

- [Catalyst 2960 IOS 15.0(2)SE: address aging](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960/software/release/15-0_2_se/configuration/guide/scg2960/swadmin.html)
- [Catalyst 9000 IOS XE 17: MAC configuration and aging syntax](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/cdp-lldp-mac-udld/cdp-lldp-mac-udld-configuration-guide/c-configure-mac.html)
- [Nexus 9000 NX-OS 10.3: Layer 2 switching and aging time](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/103x/configuration/layer-2-switching/cisco-nexus-9000-nx-os-layer-2-switching-configuration-guide-103x/m-configuring-layer-2-switching.html)
- [Arista EOS 4.37: Data Transfer, Aging Time](https://www.arista.com/en/um-eos/eos-data-transfer)
