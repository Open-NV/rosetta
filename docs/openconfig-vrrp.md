# Move an IPv4 virtual gateway between routers

Two routers can share a gateway address so clients can keep using it after a failure. Rosetta can translate the Ethernet port, its real address, the shared address, the VRRP group number and the election priority. **Check the version on both routers before applying a change.** The [bundled OpenConfig model](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ip.yang) has no protocol version field for this group.

## Try IOS to Arista EOS

The [IOS input](../fixtures/portable/vrrp-v2/ios.cfg) assigns 192.0.2.97/29 to a routed port. Clients use 192.0.2.100. Group 42 has priority 120.

```text
interface GigabitEthernet0/1
 ip address 192.0.2.97 255.255.255.248
 vrrp 42 ip 192.0.2.100
 vrrp 42 priority 120
```

From the repository root, run the following commands with Rosetta installed.

```bash
rosetta parse ios fixtures/portable/vrrp-v2/ios.cfg --openconfig > gateway.json
rosetta validate gateway.json --openconfig --target eos --vrrp-version 2 \
  --rename-interface GigabitEthernet0/1=Ethernet1
rosetta translate eos gateway.json --openconfig --vrrp-version 2 \
  --rename-interface GigabitEthernet0/1=Ethernet1
```

In the [full JSON](../fixtures/portable/vrrp-v2/openconfig.json), the IPv4 address on subinterface zero contains this group.

```json
{
  "vrrp": {
    "vrrp-group": [
      {
        "virtual-router-id": 42,
        "config": {
          "virtual-router-id": 42,
          "virtual-address": ["192.0.2.100"],
          "priority": 120
        }
      }
    ]
  }
}
```

The result is the [EOS port configuration](../fixtures/portable/vrrp-v2/eos.cfg).

```text
interface Ethernet1
 no switchport
 ip address 192.0.2.97/29
 vrrp 42 priority-level 120
 vrrp 42 ipv4 192.0.2.100
!
```

This translates one member. Give the other member its own physical address and priority. Check global routing, interface state, software support and the remote path separately. [See what happened in the two-router lab](virtual-gateways.md#two-arista-routers-and-one-client).

## Choose the version and port

Each link opens a complete synthetic input. The [source list](../fixtures/portable/vrrp-v2/sources.json) records the reference and assumptions for each one.

| Profile | Example port | What Rosetta needs |
|---|---|---|
| [IOS](../fixtures/portable/vrrp-v2/ios.cfg) | GigabitEthernet0/1 | Classic IPv4 group |
| [Standalone IOS XE](../fixtures/portable/vrrp-v2/iosxe.cfg) | GigabitEthernet1 | Classic IPv4 group without a global v3 selector |
| [Managed IOS XE](../fixtures/portable/vrrp-v2/iosxe_sdwan.cfg) | GigabitEthernet1 | IPv4 address family with explicit `vrrpv2` and confirmation of dual-version operation |
| [IOS XR](../fixtures/portable/vrrp-v2/iosxr.cfg) | GigabitEthernet0/0/0/1 | Explicit `version 2` under the IPv4 address family |
| [NX-OS](../fixtures/portable/vrrp-v2/nxos.cfg) | Ethernet1/1 | `feature vrrp`, routed port and group `no shutdown` |
| [EOS](../fixtures/portable/vrrp-v2/eos.cfg) | Ethernet1 | Routed port with default IPv4 VRRPv2 |
| [SONiC](../fixtures/portable/vrrp-v2/sonic.json) | Ethernet0 | CONFIG_DB with explicit version 2 and matching virtual prefix length. Check daemon availability on your build. |
| [VyOS](../fixtures/portable/vrrp-v2/vyos.set) | eth0 | Default v2, matching prefix and one local group name. Supply `--vrrp-group EDGE` on import. |

**Managed IOS XE needs special handling.** Cisco's [qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) describes `vrrpv2` as enabling v2 alongside v3. Rosetta records this as `vrrp-v2-compatibility` in its native model. Use `--vrrp-version 2+3` on both export from and import to that profile. With plain OpenConfig only the common group settings travel between devices. Choosing a v2 target drops v3 participation. Check every peer first. The input is the body of a managed transaction. Controller acceptance and deployment remain untested.

```bash
rosetta translate iosxe_sdwan gateway.json --openconfig --vrrp-version 2+3 \
  --rename-interface GigabitEthernet0/1=GigabitEthernet1
```

For Python, pass `vrrp_version=2` to `from_openconfig` for a v2 target. Managed XE uses `vrrp_version="2+3"` in either direction. The local VyOS name is supplied as `vrrp_group="EDGE"` on import. Retain the native model alongside the OpenConfig file for local names and version choices.

## Limits and checks

Use one static IPv4 address on an untagged physical Ethernet port in the default routing table. Give each group one distinct virtual address in that subnet. Rosetta rejects the local address, network and broadcast addresses, owner priority 255, missing activation on Nexus, disabled groups, unconfirmed versions, tracking and extra group options outside this mapping.

The [automated tests](../tests/opennv/test_openconfig_vrrp.py) compare all 64 ordered combinations, including same-platform checks, with independent target configurations. They also exercise priority and group limits, selected preemption settings and whole-second advertisement timers. The timer maps to 100 OpenConfig centiseconds per second on IOS, standalone XE, XR, EOS and SONiC. A value the target cannot preserve stops conversion. Native handling of disabled groups and managed transaction boundaries has separate tests.

These checks establish translation for this specific profile. The two-router result applies only to the Arista pair. Please contribute a small [sanitized example](../CONTRIBUTING.md), its OS release, expected version and what the router actually returned.
