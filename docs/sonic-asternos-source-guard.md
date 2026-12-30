# AsterNOS v6 DAI and IP source guard

This offline adapter records commands from AsterNOS Enterprise v6 documentation. It is a distribution-specific CLI model. It does not describe community SONiC CONFIG_DB or establish support for a particular AsterNOS image or switch SKU.

## Documented configuration

The AsterNOS v6 [ARP Detection command reference](https://docs.asternos.com/enterprise/v6/command-line-reference/security-configuration/arp-detection-configuration/) documents DAI as `arp anti-attack-check enable` in VLAN or interface view. In VLAN view, `arp anti-attack-check trust interface ethernet <id>` marks a trusted port. Interface view also documents `arp anti-attack-check trusted`. Enabling and trusting are mutually exclusive on the same interface. Trusted traffic bypasses inspection. The readback command is `show anti-attack-check config`.

The v6 [IPSG command reference](https://docs.asternos.com/enterprise/v6/command-line-reference/security-configuration/ipsg-configuration/) documents `ipv4-source-check enable` and `ipv6-source-check enable` in VLAN and interface contexts. It documents interface trust modes `ipv4-source-check trusted` and `ipv6-source-check trusted`, and VLAN trust-port forms `ipv4-source-check trust interface ethernet <id>` and `ipv6-source-check trust interface ethernet <id>`. The readbacks are `show ipv4-source-check config` and `show ipv6-source-check config`.

This model records configured settings. It rejects the documented `no` commands for removing them. Confirm effective trust and any removals in a separate device readback.

The vendor says DAI/IPSG validate packet source address/MAC against snooping and user-bind entries and discard unmatched traffic. This adapter does not configure DHCP or ND snooping, static user bindings, or validate forwarding behavior. Trust bypasses inspection and requires target-specific review.

## Offline examples

The [distribution fixture](../fixtures/distribution/sonic-asternos-source-guard.json) includes distinct VLAN and interface command examples. The adapter accepts a deliberately closed grammar, and renders canonical command blocks.

```text
vlan 100
 arp anti-attack-check enable
 ipv4-source-check enable
 arp anti-attack-check trust interface ethernet 2
 ipv4-source-check trust interface ethernet 3
```

The v6 guide leaves the exact image release and switch SKU unspecified. The separate [AsterNOS v5.2R014 campus release note](https://cloudswit.ch/sonic-software-updates/asternos-v52r014/) lists DAI and IPSGv4/v6 VLAN activation and trusted-interface support, but does not prove these v6 command spellings apply to that v5 release.

## Offline replay

Save the example as `switch.cfg` and run these commands with Rosetta installed.

```sh
rosetta parse-asternos-source-guard switch.cfg > switch.json
rosetta translate-asternos-source-guard switch.json > rendered.cfg
```
