# IOS XR ASR 9000 Ethernet slice power saving

This offline model is limited to explicit IOS XR administration configuration
for an ASR 9000 line-card location and slice 1, 2, or 3. It accepts only
`hw-module power saving location <rack>/<slot>/CPU0 slice <1-3>` and its exact
`no` form. Slice 0 is excluded because Cisco documents it as inapplicable.

Power saving powers off the selected slice. Cisco warns that interfaces on the
slice are deleted and all traffic through them is dropped. Confirm the exact
card and release support, map every slice to its physical ports, establish that
the slice is unused, and obtain the required change approval before any live
change. Schedule an approved maintenance window and plan for hardware and
traffic impact. This module parses and renders text only; it does not connect to
or operate a router, verify slice-to-port mapping, or prove restoration. The
`no` form is a configuration removal, not evidence that interfaces or traffic
have recovered. Operational `clear` commands, EXEC commands, commits, and
reloads are outside the model and rejected.

See the [ASR 9000 hardware redundancy and node administration
commands](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/interfaces/command/reference/b-interfaces-hardware-component-cr-asr9000/hardware-redundancy-and-node-administration-commands.html)
and [IOS XR 7.4 system management configuration guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/asr9k-r7-4/system-management/configuration/guide/b-system-management-cg-asr9000-74x.pdf#page=95).

## Dedicated administration parser

Use the immutable model in [xr_admin.py](../opennv_rosetta/xr_admin.py) to parse and render a command body. Retain the explicit admin-config context. The ordinary IOS XR parser and the transaction parser must reject every slice command, even when the input contains no other commands.

The [hardware cases](../fixtures/hardware/iosxr.json) exercise both states on each supported slice, opposite settings on one card, and the same slice number on two cards. The [regression suite](../tests/opennv/test_xr_admin.py) checks the parser boundary and rejects duplicate assignments, invalid locations and execution commands. No guest or line card receives these inputs.
