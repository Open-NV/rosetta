# Move IP access lists between network operating systems

Rosetta can translate named IPv4 and IPv6 filters through OpenConfig. Start with a copy of the configuration. **The example drops unmatched traffic, including IPv6 control traffic.** Use it on isolated ports only. Before considering a real deployment, check neighbor discovery, routing protocols, return traffic and access to the device.

## Try the example offline

The [IOS input](../fixtures/devices/acl/ios.cfg) filters IPv4 traffic entering a port and IPv6 traffic leaving it. Both lists allow HTTPS from a subnet to one host and UDP from one host to destination ports 5300 through 5310. The last rule drops everything else in that address family.

```sh
rosetta parse ios fixtures/devices/acl/ios.cfg --openconfig > filters.json
rosetta translate eos filters.json --openconfig --rename-interface GigabitEthernet0/1=Ethernet1
rosetta translate sonic filters.json --openconfig --rename-interface GigabitEthernet0/1=Ethernet0
```

Compare the [OpenConfig JSON](../fixtures/devices/acl/openconfig.json), [EOS commands](../fixtures/devices/acl/eos.cfg) and [SONiC database entries](../fixtures/devices/acl/sonic.json). The first rule changes as follows.

| IOS | OpenConfig | EOS | SONiC |
|---|---|---|---|
| `10 permit tcp` | Sequence 10, action `ACCEPT`, protocol 6 | `10 permit tcp` | `WEB4\|RULE_10`, priority 3, action `FORWARD` |
| `192.0.2.0 0.0.0.255` | Source `192.0.2.0/24` | `192.0.2.0/24` | `SRC_IP` set to that prefix |
| `host 198.51.100.10 eq 443` | Destination `198.51.100.10/32`, port 443 | EOS displayed `eq https` | `DST_IP` set to the host prefix and `L4_DST_PORT` to 443 |

## Which settings can move?

| Source or destination | Named lists | Ethernet ingress and egress |
|---|---|---|
| [Cisco IOS](../fixtures/devices/acl/ios.cfg) | Yes | Yes |
| [Standalone IOS XE](../fixtures/devices/acl/iosxe.cfg) | Yes | Yes |
| [Managed IOS XE](../fixtures/devices/acl/iosxe_sdwan.cfg) | Device CLI | Confirm in the [qualified command guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) and Manager preview. This does not translate centralized policy. |
| [IOS XR](../fixtures/devices/acl/iosxr.cfg) | Yes | `ingress` and `egress` |
| [NX-OS](../fixtures/devices/acl/nxos.cfg) | Yes | Routed bindings only. Layer 2 port ACLs stay native. |
| [Arista EOS](../fixtures/devices/acl/eos.cfg) | Yes | The lab separately prepared a routed port with `no switchport`. Confirm the existing port mode. |
| [SONiC](../fixtures/devices/acl/sonic.json) | Built-in L3 and L3V6 tables with bindings | One stage per list, with declared Ethernet ports |
| [VyOS](../fixtures/devices/acl/vyos.cfg) | Unattached named firewall rulesets | Rosetta refuses to invent an interface hook or discard an existing binding. |

The [offline matrix](../tests/opennv/test_openconfig_acl_paths.py) covers 49 source and target combinations for the bound example and 49 for the unbound example, including same-system conversions. These two groups overlap. For VyOS, start with [definitions without any bindings](../fixtures/devices/acl/ios-definitions.cfg).

```sh
rosetta parse ios fixtures/devices/acl/ios-definitions.cfg --openconfig > definitions.json
rosetta translate vyos definitions.json --openconfig
```

The portable subset requires an explicit sequence from 1 through 65535 on every rule, in increasing order. Each list ends with an explicit permit or deny covering its entire family. It supports all-IP, TCP and UDP rules with host, aligned contiguous subnet or any-address matches. TCP and UDP can match either or both ports by exact number or inclusive range. The bundled [ACL model](../ntc_rosetta/yang/openconfig/release/models/acl/openconfig-acl.yang) uses identity-aware checks. OpenNV also corrected the [port range pattern](../ntc_rosetta/yang/openconfig/release/models/acl/openconfig-packet-match-types.yang) so valid endpoints such as 60006 survive validation.

Use the native model for options such as logging, remarks, TCP flags, noncontiguous wildcards and ICMP types. Rosetta rejects an OpenConfig conversion that would lose these options. It also refuses to substitute a drop for a reject action. Packet fragmentation, IPv6 extension headers, control traffic and counters need separate tests on the target release.

## Check what the switch actually installed

In the [SONiC VS trial](../fixtures/captures/sonic/acl-portable/trial.json), the database returned all six rules with both priority assignments. For priorities 65526, 65516 and 65446, the two tables showed Active but **all six rules showed Inactive**. The simulated switch had no entries for them. With priorities 3, 2 and 1, all six became Active. The switch created six entries and counters, then repeated the result after removal and reinstallation. This test identifies two outcomes on one image. It does not establish a universal priority limit.

Rosetta assigns descending priorities by rule position. The original sequence stays in the rule key, for example `WEB4|RULE_10`. Only that naming and priority convention is reversible in this mapping. When inserting a rule, review the entire table because existing priorities can change.

```sh
rosetta check-sonic-acl fixtures/devices/acl/sonic.json --status fixtures/captures/sonic/acl-portable/trial.json
```

For your own offline check, supply the desired SONiC configuration and an observation containing `config_readback` and `state_db`, as shown under `observation` in the trial. Include the complete ACL_TABLE and ACL_RULE slice and matching table and rule status rows from the same switch and time. Compare the same scope in both files. The check reports counts of missing, changed, extra or inactive rows without printing names or rules. Exit code 0 means the rows match and report Active. Differences return 1 and unreadable or invalid input returns 2. The report always leaves `forwarding_verified` false.

## Other lab results and remaining tests

- [Arista cEOS](../fixtures/captures/eos/link/acl.json) saved both directions and all six rules. It displayed 30 of 33 tested service numbers as names. Rosetta resolves those names only for the observed transport protocol on EOS. The raw readback includes the separately configured switchport mode. Keep that full readback in the native model.
- [VyOS rolling](../fixtures/captures/vyos/acl-review/observations.json) committed the IPv4 commands, then the IPv6 commands. Both final reads mapped back to the original OpenConfig rules. A named firewall ruleset needs an explicit policy attachment before it can filter packets.
- [NX-OS port ACLs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) use `ip port access-group NAME in` or `ipv6 port traffic-filter NAME in`. The [native examples](../fixtures/research/nxos.json) cover switched Ethernet and port channels. Rosetta keeps the Layer 2 scope, rejects an outbound port filter and requires review before changing an existing attachment. Verify hardware support and resource use.
- The [Arista ACL guide](https://www.arista.com/en/um-eos/eos-acls-and-route-maps), [SONiC design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) and [VyOS firewall documentation](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) provide the platform context.

For an isolated packet test, try allowed and denied sources, both directions, TCP 443 and 444, and UDP 5299, 5300, 5310 and 5311. Verify counters and captures before attachment, during enforcement and after removal. [Contribute sanitized results](../CONTRIBUTING.md) with the release, hardware, port mode and observed action. Keep credentials, raw production captures and licensed images private.
