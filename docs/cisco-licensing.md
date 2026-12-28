# Cisco licensing controls

`opennv_rosetta.cisco_licensing` models a small set of declarative licensing
configuration statements. Each candidate is bound to one Cisco CLI profile and
contains one control. The parser rejects credentials, registration actions,
usage-report actions, unknown licensing statements, duplicate controls and
statements nested under another configuration scope.

## Supported controls

| Profile | Control | Accepted values |
| --- | --- | --- |
| IOS | `license boot level` | `ipbase`, `ipservices`, `lanbase`, with optional stack member 1 through 9 |
| IOS XE | `license smart transport` | `automatic`, `callhome`, `cslu`, `off`, `smart` |
| IOS XE Catalyst SD-WAN cEdge | `license smart transport` | `cslu`, `off`, `smart` |
| NX-OS | `license smart transport` | `callhome`, `cslu`, `off`, `smart` |
| IOS XR Smart Licensing Using Policy | `license smart transport` | `cslu`, `off`, `smart` |

The IOS boot-level form is scoped to the documented Catalyst 3750-X command
family. The transport enumerations are profile-specific. IOS XR scope follows
the current Smart Licensing Using Policy guide. Check the target release's
licensing mode before use because older Smart Licensing releases have different
workflow and defaults.

## API

```python
from opennv_rosetta import cisco_licensing

candidate = cisco_licensing.parse("iosxe", "license smart transport off\n")
native_again = cisco_licensing.render("iosxe", candidate)
review_flags = cisco_licensing.review(candidate)
```

An IOS boot-level candidate has the shape

```python
{"profile": "ios", "control": "boot-level", "level": "ipservices", "switch": 2}
```

A transport candidate has the shape

```python
{"profile": "iosxe", "control": "smart-transport", "transport": "off"}
```

The `switch` leaf is optional. All other controls have a single required value.
Rendering verifies that the requested profile matches the candidate.

## Scope and review

`license boot level` selects a software license level for a later boot. It does
not install an entitlement, establish license rights, or perform a reload.
Review the actual SKU, installed entitlement, stack member inventory, next-boot
state and feature impact before a change.

`license smart transport` selects the communication mode for Smart Licensing.
The `off` value disables communication and does not cancel reporting duties.
Reporting and acknowledgement transfer may require separate manual work. The
other modes require their matching licensing topology and service reachability.
The review flag returned by `review()` marks these obligations. The projection
does not configure a transport URL, proxy, VRF, source interface, reporting
interval, utility mode or license tier.

The projection excludes privileged EXEC commands such as usage synchronization,
usage-file export/import, reset, register and trust operations. It rejects
registration tokens, authorization material, URLs and file paths rather than
storing or rendering them. A successful offline round trip does not prove
entitlement, compliance, service communication, image availability or licensing
status.

## Cisco references

- [Catalyst 3750-X and 3560-X IOS 15.0(1)SE command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_1_se/command/reference/3750xcr/cli1.html) documents `license boot level`, its license choices and optional stack member selector.
- [Smart Licensing Using Policy for IOS XE 17](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/task_library.html) documents transport values `automatic`, `callhome`, `cslu`, `off` and `smart`, and distinguishes global configuration from usage-report EXEC actions.
- [IOS XE Catalyst SD-WAN qualified Smart Licensing commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-smart-licensing.html) qualifies `smart`, `cslu` and `off` for cEdge CLI templates beginning in release 17.5.1a.
- [NX-OS Smart Licensing Using Policy guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/sw/nx-os/licensing/guide/cisco-nexus-nx-os-smart-licensing-using-policy-user-guide/m-tasks-slp.html) documents global configuration transport modes `callhome`, `cslu`, `off` and `smart`.
- [IOS XR Smart Licensing Using Policy guide](https://www.cisco.com/c/en/us/td/docs/iosxr/licensing/article/ios-xr-smart-licensing-using-policy.html) documents current SLP modes and separates configuration transport from usage reports, authorization material and operational commands.
