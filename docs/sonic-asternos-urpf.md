# AsterNOS distribution uRPF CLI

This page records vendor-specific AsterNOS CLI examples. It is separate from community SONiC CONFIG_DB and does not establish support for Dell Enterprise SONiC, Supermicro Enterprise Advanced SONiC, or another distribution.

## Documented commands

The official [AsterNOS Enterprise v6 uRPF command reference](https://docs.asternos.com/enterprise/v6/command-line-reference/ethernet-switching/urpf-configuration/) documents `ip urpf {strict|loose}` in interface configuration and `show interface urpf` for verification. Its example is:

```text
interface ethernet 1
 ip urpf strict
```

Strict checks that a route back exists and that the return interface matches ingress. Loose checks that a route back exists. The vendor warns that uRPF is effective only on the ingress interface, that configured ECMP makes it ineffective, and that strict mode can interfere with direct pings and OSPF/BGP neighbor setup.

The v6 CLI reference does not document a `no ip urpf` form. The separate [AsterNOS Enterprise v5 command reference](https://docs.asternos.com/enterprise/v5/command-line-reference/security-configuration/urpf-configuration/) documents both `ip urpf {strict|loose}` and `no ip urpf`, and lists interface, LAG, and VLANIF contexts. The local profile only models the explicitly exemplified Ethernet interface command, so it does not infer other interface spellings.

The vendor's [AsterNOS-VPP V6.1R0102P02 release note](https://cloudswit.ch/sonic-software-updates/asternos-vpp-v61-r0102p02/) identifies images for ET2508-4S4M8, ET3608-2P2S, ET3616-4P4S and x86 VM, and lists uRPF with a leading asterisk. The release note does not itself tie the documented command or behavior to every listed target. Confirm the exact software build, SKU, and ASIC before deployment.

## Local fixture and validator

The [distribution fixture](../fixtures/distribution/sonic-asternos.json) contains strict and loose v6 examples plus a v5-only removal example. The dedicated [`sonic_asternos_urpf` module](../opennv_rosetta/sonic_asternos_urpf.py) validates and renders this closed local representation. It does not integrate with the community SONiC parser or issue device commands.

The explicit offline CLI uses a version profile after the input path:

```sh
rosetta parse-asternos-urpf interface.cfg asternos-enterprise-v6 > model.json
rosetta translate-asternos-urpf model.json asternos-enterprise-v6 > candidate.cfg
```

For the v5 removal form, use `asternos-enterprise-v5` with both commands. Translation rejects a JSON model whose embedded profile does not match the selected CLI profile.

The dedicated [AsterNOS uRPF YANG module](../opennv_rosetta/yang/opennv-sonic-asternos-urpf.yang) has its own namespace and models only these offline examples. It is not added to the shared SONiC module set or advertised as an upstream SONiC model. Its `disabled` enum is valid only with the v5 profile.

Run its offline checks with:

```sh
.venv/bin/python -m pytest -q tests/opennv/test_sonic_asternos_urpf.py
```

The focused test validates fixture instances against the dedicated module with Yangson and runs `pyang` when available.

## Manual validation

For the intended target, confirm the CLI release supports the command, check `show interface urpf`, and test ingress packets with matching, asymmetric, and missing return routes. Review direct-to-router protocols and the vendor's ECMP limitation. This repository has no AsterNOS device readback or traffic qualification.
