# VyOS bridge MAC aging seed

`candidate.set` is the seven-line guest input for the bounded probe. The
original three-line empty-bridge seed is retained in `empty-candidate.set`.
`br50` uses the pinned minimum of 10 seconds and `eth0`, `br51` uses the
documented 300-second default with no port, and `br52` uses zero with `eth1`. The pinned VyOS
1.5 `interfaces_bridge.xml.in` validator accepts `0` or `10..1000000` seconds
and documents zero as disabling MAC learning, which means unknown destinations
are always flooded. The [rolling bridge guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html)
describes the aging timer and 300-second default. The [pinned bridge
definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in#L21-L38)
gives the complete allowed range.

The retained empty candidate does not claim Ethernet membership, forwarding,
or MAC learning observations. The active probe candidate adds two isolated
links and still does not alter the VPP dataplane.

The guest probe reads each actual sysfs timer and uses two independent
namespace peers. It disables IPv6 before peer link-up, sets distinct locally
administered unicast MAC addresses, and checks only the exact peer MAC on its
matching bridge port. The zero-aging observation is preserved. A `present`
result is reported as a mismatch and makes the probe exit with status 1.

VPP limit testing is separate. The [rolling VPP overview](https://docs.vyos.io/en/rolling/vpp/configuration/)
says a configured VPP dataplane is started on commit and checks system
requirements. The [requirements guide](https://docs.vyos.io/en/rolling/vpp/requirements.html)
requires hugepages and isolated CPUs to be configured under `system option
kernel`, committed and rebooted before VPP configuration. The [VPP setup
guide](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/system.html)
shows the two-stage sequence and says a premature VPP commit can fail when
memory or isolated CPU requirements are unmet. The [L2LEARN guide](https://docs.vyos.io/en/rolling/vpp/configuration/dataplane/l2learn.html)
documents the MAC cap but does not state that a `mac-limit`-only commit skips
VPP startup. Do not assume a VM without VPP prerequisites can commit this
setting; verify it in a separately prepared VM with its VPP state and resource
requirements recorded.

Run the offline preflight from the repository root:

```sh
PYTHONPATH=. .venv/bin/python3 lab/vyos/validate-extra.py lab/vyos/bridgeaging/candidate.set
```

Preflight checks command paths and typed parse, render, and reparse only. It is
not a VyOS commit or a kernel observation.

## Bounded guest probe

`probe.py` is a separate disposable-guest experiment. It configures `br50` at
10 seconds with `eth0` and a namespace peer on `eth2`, leaves `br51` empty at
300 seconds, and configures `br52` at zero with `eth1` and a peer on `eth3`.
Only the two peers ping the directly connected bridge IPv4 addresses. The
probe records exact dynamic FDB presence, then waits at most 25 seconds for the
`br50` entry to age out. For `br52`, it records whether the peer MAC was
learned. A learned entry at zero is preserved in the report as a mismatch,
which makes the result useful evidence instead of silently treating it as a
pass. The probe rejects preexisting peer entries, unrelated port mappings,
unexpected FDB states, mismatched sysfs values, and failures to clean up the
namespaces.

VyOS rolling documentation describes `aging` in seconds and the 300 second
default. The pinned VyOS definition accepts `0` or `10..1000000`; the pinned
VyOS implementation applies the value through the Linux bridge interface. The
Linux bridge sysfs getter exports `ageing_time` using `jiffies_to_clock_t`, so
the guest reads `SC_CLK_TCK` and records the real kernel value. On the target
VM it requires `USER_HZ=100`, yielding 1000, 30000, and 0 for the three
examples. This is a runtime assertion, not an assumption about the kernel tick
frequency.

See the [VyOS rolling bridge documentation](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html),
[pinned VyOS bridge XML definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bridge.xml.in#L21-L38),
[pinned VyOS Linux bridge implementation](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/python/vyos/ifconfig/bridge.py),
[Linux bridge sysfs implementation](https://github.com/torvalds/linux/blob/master/net/bridge/br_sysfs_br.c),
and [Linux bridge netlink documentation](https://docs.kernel.org/networking/bridge.html).

The guest probe has a deterministic ZIP bundle with `fixed.py` from the
forwarding probe. `report.py` accepts only the uRPF boot milestones and the
closed `ROSETTA_` marker sequence. Boot failure reasons are `sudo`, `copy`,
`digest`, `sudo_timeout`, `copy_timeout`, and `digest_timeout`. Guest failure
reasons are `preflight`, `isolation`, `configure`, `commit`, `show`,
`readback`, `topology`, `sysfs`, `peer`, `ping`, `fdb`, `timing`, `cleanup`,
and `internal`.

## FDB output compatibility

[The first trial](../../../fixtures/captures/vyos/bridgeaging-trial-1/trial.json)
read back all three timers and reached the ten-second bridge, then stopped
at the FDB check. The initial reader required a `dev` key and rejected the
empty state. [iproute2's bridge implementation](https://github.com/iproute2/iproute2/blob/main/bridge/fdb.c)
uses `ifname` and prints an empty state for reachable dynamic entries.
The revised reader accepts that representation and still rejects conflicting
ports, duplicate rows and permanent entries. The first trial provides no
learning or expiration result.
