# Interface link-status logging

This projection covers the documented native settings that enable, disable, or
inherit link up and down event logging. It keeps global controls separate from
interface controls because the commands do not have identical scope on each
platform.

IOS and IOS XE support interface commands in an Ethernet stanza.

```text
interface GigabitEthernet1/0/1
 logging event link-status
```

The `no logging event link-status` form disables the interface setting. IOS and
IOS XE also expose global `default` and `boot` modes. The projection retains
those as separate global rows. Cisco's IOS command reference documents the
interface form, its `no` form, and the global `default` and `boot` forms. The
Catalyst 9300 IOS XE 17.15 command reference includes the interface `no` form
in a running configuration example. See the [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/command/reference/cf_book/cf_l1.html)
and the [Catalyst 9300 IOS XE 17.15 system management reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-15/command_reference/b_1715_9300_cr/system_management_commands.html).

NX-OS separates a global setting from an interface port override. Global
`logging event link-status enable` overrides port-level configuration. Global
`default` restores the global default. Under an interface, `logging event port
link-status` enables the port event and the `default` suffix inherits the
global setting. The `no` form removes the explicit port setting. The projection
preserves these scopes and the inherit mode. See the [Nexus 9000 NX-OS 10.6
command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_l_cmds.pdf).

The [EOS switch administration
reference](https://www.arista.com/en/um-eos/eos-switch-administration-commands)
describes the global form. The [third trial](../fixtures/captures/eos/fdb/trial-3.json)
confirmed that explicit global and Ethernet7 resets removed their
corresponding override from both running configuration samples.
The [first cEOS FDB trial](../fixtures/captures/eos/fdb/trial-1.json)
and [probe](../lab/eos/fdb/probe.py) show cEOSarm 4.35.8M accepted and
read back both `logging event link-status` and its interface `no` form twice.
That trial also read back `no logging event link-status global`. It demonstrates
command acceptance and configuration readback on that cEOS image. It does not
measure syslog delivery after an actual link transition or establish equivalent
behavior on physical EOS platforms.

## Open-NV integration

Use the normal public parser and translator to include these settings in a
complete device model.

```python
from opennv_rosetta import parse, translate

model = parse("eos", "logging event link-status global\ninterface Ethernet7\n logging event link-status\n")
native_again = translate("eos", model)
```

The typed data is stored at `opennv-rosetta:device/interface-logging`. Global
commands render in global configuration. Interface commands join the existing
interface stanza, so descriptions and other supported interface attributes
remain in that same stanza. `check_device()` includes a review issue for
link-status defaults and event delivery. Its round-trip result confirms typed
configuration equivalence, while delivery still requires platform verification.

The focused module API remains useful for isolated inspection. `project(profile,
text)` returns a profile-scoped dictionary or `None` when the input has no
supported link-status setting. `Projection(profile)` can consume statements
from `native.inspect`. `validate(data)` checks types, scope, platform-specific
modes, and duplicate settings. `render(profile, data)` emits the native command
form for that feature alone. The public device translator uses embedded helper
functions to merge interface lines with other modeled interface attributes.

The interface rows use `enabled` and `disabled` across the supported profiles.
EOS and NX-OS add `default` to inherit the global value. Global rows retain IOS and
IOS XE `default` and `boot`, NX-OS `enable` and `default`, and EOS `global`.
Global states retain `enabled` and `disabled`, with EOS also preserving the
`default` command.

The tests cover public parse, translate, device-check model round trips,
combined global and interface settings, shared interface stanzas, positive and
`no` forms, NX-OS inheritance, EOS default reset, duplicate settings,
malformed scope, and profile mismatches. Configuration acceptance alone does not prove emitted
messages reach the console, buffer, or a remote syslog collector. Verify event
generation, destination thresholds, buffering, and remote delivery separately
on the intended platform and release.
