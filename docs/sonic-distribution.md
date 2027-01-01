# SONiC distribution CLI examples

The offline inventory separates vendor CLI examples from upstream CONFIG_DB. For VLAN IGMP snooping, see the [Supermicro profile](sonic-supermicro.md). Dell examples cover DHCP snooping, PTP and [Power over Ethernet](sonic-dell-poe.md). The [AsterNOS profile](sonic-asternos-urpf.md) handles version-specific source validation. Two competing [VLAN stacking proposals](../fixtures/proposals/sonic/vlan-stacking/README.md) are retained as negative tests for community SONiC.

[Compare examples by distribution](../inventory/qualification.md#sonic-distribution-examples). Run `python -m tools.replay_snippets --feature OSPFv3` to check both primary and vendor examples.

## Dell Enterprise SONiC routing

[Convert OSPFv3 settings between Dell and FRR](sonic-dell-ospfv3.md). The saved examples cover router settings for named VRFs, redistribution and Ethernet controls. The virtual test uses only the default routing instance.

## AsterNOS product lines

| CLI profile | Example scope | What remains to test |
|---|---|---|
| [Enterprise v6 source guard](sonic-asternos-source-guard.md) | Dynamic ARP inspection and IPv4 and IPv6 source checks | Binding lifecycle and packet disposition on each trust boundary |
| [Enterprise v6 QinQ](sonic-asternos-qinq.md) | TPID, VLAN stacking, remarking and explicit clear operations | Wire tags in both directions and service behavior |
| [Routing and Gateway RA Guard](sonic-asternos-raguard.md) | Interface roles and VLAN policies for IPv6 router advertisements | Role precedence, membership, permitted routers and malformed advertisements |

The command families have independent schema libraries and tests. Do not infer support across AsterNOS products. The community VS lab does not exercise these CLIs.

### Virtual image limits

The [vAsterNOS Campus appliance](https://help.cloudswit.ch/portal/en/kb/articles/vasternos-campus)
requires KVM and is limited to basic CLI exploration. Asterfusion excludes
official software testing with that appliance. The [VPP KVM guide](https://docs.asternos.com/routing/getting-started-with-linux-kvm/)
specifies SSE4 and illustrates a four-core, 8 GB virtual router. Neither
image was used for the switch or routing profiles above. A community VS
database comparison provides no evidence of distribution CLI acceptance.

## DHCP snooping on Micas and Dell

Use the explicit distribution profile shown below. The model covers positive configuration fragments and one explicit exception. It cannot reconstruct the running state of a switch from an edit or verify that a physical interface carries the selected VLAN.

| Form | `micas-4.4.0` | `dell-enterprise` |
|---|---|---|
| Family | IPv4, stateful DHCPv6 or both | IPv4, stateful DHCPv6 or both |
| VLAN selection | Single ID or comma-separated list | Single ID per family |
| Trust | Physical Ethernet ports such as `Ethernet1` | The documented `Eth 1/1` example |
| Static source binding | Address, unicast MAC, enabled VLAN and interface | Outside this subset |
| MAC verification | Default omitted or explicit disable | Outside this subset |

The [Micas Enterprise SONiC 4.4.0 guide](https://www.micasnetworks.com/uploads/restricted/2024-12-25/203e6af0-6539-438d-87d7-ee1bf559e1771735116952484.pdf#page=121) documents IPv4 and [stateful DHCPv6](https://www.micasnetworks.com/uploads/restricted/2024-12-25/203e6af0-6539-438d-87d7-ee1bf559e1771735116952484.pdf#page=123) snooping in section 5.18.4. The [16 Micas examples](../fixtures/distribution/sonic-micas.json) vary interface trust, VLAN membership, client bindings and family order. The [Dell examples](../fixtures/distribution/sonic-dell.json) use their own port notation. Each stored DHCP example has an independent expected [YANG model](../opennv_rosetta/yang/opennv-sonic-dhcp-snooping.yang). The standalone parser keeps the generic SONiC inventory grade unchanged.

### Reproduce a round trip

Run these commands from the checkout with Rosetta installed. They work entirely on local files.

```sh
work_dir=$(mktemp -d)
python - "$work_dir/example.cfg" <<'PY'
import json
import sys
from pathlib import Path

rows = json.loads(Path("fixtures/distribution/sonic-micas.json").read_text())
row = next(r for r in rows if r["id"] == "sonic-micas-dhcp-dual-shared-trust")
Path(sys.argv[1]).write_text(row["native"] + "\n")
PY
rosetta parse-sonic-dhcp-snooping "$work_dir/example.cfg" micas-4.4.0 > "$work_dir/model.json"
rosetta translate-sonic-dhcp-snooping "$work_dir/model.json" micas-4.4.0 > "$work_dir/rendered.cfg"
rosetta parse-sonic-dhcp-snooping "$work_dir/rendered.cfg" micas-4.4.0 > "$work_dir/reparsed.json"
cmp "$work_dir/model.json" "$work_dir/reparsed.json"
```

### Field checks

1. Confirm the image, interface names, existing VLAN membership, server path and rollback configuration in an isolated topology. Check the distribution's control-plane requirements. A partial example with no trusted port can block replies from the server.
2. Confirm the global and per-VLAN settings for each family. Verify trust only on approved server paths. MAC verification is enabled by default in the Micas guide. The explicit disable samples illustrate an exception that weakens protection and needs review.
3. Compare the binding table against a known client and the stored static tuple. Check lease renewal, expiry, an untrusted server response and the unaffected VLAN. Check persistence and recovery after restoring the starting configuration.

No distribution image or ASIC has qualified these examples. The [upstream work item](https://github.com/sonic-net/SONiC/issues/2446) alone cannot establish an upstream configuration table.

## Dell Enterprise SONiC

The fixture file [sonic-dell.json](../fixtures/distribution/sonic-dell.json) stores commands documented for Dell Enterprise SONiC. Its `native` strings are distribution CLI snippets. They are not upstream SONiC CONFIG_DB objects and are not inputs to the community CONFIG_DB parser or renderer.

### DHCP snooping

The IPv4 and IPv6 examples enable snooping globally, enable it on synthetic VLAN 100, and mark synthetic physical port Eth1/1 as trusted. Treat that port as the server-facing port. Client-facing ports remain untrusted by default. The VLAN must exist before the per-VLAN command can take effect.

Dell's [DHCP snooping article](https://www.dell.com/support/kbdoc/en-us/000218723/dell-networking-sonic-dynamic-host-configuration-protocol-dhcp-snooping) demonstrates the configuration on Dell SONiC 4.1 and lists the applicable S-Series PowerSwitch models. It says releases earlier than 4.2.0 require a separate DHCP Layer 2 CoPP change. From 4.2.0 onward that change is not required. An older release that retains this special CoPP policy after upgrade may affect DHCP relay on VLANs without snooping, so check the release-specific instructions before applying it.

The IPv6 case is for stateful DHCPv6 service. The article says DHCPv6 snooping works only with a stateful server. The cases do not add static bindings, alter MAC verification, or model DHCP relay.

Verify with `show ip dhcp snooping` or `show ipv6 dhcp snooping`. Validate dynamic bindings in a controlled lab with a known client and server.

### PTP

The L2 PTP case configures a boundary clock with the default IEEE 1588 profile and L2 multicast on two synthetic physical Ethernet ports. Dell's [Enterprise SONiC PTP guide](https://infohub.delltechnologies.com/en-us/l/enterprise-sonic-distribution-by-dell-technologies-networking-use-case-guidebook/precision-time-protocol-ptp-3/2/) describes a single PTP clock, physical-port-only operation, a maximum of 40 PTP ports, and transport restrictions. Dell's [Enterprise SONiC 4.5.0 PTP overview](https://www.dell.com/en-us/infohub/articles/achieve-synchronization-with-dell-enterprise-sonic-precision-time-protocol-ptp) identifies that release as introducing PTPv2.

The platform list in the [Dell Enterprise SONiC user manual](https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/resources/EN_NET_Manual_EMS1G48-S_Rev1_2512_30887.pdf#page=128) names S5232F-ON, S5248F-ON, S5296F-ON, and Z9432F-ON for PTP. Confirm the exact Enterprise SONiC build and hardware SKU. The fixture addresses PTP only. It does not demonstrate SyncE configuration or timing behavior.

Use `show ptp` and `show ptp clock` for read-only inspection. Actual synchronization requires supported hardware, timestamping, a compatible external grandmaster, and a peer on the physical ports. The manual documents no nondefault VRF support and no two-step transmit mode. Its transport matrix also limits profiles and transports. Confirm the selected profile and transport combination against the target release.

The [IPv4 multicast example](https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/resources/EN_NET_Manual_EMS1G48-S_Rev1_2512_30887.pdf#page=136) uses a routed source port. The fixture sets a documentation address and leaves interface mode before selecting the source. A routed port with an address may select its own source IP. Verify the effective source, active grandmaster, multicast reachability and timestamp accuracy on the intended hardware. Neither example establishes SyncE support.

### Dell test boundary

Use the distribution-specific commands below with one of the two PTP examples. The parser requires a complete boundary-clock fragment with the default profile and 2 to 40 distinct physical ports. Two is the minimum for these examples. The [port limits](https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/resources/EN_NET_Manual_EMS1G48-S_Rev1_2512_30887.pdf#page=127) also restrict dynamic and slave roles to eight. This model does not select roles, so check the effective role count separately. The IPv4 multicast case includes its source address and port selection. Confirm routed port configuration, grandmaster election, clock role, path delay, offset stability and failover with the target hardware. These cases leave SyncE unverified.

~~~sh
rosetta parse-dell-ptp ptp.cfg > ptp.json
rosetta translate-dell-ptp ptp.json > rendered.cfg
~~~

The tests compare both [PTP model](../opennv_rosetta/yang/opennv-sonic-dell-ptp.yang) outputs with the stored expectations and reparse the rendered text. They reject these CLI fragments as community CONFIG_DB. No Dell switch or virtual appliance was used for these checks.
