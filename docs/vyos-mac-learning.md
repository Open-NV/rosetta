# VyOS bridge aging and VPP MAC learning capacity

This projection represents two settings with different scopes. Bridge aging
controls how long the Linux bridge retains learned forwarding entries. The VPP
MAC limit caps the count of learned MAC addresses in the VPP Layer 2 domain.
The VPP setting does not configure a per-port secure MAC limit or a violation
action.

## Bridge FDB aging

The VyOS rolling bridge guide documents
`set interfaces bridge <bridge> aging <seconds>` and gives 300 seconds as the
default. The bridge guide describes the operational meaning. The pinned
`vyos-1x` definition at revision
[`879ddc3b32f6bc39e50c897b29afe77f919a80dd`](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in#L21-L38)
sets the accepted values to `0` or `10..1000000`. Zero disables MAC learning,
which causes unknown destinations to be flooded. The typed bridge setting
preserves the configured value, including explicit zero.

```text
set interfaces bridge br50 aging 600
```

The setting is stored under the named bridge's `vyos-bridge.aging` leaf. A
bridge with only this setting is representable. No bridge membership or
forwarding behavior is inferred.

## VPP MAC learning capacity

The VyOS rolling VPP L2LEARN guide documents
`set vpp settings resource-allocation mac-limit <value>` as a global cap for
learned MAC addresses in the VPP Layer 2 domain. The pinned upstream
[`vpp.xml.in`](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/vpp.xml.in#L283-L295)
sets the range to `1..4294967295` and the default to `4194304`. The official
[T8261 change record](https://vyos.dev/T8261) identifies the
resource-allocation syntax refactor as completed for VyOS Rolling and VyOS
1.5 Circinus. The [current rolling VPP
guide](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/l2learn.html)
describes the MAC-learning cap and its effects.

```text
set vpp settings resource-allocation mac-limit 65536
```

The typed candidate stores this setting in the root `vyos-vpp` container with
profile `vyos`. It is separate from bridge aging and from Linux bridge member
isolation or learning controls. A low cap can prevent VPP from learning every
address in a Layer 2 domain, so capacity needs depend on the target topology.

## Scope and checks

`parse`, `translate`, and typed readback comparison preserve both values. The
offline checks validate the native command path and numeric bounds. They do
not confirm whether the selected dataplane is active, the effective VPP
capacity, bridge FDB behavior, hardware offload, or forwarding outcomes.

The VPP command shape is present in the repository's pinned path index, whose
provenance names `vyos/vyos-1x` revision
`879ddc3b32f6bc39e50c897b29afe77f919a80dd`. Its extracted path facts include
path tokens and arity, not dynamic numeric bounds. The bounds above come from
the upstream T8261 command definition. Bridge aging bounds come directly from
the pinned XML definition.

## Linux bridge observations

A [seven-line candidate](../lab/vyos/bridgeaging/candidate.set) was
committed in a fresh VyOS 2026.12.24-0014 live guest for each attempt.
The [first attempt](../fixtures/captures/vyos/bridgeaging-trial-1/trial.json)
stopped at the forwarding database check. The reader expected different
JSON fields. See the [compatibility note](../lab/vyos/bridgeaging/README.md#fdb-output-compatibility).
That run cannot establish expiry.

The [repeat](../fixtures/captures/vyos/bridgeaging/trial.json) compared
the [configuration](../fixtures/captures/vyos/bridgeaging/running-readback.set)
with the kernel timers at 100 clock ticks per second. The two fixed peer
addresses were absent from their respective FDBs before the pings.

| Bridge | Seconds | Kernel ticks | Observation |
| --- | ---: | ---: | --- |
| br50 | 10 | 1000 | A ping reached the bridge. The peer MAC appeared on eth0 and was absent at the 15,688 ms observation. |
| br51 | 300 | 30000 | Unpopulated timer control. Expiry at five minutes was not measured. |
| br52 | 0 | 0 | A ping reached the bridge. The peer MAC was absent on eth1 in the immediate post-ping sample. |

The elapsed interval starts after the first successful FDB lookup. Scheduling,
ARP exchanges and kernel garbage collection can change the observed interval.
Each linked bridge had one member, so the experiment says nothing about
inter-port frame forwarding or flooding. The two members came from the
guest image and remain explicit external references when checking the
standalone fragment. The measurements do not qualify a hardware switch or
VPP. Review the [related Ethernet controls](vyos-ethernet-protection-limits.md)
separately.
