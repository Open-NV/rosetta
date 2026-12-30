# SNMP views

Rosetta models explicit SNMP view entries for `ios`, `iosxe`, `iosxe_sdwan`, and `eos`. The model keeps each subtree spelling as supplied and preserves rule order. It does not resolve MIB aliases or evaluate the resulting access policy.

```yaml
snmp-views:
  profile: ios
  view-rule:
    - name: LAB-RO
      subtree: system
      action: include
    - name: LAB-RO
      subtree: 1.3.6.1.2.1.2.2
      action: include
```

## CLI profiles

| Profile | Native actions | Evidence and restrictions |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/command/nm-snmp-cr-book/nm-snmp-cr-s5.html) | `included`, `excluded` | Numeric or symbolic subtrees, including `ifEntry.*.1`. Review special handling of sensitive management objects. |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/snmp/configuration/xe-17-x/snmp-xe-17-book/nm-snmp-cfg-snmp-support.html) | `included`, `excluded` | Keep the spelling used on the target. IOS XE 17.12 and 17.15 document restrictions on removing entries by an alternate name. |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-snmp-commands.html) | `included` | The qualified CLI synopsis and action list specify inclusion from 17.2.1v. Review the [Manager wildcard limitations](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/snmp/snmp-book/m-snmp.html) with the actual security settings. |
| [EOS](https://www.arista.com/en/um-eos/eos-snmp) | `include`, `exclude`, `included`, `excluded` | Rosetta requires an explicit family. The tested guest expanded the short forms. Wildcard input remains outside this profile. |

The YANG actions are `include` and `exclude`. The renderer uses `included` and `excluded`, which the tested EOS guest also returned. For Cisco, a wildcard stands for one subidentifier. Rosetta accepts it after a symbolic root or after the first two numeric arcs. A separate mask operand, a deletion or a second definition for the same case-insensitive name and subtree fails validation. Convert the resulting running configuration after an edit.

Rosetta limits the complete collection to 256 entries. Names begin with an ASCII letter and contain up to 32 letters, digits, underscores or hyphens. Subtree strings have a 255-character bound. Numeric OIDs require at least two arcs. The first is 0, 1 or 2. The second cannot exceed 39 for roots 0 or 1. Each numeric component fits an unsigned 32-bit integer. These are parser constraints. The target’s MIB inventory determines whether a symbolic path resolves.

## Review before binding

The same object can have numeric and symbolic spellings. Review alias collisions, exclusions, wildcard coverage and the effective group or user binding on the target. Rosetta flags all view changes, adds a separate wildcard review, and requests a Manager preview on managed IOS XE. Merge rejects a partial replacement of an existing view collection. No credentials, communities or active SNMP requests are part of this feature.

The [fixture tests](../tests/opennv/test_snmp_views.py) check both model directions, restrictions, review flags and bounds. The [isolated cEOS plan](../lab/eos/views/probe.py) changes only two detached views and records the allowlisted lines from two reads per phase. It cannot verify access to any object.

## What the isolated EOS guest returned

Three fresh cEOSarm 4.35.8M guests ran separately. The [first capture](../fixtures/captures/eos/snmp-views/trial-1/provenance.json) stopped on an unexpected view entry. The [second](../fixtures/captures/eos/snmp-views/trial-2/observations.json) recognized longer action tokens. It retained only the token classes for unrecognized lines, so it could not verify any particular subtree.

In the [third capture](../fixtures/captures/eos/snmp-views/trial-3/observations.json), Rosetta added a symbolic system view with a child exclusion and a separate numeric system view with a different child exclusion. The guest kept each subtree spelling, expanded `include` and `exclude` to `included` and `excluded`, and ordered the numeric view before the symbolic view. The test then removed a child and both views, tested the longer spelling directly and removed the remaining entries.

All eight phases returned the same selected lines twice. The [offline replay](../tests/opennv/test_eos_view_observations.py) compares short and long action tokens in the same observed order. A separate ordering difference still merits review. The experiment confirms detached configuration behavior on this image. It supplies no evidence about object visibility through a bound user.

## Autonomous IOS XE readback

On Catalyst 8000V 17.18.5, [both scoped reads](../fixtures/captures/iosxe/c8000v-audit/trial-1/observations.json) contained all six view declarations from the [control plan](../lab/c8000v/audit.cfg). This includes numeric and symbolic wildcards. The exporter sorts selected lines, so the capture cannot establish native ordering. The same run recorded [six accounting differences](aaa-method-lists.md#autonomous-catalyst-8000v-observations). The managed profile still requires an independent Manager preview.
