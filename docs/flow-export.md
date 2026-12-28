# NetFlow, IPFIX, and cFlowd

The flow-export projection keeps each platform's exporter model and interface attachment in its source profile. It supports IOS legacy NetFlow v5/v9 export and ingress attachment, Flexible NetFlow records/exporters/monitors on IOS and IOS XE, NX-OS 10.7 NetFlow, IOS XR 25.x map-based NetFlow with sampler attachment, EOS 4.37 sampled or hardware trackers, VyOS NetFlow accounting, and cEdge policy visibility.

The examples use documentation-only addresses. A configuration projection confirms syntax and typed intent. It does not establish collector reachability, ASIC support, traffic observation, export correctness, or resource headroom. IOS XE Flexible NetFlow fields and hardware availability vary by platform. NX-OS flow records and interface support depend on the model and forwarding resources. IOS XR flow maps and sampler attachment require platform-specific support. EOS sampled and hardware tracking are separate modes, and hardware tracking requires a supported model and port. VyOS exporter support varies by release.

For IOS XE Catalyst SD-WAN, `policy flow-visibility` and `flow-visibility-ipv6` enable LAN traffic visibility. Cflowd collector details are configured globally in SD-WAN Manager. That collector configuration is outside the native CLI subtree represented here. Do not attach another flow monitor to an interface after visibility is enabled.

On IOS XR, exporter-map, monitor-map, and sampler-map syntax overlaps with IOS XR sFlow. The parser pre-scans statements to select a single documented mode. A configuration mixing sFlow and NetFlow map syntax is rejected instead of being flattened.

## Platform references

- [Cisco IOS Flexible NetFlow configuration](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fnetflow/configuration/15-mt/fnf-15-mt-book.html)
- [Cisco IOS XE Flexible NetFlow guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/fnf-avc/flexible-netflow-configuration-guide.html)
- [Cisco Catalyst SD-WAN qualified flow-visibility commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html)
- [Cisco Nexus 9000 NX-OS 10.7 NetFlow guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-netflow-104x.html)
- [Cisco IOS XR NetFlow guide, ASR 9000 25.x](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/25xx/netflow/configuration/guide/b-netflow-cg-asr9k-25xx/configuring-netflow.html)
- [Arista EOS sampled flow tracking 4.37](https://www.arista.com/en/um-eos/eos-sampled-flow-tracking)
- [VyOS flow accounting](https://docs.vyos.io/en/latest/configuration/system/flow-accounting.html)
