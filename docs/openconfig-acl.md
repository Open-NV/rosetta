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

The portable subset requires an explicit sequence from 1 through 65535 on every rule, in increasing order. Each list ends with an explicit permit or deny covering its entire family. It supports all-IP, TCP, UDP and selected ICMPv6 rules with host, aligned contiguous subnet or any-address matches. TCP and UDP can match either or both ports by exact number or inclusive range. The bundled [ACL model](../ntc_rosetta/yang/openconfig/release/models/acl/openconfig-acl.yang) uses identity-aware checks. OpenNV also corrected the [port range pattern](../ntc_rosetta/yang/openconfig/release/models/acl/openconfig-packet-match-types.yang) so valid endpoints such as 60006 survive validation.

Use the native model for options such as logging, remarks, TCP flags, noncontiguous wildcards and IPv4 ICMP types. Rosetta rejects an OpenConfig conversion that would lose these options. It also refuses to substitute a drop for a reject action. Packet fragmentation, IPv6 extension headers, control traffic and counters need separate tests on the target release.

## Can I move IPv6 control messages?

Rosetta preserves selected ICMPv6 message types in a named IPv6 list. For example, the [standalone IOS XE configuration](../fixtures/devices/acl/icmpv6/iosxe.cfg) permits a port unreachable message but drops an address unreachable message. Both have type 1. Code 4 identifies the one to allow.

| Rule | IOS XE selector | [OpenConfig type](../fixtures/devices/acl/icmpv6/openconfig.json) | [EOS selector](../fixtures/devices/acl/icmpv6/eos.cfg) |
|---|---|---|---|
| 30 | `2 0` | `PACKET_TOO_BIG` with `PACKET_TOO_BIG_NO_CODE` | `2 0` |
| 40 | `nd-ns` | `NEIGHBOR_SOLICITATION` | `135` |
| 50 | `nd-na` | `NEIGHBOR_ADVERTISEMENT` | `136` |
| 60 | `1 4` | `DESTINATION_UNREACHABLE` with `DST_UNREACHABLE_PORT` | `1 4` |
| 70 | `echo-request` | `ECHO_REQUEST` | `128` |

```sh
rosetta parse iosxe fixtures/devices/acl/icmpv6/iosxe.cfg --openconfig > ipv6.json
rosetta translate eos ipv6.json --openconfig --rename-interface GigabitEthernet1=Ethernet1 > eos.cfg
rosetta check-acl eos eos.cfg --interface Ethernet1 --flows fixtures/devices/acl/icmpv6/flows.json
```

For ICMPv6 packets, supply `"protocol": "icmpv6"` and both `icmp-type` and `icmp-code` as integers from 0 to 255 in place of the two ports. An **omitted rule code** matches any packet code. An **explicit zero** matches only zero. The [nine examples](../fixtures/devices/acl/icmpv6/flows.json) include an intentionally unexpected code to test this distinction.

The [offline tests](../tests/opennv/test_openconfig_icmp_paths.py) cover bound lists on IOS, standalone IOS XE, IOS XR, NX-OS, EOS and SONiC. VyOS rolling 2026.12.24-0014 committed [all 23 commands](../lab/vyos/icmp_review/candidate.set). [Both configuration reads](../fixtures/captures/vyos/icmp-review/observations.json) preserved codes zero and four. The list remained unattached, so this trial establishes configuration behavior only. Rosetta outputs a numeric type and a separate numeric code when present. It refuses to discard an interface attachment. [Cisco’s managed command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-acl-commands.html) shows a general IPv6 permit rule. The managed profile still needs confirmation of the ICMPv6 selectors in Manager and on a matching edge. Check [Nexus platform rules](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) before relying on any implicit neighbor handling.

[VyOS documents](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) that a type name overrides both numeric selectors. Rosetta accepts [recognized names](https://netfilter.org/projects/nftables/manpage.html) such as `nd-neighbor-solicit` alone. It rejects a name combined with a code, or a code without a numeric type. Use the following to check the unbound VyOS example.

```sh
rosetta check-acl vyos lab/vyos/icmp_review/candidate.set --flows fixtures/devices/acl/icmpv6/flows.json
```

The portable model matches IPv6 protocol 58 and the [OpenConfig ICMPv6 configuration leaves](https://github.com/openconfig/public/blob/966c94ea195b33f7d597e438cd667bf1e98fe15c/release/models/acl/openconfig-packet-match.yang#L668-L741). The bundled model includes a backport of those leaves and the [OpenConfig type identities](../ntc_rosetta/yang/openconfig/release/models/acl/openconfig-icmpv6-types.yang). Rosetta maps [IANA types](https://www.iana.org/assignments/icmpv6-parameters/icmpv6-parameters.xhtml) 1–4, 128–137 and 143. It accepts codes 0–8 for type 1, 0 for type 2, 0–1 for type 3, 0–10 for type 4 and 0 for types 128–137. Type 143 supports only an omitted code. Other combinations stop conversion.

## Would the policy allow this connection?

Run this check after changing a rule or translating a configuration. It reads local files, needs no Docker or network access and sends no traffic.

```sh
rosetta check-acl eos fixtures/devices/acl/eos.cfg --interface Ethernet1 --flows fixtures/devices/acl/flows.json
```

The [18 traffic examples](../fixtures/devices/acl/flows.json) cover both address families. Rosetta reports the first matching rule number and its decision for each row. Row 1 expects UDP 5299 to hit deny rule 90. Row 2 changes the destination port to 5300 and expects permit rule 20.

To check your own policy, start with a **sanitized configuration fragment** and a JSON array like this one.

```json
[
  {
    "acl": "WEB4",
    "direction": "ingress",
    "protocol": "udp",
    "source": "192.0.2.53",
    "source-port": 41005,
    "destination": "198.51.100.10",
    "destination-port": 5300,
    "expected": "permit"
  }
]
```

Choose `ingress` or `egress` and `permit` or `deny`. Use addresses in the same family. For `tcp` or `udp`, specify numeric ports from 1 through 65535. For `icmpv6`, use the [message fields above](#can-i-move-ipv6-control-messages). With `--interface`, the named list must also be attached to that port in that direction. Omit the option to evaluate the named definitions alone on any of the eight profiles, including VyOS. The result then has `binding_checked: false`.

Exit code 0 means all predictions match your expectations. Code 1 identifies a difference and code 2 means Rosetta could not validate the inputs or the requested attachment. The report omits addresses and rule text. It always returns `forwarding_verified: false`. A router can still have missing routes, an inactive policy or another filter in the path.

### Try changing rule order

The following two examples contain the same exceptions. Only their positions change. The first command should exit with code 1 because four expectations change. The second should exit with code 0.

```sh
rosetta check-acl ios fixtures/devices/acl/ordering/ios-early.cfg --interface GigabitEthernet0/1 --flows fixtures/devices/acl/flows.json
rosetta check-acl ios fixtures/devices/acl/ordering/ios-late.cfg --interface GigabitEthernet0/1 --flows fixtures/devices/acl/flows.json
```

| Test | [Denies first](../fixtures/devices/acl/ordering/ios-early.cfg) | [Permits first](../fixtures/devices/acl/ordering/ios-late.cfg) |
|---|---|---|
| TCP 443 from the test host to the server | Blocked by rule 5 | Allowed by rule 10 |
| UDP 5300 from the same host to the server | Blocked by rule 15 | Allowed by rule 20 |
| UDP 5305 and 5310 | Allowed by rule 20 | Allowed by rule 20 |
| UDP 5299 and 5311 | Blocked by rule 90 | Blocked by rule 90 |

The results apply to both IPv4 and IPv6. The [Arista ACL guide](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) describes inserting and removing rules by sequence number.

## Does the egress filter apply to the switch itself?

**On cEOSarm-lab 4.35.8M, a neighbor request left Ethernet1 even when rule 40 explicitly denied that message.** The switch sent the request to find a new destination on the local link. The same port blocked all 45 routed packets that the list denied. The offline checker predicts a match against the written rules. It cannot determine whether a switch applies those rules to its own messages.

The [saved trial](../fixtures/captures/eos/link/acl-icmp/observations.json) used a new IPv6 address at every step. The receiver watched for a [neighbor solicitation](https://www.rfc-editor.org/rfc/rfc4861#section-7.2.2) for that address, then checked delivery of three permitted UDP packets. All seven addresses were separate from the destinations used for warm-up.

| Policy on Ethernet1 | Routed packets received out of 24 | Requests seen for the new address | UDP packets received at that address |
|---|---:|---:|---:|
| No ACL | 24 | 1 | 3 |
| Drop unmatched traffic | 15 | 1 | 3 |
| Add explicit neighbor permits | 15 | 1 | 3 |
| Remove the permits | 15 | 1 | 3 |
| Explicitly deny neighbor messages | 15 | 1 | 3 |
| Restore the permits | 15 | 1 | 3 |
| Detach the ACL | 24 | 1 | 3 |

Across **168 routed packets**, 123 arrived and 45 were blocked as expected. The receiver distinguished ICMPv6 port unreachable from address unreachable, echo requests from replies and permitted UDP port 5300 from denied port 5299. It also received Packet Too Big with code zero. The receiver reported no duplicates or capture drops. The neighbor requests are separate from the 168 transit packets. This test did not isolate outgoing neighbor advertisements, determine why the solicitation passed, test previously cached entries expiring or check a physical switch.

The [regression test](../tests/opennv/test_eos_icmp_traffic.py) checks the saved configuration at each step against the translation and replays all transit decisions. Run it offline with `python -m pytest -q tests/opennv/test_eos_icmp_traffic.py`.

## What crossed the virtual Ethernet links?

A disposable [cEOS 4.35.8M switch](../fixtures/captures/eos/link/acl-traffic/observations.json) received the IOS examples translated through OpenConfig. Two isolated Ethernet peers sent three copies of each of ten packet types per address family at each step. The test also sent traffic in the reverse direction, where the rules should have no effect.

| Arista test step | Packets sent | Arrived at the other end |
|---|---:|---:|
| Before applying the lists | 60 | 60 |
| Apply both filters | 60 | 30 |
| Remove both bindings | 60 | 60 |
| Reapply both bindings | 60 | 30 |
| Insert the four exceptions before the permits | 60 | 18 |
| Move them below the permits | 60 | 30 |
| Remove just the exceptions | 60 | 30 |

**All 420 outcomes matched the expected decisions.** Moving the four denies let 12 packets through. The named ACLs and both attachments were still present. Three attempts per example check delivery of individual TCP or UDP packets. The test does not establish a full TCP session or exercise physical switch hardware.

The receiver checks both Ethernet addresses, IP addresses, ports, checksums, one routing hop and a unique payload. It excludes discovery and warm-up packets. Address resolution was prepared before filtering. Test neighbor discovery separately before applying an IPv6 deny-all rule. See [Cisco's IPv6 ACL guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_ip6-acls-xe.html).

Replay the recorded counts from the repository root. A replay reads saved observations and never starts a guest.

```sh
python -m lab.acl_delivery eos fixtures/captures/eos/link/acl-traffic/observations.json
```

### Standalone IOS XE

The [Catalyst 8000V observation](../fixtures/captures/iosxe/c8000v-acl-portable/projection.txt) covers IOS XE 17.18.05. Rosetta translated the Arista example through OpenConfig, mapping Ethernet1 to GigabitEthernet1. The [fixed test plan](../lab/c8000v/acl-portable.psv) adds two connected networks and static neighbors. A [test](../tests/opennv/test_c8000v_acl_portable_translation.py) compares every translated command with the plan.

**All 240 packets behaved as expected. One configuration read was incomplete.** The receiver saw 60 packets before attachment, 30 with the filters applied, 60 after removal and 30 after reapplication. The first read after attachment omitted the IPv6 port binding and rules 20 and 90. The next read contained all three, as did both reads after reapplication. We cannot tell why those lines were missing. The original observation keeps the omission.

The replay below reports zero packet differences and exits with code 2. It lists the missing lines separately. In the raw record, `read|…|ok` means that the console reader reached the end of the command output. The replay checks completeness independently.

```sh
python -m lab.acl_delivery iosxe fixtures/captures/iosxe/c8000v-acl-portable/projection.txt
```

## Check what the switch actually installed

In the [SONiC VS trial](../fixtures/captures/sonic/acl-portable/trial.json), the database returned all six rules with both priority assignments. For priorities 65526, 65516 and 65446, the two tables showed Active but **all six rules showed Inactive**. The simulated switch had no entries for them. With priorities 3, 2 and 1, all six became Active. The switch created six entries and counters, then repeated the result after removal and reinstallation. This test identifies two outcomes on one image. It does not establish a universal priority limit.

Rosetta assigns descending priorities by rule position. The original sequence stays in the rule key, for example `WEB4|RULE_10`. Only that naming and priority convention is reversible in this mapping. When inserting a rule, review the entire table because existing priorities can change.

```sh
rosetta check-sonic-acl fixtures/devices/acl/sonic.json --status fixtures/captures/sonic/acl-portable/trial.json
```

For your own offline check, supply the desired SONiC configuration and an observation containing `config_readback` and `state_db`, as shown under `observation` in the trial. Include the complete ACL_TABLE and ACL_RULE slice and matching table and rule status rows from the same switch and time. Compare the same scope in both files. The check reports counts of missing, changed, extra or inactive rows without printing names or rules. Exit code 0 means the rows match and report Active. Differences return 1 and unreadable or invalid input returns 2. The report always leaves `forwarding_verified` false.

### Were ICMPv6 codes programmed exactly?

[SONiC VS](../fixtures/captures/sonic/acl-icmp/trial.json) read back all seven rules and reported them active. Its simulated hardware recorded code 0 for Packet Too Big, code 4 for port unreachable and no code match for neighbor solicitation. Removing and reinstalling the rules gave the same result.

```sh
rosetta check-sonic-acl fixtures/devices/acl/icmpv6/sonic.json --status fixtures/captures/sonic/acl-icmp/trial.json
```

When the observation includes `header_matches`, Rosetta checks the next header, ICMPv6 type and code under each rule priority. The check expects one built-in L3V6 table and the exact-byte masks used by this build. A missing code, an extra code or a changed mask fails the check even when every rule reports active. Without this optional section, Rosetta compares only configuration and status. Both forms leave `forwarding_verified` false.

### Does an active SONiC rule block a packet?

**The [SONiC VS packet trial](../fixtures/captures/sonic/acl-portable/traffic/trial.json) delivered all 240 packets, including all 60 that the rules should have stopped.** The six rules reported Active and the virtual switch showed six programmed entries. Removing and reinstalling them produced the same outcome. The two peers and both switch CPU ports saw all the expected packet copies.

This was the software forwarding path in SONiC VS build `master.1318746-cbd805516`. The [SONiC testing guide](https://github.com/sonic-net/SONiC/wiki/Testing-Guide) describes virtual testing for control-plane behavior. Check enforcement on a physical switch with the intended forwarding chip, software release, table types and port directions.

The following replay should exit with code 1 and list 20 differences. Each difference covers three attempts on the same flow. Code 2 signals invalid or incomplete observations.

```sh
python -m lab.acl_delivery sonic fixtures/captures/sonic/acl-portable/traffic/trial.json
```

## Repeat the live trials

Use only disposable labs with authorized local images. The launchers isolate both ends of the links and remove the guests on exit. Give each run a fresh private cache directory. Use the [Arista](../lab/eos/README.md), [Cisco](../lab/c8000v/README.md) and [SONiC](../lab/sonic/acl_portable/traffic.py) lab prerequisites. Run each block separately so you can inspect any differences before proceeding.

```sh
cache=$(mktemp -d)
python -m lab.sonic.acl_portable.icmp "$cache/sonic-icmp"
ROSETTA_CACHE_DIR="$cache/icmp" bash lab/eos/run.sh acl-icmp
ROSETTA_CACHE_DIR="$cache/eos" bash lab/eos/run.sh acl-traffic
python -m lab.acl_delivery eos "$cache/eos/captures/acl-traffic/observations.json"
```

```sh
cache=$(mktemp -d)
bash lab/c8000v/run.sh build
ROSETTA_CACHE_DIR="$cache/iosxe" bash lab/c8000v/run.sh acl-portable
python -m lab.acl_delivery iosxe "$cache/iosxe/captures/c8000v-acl-portable.psv"
```

```sh
cache=$(mktemp -d)
python -m lab.sonic.acl_portable.traffic "$cache/sonic"
python -m lab.acl_delivery sonic "$cache/sonic/trial.json"
```

The [packet generator](../lab/c8000v/acl_portable_peer.py) fixes the packet order for each address family. IPv4 comes first, then IPv6. Each group tests UDP 5299, 5300, 5305, 5310 and 5311, TCP 443 and 444, UDP from the wrong source, TCP to the wrong destination and an unfiltered UDP return path. Each count is the number of distinct copies received out of three. Only the selected configuration, aggregate counts and lab metadata belong in public fixtures.

## Other lab results and remaining tests

- [Arista cEOS](../fixtures/captures/eos/link/acl.json) saved both directions and all six rules. It displayed 30 of 33 tested service numbers as names. Rosetta resolves those names only for the observed transport protocol on EOS. The raw readback includes the separately configured switchport mode. Keep that full readback in the native model.
- [VyOS rolling](../fixtures/captures/vyos/acl-review/observations.json) committed the IPv4 commands, then the IPv6 commands. Both final reads mapped back to the original OpenConfig rules. A named firewall ruleset needs an explicit policy attachment before it can filter packets.
- [NX-OS port ACLs](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-105x/m-configuring-ip-acls.html) use `ip port access-group NAME in` or `ipv6 port traffic-filter NAME in`. The [native examples](../fixtures/research/nxos.json) cover switched Ethernet and port channels. Rosetta keeps the Layer 2 scope, rejects an outbound port filter and requires review before changing an existing attachment. Verify hardware support and resource use.
- The [Arista ACL guide](https://www.arista.com/en/um-eos/eos-acls-and-route-maps), [SONiC design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) and [VyOS firewall documentation](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) provide the platform context.

[Contribute sanitized results](../CONTRIBUTING.md) with the release, hardware, port mode and observed action. Useful additions include checks after neighbor entries expire, drop counters, managed edge previews and physical forwarding on Nexus ports. Keep credentials, raw production captures and licensed images private.
