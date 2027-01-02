# SNMP notification generation subset

This projection covers a few global notification-generation commands. It does not configure an SNMP receiver, community, user, access policy, or SNMP service reachability. Notification delivery needs a separately configured host. The platform must also support the selected notification and have relevant hardware sensors.

IOS and IOS XE accept the documented `envmon` selector and a bounded set of environmental event names. NX-OS supports the entity notification family and its documented subtypes. IOS XR accepts the global `sensor`, `entity` and `snmp` family commands. EOS accepts the global `entity` notification toggle. Broad commands without a family, recipients, credentials and unrelated trap families are outside this subset. Only the XR `snmp` family accepts `no` forms.

The parser combines repeated selected events for one family and rejects duplicates or a mixture of family-wide and selected settings. A family-wide command uses the `all` scope. Repeated family-wide declarations are rejected.

## IOS XR link traps

[IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/general-administration/command/b-general-administration-command-ios-xr-asr9000/m_yr_snmp.html) accepts one event per command. Rosetta keeps enabled events in `event` and explicit suppressions in `disabled-event`. The supported events are `linkup`, `linkdown`, `authentication`, `coldstart` and `warmstart`. For example, this pair requests only one direction of link notifications and explicitly disables the other.

```text
snmp-server traps snmp linkup
no snmp-server traps snmp linkdown
```

A bare `snmp-server traps snmp` selects the whole family. Its `no` form sets the scope to `none`. Combining a family-wide command with individual events or repeating the same event is rejected. [Interface suppression and link logging](interface-logging.md#ios-xr-link-alerts) are independent.

## References

- [Cisco IOS SNMP Support Command Reference, environmental notifications](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/command/nm-snmp-cr-book/nm-snmp-cr-s4.html)
- [Cisco Catalyst 9300 IOS XE 17.18 Network Management Commands](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/network_management_commands.html)
- [Cisco Nexus 9000 NX-OS 10.6 System Management Configuration Guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=307)
- [Cisco 8000 IOS XR System Management Command Reference, SNMP server commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-snmp-server-commands.html)
- [Arista EOS 4.37 SNMP](https://www.arista.com/en/um-eos/eos-snmp)
