# Managed C-NIM DHCP snooping candidate

Cisco's [C-NIM module guide](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html)
documents DHCP snooping on the module's Layer 2 switch ports. It documents
global `ip dhcp snooping`, says a server-facing port is trusted with
`ip dhcp snooping trust`, and says a client-facing port is untrusted with
`no ip dhcp snooping trust`. The guide states that all ports are untrusted by
default and lists DHCP snooping VLAN as disabled by default. It does not show
the VLAN-enable CLI form.

The candidate includes `ip dhcp snooping vlan <id>` using the syntax shown in
Cisco's [IOS XE 17.13 Catalyst 9200 DHCP guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/17-13/configuration_guide/ip/b_1713_ip_9200_cg/configuring_dhcp.html).
That source supplies IOS XE command syntax on a different Catalyst switch
family. Treat this syntax as an assumption until both C-NIM support and
SD-WAN Manager acceptance have been verified.
VLAN IDs in this bounded candidate are 1 through 4094. Physical interface
names are limited to the documented C-NIM-8T offsets `GigabitEthernet0/1/0`
through `GigabitEthernet0/1/7`. This candidate represents only the Layer 2
switch-port role.

```text
ip dhcp snooping
ip dhcp snooping vlan 10
interface GigabitEthernet0/1/2
 ip dhcp snooping trust
interface GigabitEthernet0/1/3
 no ip dhcp snooping trust
```

Cisco's C-NIM guide requires IOS XE Dublin 17.11.1a or later for C-NIM-8T.
The [Cisco module matrix](https://www.cisco.com/site/us/en/products/networking/sdwan-routers/catalyst-8300-series-platforms/interfaces-modules/index.html)
lists C-NIM-8T support floors of IOS XE 17.11.1, XE SD-WAN 17.11.1, and
Manager 20.11.1. Those are separate product compatibility floors. They do not
establish a tested command-release pairing.

Manager qualification remains unknown. The [SD-WAN qualified CLI appendix](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appendix.html)
does not list the DHCP snooping commands in this candidate. Cisco's
[CLI add-on guidance](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html)
requires commands to be qualified and warns unsupported commands cause
configuration errors or failures. No Manager template, preview, deployment,
or device readback is evidenced. Cases in the [supplement](../fixtures/supplements/iosxe-sdwan-cnim-snooping.json)
are syntax-candidate and parser-scope checks only. Rejected inputs do not
represent claimed device rejections.

The Python parser and YANG module provide an offline review representation.
Their renderer is for review only and does not imply management support.

## Offline review

Save the native input of a supplement case to `module.cfg` and use the
dedicated commands. The model keeps the template status unqualified.

```sh
rosetta parse-cnim-snooping module.cfg > module.json
rosetta translate-cnim-snooping module.json
python -m pytest -q tests/opennv/test_managed_cnim_snooping.py
```

For a qualified target, verify the Manager preview and attached readback,
VLAN membership and each trust boundary. Check an authorized server exchange,
the client binding and rejection of an unexpected offer arriving on an
untrusted port. Test detach and restore on an isolated module.
