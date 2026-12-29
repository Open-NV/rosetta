# IOS XE UTD threat inspection policy

This offline projection keeps autonomous IOS XE UTD settings separate from
IOS XE Catalyst SD-WAN unified-policy definitions and bindings. The command
trees use distinct data profiles so a managed profile name cannot be treated
as an autonomous Snort posture.

## Autonomous IOS XE

The projection consumes this configuration hierarchy:

```text
utd engine standard
 threat-inspection
  threat protection
  policy security
```

Within `threat-inspection`, the `threat` and `policy` commands are siblings.
Cisco documents `threat detection` and `threat protection`, and policy values
`balanced`, `connectivity`, and `security`. Rosetta records both fields
explicitly and accepts those documented values. The existing IPS candidate
uses `protection` with the `security` policy. Cisco documents `security` as a
policy posture; its manual still calls out that the default is `balanced`.
[Cisco's IOS XE 17 Snort IPS guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_utd/configuration/xe-17/sec-data-utd-xe-17-book.pdf#page=52)
shows this hierarchy and states that `protection` configures IPS while
`detection` configures IDS. The cited PDF page 44 documents the same hierarchy
and all three policy values.

This subset stops at threat-inspection mode and policy. It does not model
logging, allowed lists, signature-update schedule or server settings, custom
signatures, engine failure behavior, the global `utd all-interfaces` / `engine
standard` attachment, interface `utd enable`, virtual-service installation,
or activation. A typed candidate therefore does not assert that an engine is
installed, running, or inspecting any traffic.

## IOS XE Catalyst SD-WAN unified policy

The managed projection consumes the global
`utd engine standard unified-policy` context. It models two related objects:

- A root-level `threat-inspection profile NAME` declares a managed inspection
  profile. The current subset accepts either the name alone, or the two child
  commands `threat protection` and `policy security` together.
- A named `policy NAME` may bind a profile with the child command
  `threat-inspection profile PROFILE`.

For example, the declaration and its separate policy binding look like this:

```text
utd engine standard unified-policy
 threat-inspection profile IPS-SECURITY
  threat protection
  policy security
 policy BRANCH-SECURITY
  threat-inspection profile IPS-SECURITY
```

Cisco's UTD command reference documents the global unified-policy command,
profile declarations, and the profile command in unified-policy mode. Cisco's
SD-WAN security guide shows named `policy` configuration with nested
`threat-inspection profile` and explains that the advanced inspection profile
must be attached to a policy at rule or device level. The policy must then be
attached to a zone pair and pushed to the device for implementation. The
projection records named policy bindings but does not create firewall rules,
zone pairs, device-level attachments, or deployment state. Profile-reference
resolution is checked separately by the integration review.

The managed subset permits multiple unique profile declarations and multiple
unique named policies. Profile and policy names must begin with an ASCII
letter or digit and may then contain letters, digits, underscore, period, or
hyphen, up to 64 characters. For a declared profile with posture settings,
only the complete `threat protection` plus `policy security` pair is modeled;
other managed posture combinations are rejected. Each named policy must
contain one profile binding. Unrecognized commands within the unified-policy
hierarchy are not folded into this projection.

## Review boundary

The parser accepts only offline configuration text. It does not install a
UTD virtual image, read or write signature files, download signatures, handle
credentials, enable UTD on interfaces, attach policy to traffic, or perform
operational actions. Before deployment, verify the exact hardware and IOS XE
release, licensing and engine status, threat-profile references, policy and
firewall attachment, inspection path, and failure behavior. Cisco notes that
unified policy must be attached to a zone pair and pushed before it is
implemented.

## Cisco references

- [Security Configuration Guide: Unified Threat Defense, Cisco IOS XE 17 — Snort IPS, PDF page 44](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_data_utd/configuration/xe-17/sec-data-utd-xe-17-book.pdf#page=52): autonomous UTD hierarchy, detection/protection, and balanced/connectivity/security policy values.
- [Cisco IOS XE Catalyst SD-WAN Qualified Command Reference — UTD Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-utd-commands.html): unified-policy mode and threat-inspection profile commands.
- [Cisco Catalyst SD-WAN Security Configuration Guide — Enterprise Firewall with Application Awareness](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/security/ios-xe-17/security-book-xe/m-firewall-17.html): advanced inspection profile creation and attachment, named policy configuration, zone-pair attachment, and deployment requirements.
