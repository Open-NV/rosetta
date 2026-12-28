# SNMP notification generation subset

This projection covers a few global notification-generation commands. It does not configure an SNMP receiver, community, user, access policy, or SNMP service reachability. Notification delivery needs a separately configured host. The platform must also support the selected notification and have relevant hardware sensors.

IOS and IOS XE accept the documented `envmon` selector and a bounded set of environmental event names. NX-OS supports the entity notification family and its documented subtypes. IOS XR accepts the global `sensor` and `entity` family commands. EOS accepts the global `entity` notification toggle. Broad commands without a family, `no` forms, recipients, credentials, and unrelated trap families are outside this subset.

The parser combines repeated selected events for one family and rejects duplicates or a mixture of family-wide and selected settings. A family-wide command uses the `all` scope. Repeated family-wide declarations are rejected.

## References

- [Cisco IOS SNMP Support Command Reference, environmental notifications](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/command/nm-snmp-cr-book/nm-snmp-cr-s4.html)
- [Cisco Catalyst 9300 IOS XE 17.18 Network Management Commands](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr/network_management_commands.html)
- [Cisco Nexus 9000 NX-OS 10.6 System Management Configuration Guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x.pdf#page=307)
- [Cisco 8000 IOS XR System Management Command Reference, SNMP server commands](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-snmp-server-commands.html)
- [Arista EOS 4.37 SNMP](https://www.arista.com/en/um-eos/eos-snmp)
