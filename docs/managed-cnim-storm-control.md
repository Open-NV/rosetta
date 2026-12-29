# Managed C-NIM storm-control candidate

Cisco documents per-port broadcast, multicast, and unicast storm control for
physical switch ports on the C-NIM-8T. Its example uses rising/falling
percentage thresholds and an optional `trap` or `shutdown` action. The
threshold is a percentage of interface bandwidth, so the effective rate
depends on operational port speed. The guide says excess traffic is dropped.
`shutdown` also places the port in err-disabled state. `trap` generates an SNMP
trap. See the [C-NIM module guide, Traffic Storm
Control](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html).

The C-NIM-8T guide numbers ports from offset 0 through 7. The supplement
accepts `GigabitEthernet0/1/0` through `GigabitEthernet0/1/7`. Offset 8 falls
outside this candidate. Ports 6 and 7 are flex ports that can operate at
Layer 3. Storm control here is scoped to the Layer 2 switch-port role, so
verify those ports are in Layer 2 mode before applying this candidate. The
guide describes the C-NIM-8T port offsets in its [Layer 2 and Layer 3 port
section](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8300/Interface_Module_SCG/c-nim-4x-8m-8t/b-c-nim-4x-8m-8t-scg-book/m-c-nim-4x-c-nim-8t-module-cg.html).

The source-bounded supplement contains examples for different physical ports,
all three traffic classes, percentage thresholds, optional action, and
intentional out-of-scope inputs:

```text
interface GigabitEthernet0/1/2
 storm-control broadcast level 70.00 50.00
 storm-control multicast level 70.00 50.00
 storm-control unicast level 70.00 50.00
 storm-control action trap
```

The [Cisco data sheet](https://www.cisco.com/c/en/us/products/collateral/routers/catalyst-8300-series-edge-platforms/catalyst-8000-series-gigabit-ethernet-lan-wan-modules-ds.html)
lists C-NIM-8T support on Catalyst 8200 and 8300 platforms, a minimum IOS XE
release of 17.11.1, and SD-WAN Manager support from vManage 20.11. These are
hardware and product support facts. Manager-template qualification for this
command remains unverified. The current [SD-WAN LAN Switching qualified command
chapter](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-lan-switching.html)
lists BPDU guard, root guard, STP mode, and portfast. Storm control does not
appear in that chapter. The [CLI add-on guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-add-on-feature-templates.html)
requires verification on the intended device and says unsupported commands
cause configuration errors or failures.

The [offline cases](../fixtures/supplements/iosxe-sdwan-cnim-storm.json) carry
`qualification_status: unknown`. The typed candidate bounds percentages to
0–100 with at most two fractional digits. The value 100 permits only zero fractional
digits. Cisco's guide includes percentage examples and leaves this numeric
parser grammar unspecified. Integer spellings are a parser assumption without a
verbatim vendor example. The `action` leaf is
optional. When omitted, the candidate model omits the field instead of encoding
a null value. Rejected cases exercise the supplement's bounded grammar. They
make no claim about device rejection behavior. The standalone typed
extension in `opennv_rosetta/managed_cnim_storm.py` therefore labels this as an
**unqualified candidate**. Its renderer is for Manager preview and device-side
review only. Before changing the classification, capture the exact
C8300 PID, C-NIM-8T slot/port, IOS XE SD-WAN release, Manager release, Manager
preview/result, and device `show sdwan running-config` plus scoped running
configuration readback. Verify storm counters and trap/shutdown behavior
separately. C8000V has no C-NIM hardware, so this example does not apply to
virtual cEdge.

The offline CLI reads at most 2048 bytes per input and exposes the module as
two commands:

```sh
rosetta parse-cnim-storm candidate.set > candidate.json
rosetta translate-cnim-storm candidate.json
```

The parse command emits the exact JSON wrapper
`opennv-managed-cnim-storm:candidate`. Translate accepts that wrapper and prints
native candidate text. Duplicate JSON keys and extra wrapper members are
rejected. CRLF and LF input line endings are accepted. Lone CR and other
ambiguous line separators are rejected. Omit the `action` member when no action
is configured. An explicit JSON `action: null` is rejected. An absent YANG leaf
has no JSON null representation in this candidate.

The data sheet gives the two minimum-version facts listed above. It does not
provide a compatibility-pair table for this command.
