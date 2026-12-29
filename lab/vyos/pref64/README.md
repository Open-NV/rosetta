# VyOS PREF64 configuration probe

This fixed probe checks whether the pinned VyOS rolling guest accepts six
RFC 8781 PREF64 prefixes on one isolated Ethernet interface and returns them
in active configuration readback. It uses all allowed prefix lengths
(`/32`, `/40`, `/48`, `/56`, `/64`, `/96`),
leaves three lifetimes implicit, and sets three explicitly. The explicit
lifetimes exceed the configured 600 second maximum RA interval.

The candidate also gives `eth0` a documentation-only IPv6 address so the
router advertisement service has an IPv6-enabled interface. The test does not
create NAT64 translation, DNS64, an IPv6 client, or an external route. A pass
means configuration commit, exact active readback, and clean probe exit. It
does not prove that PREF64 was emitted on the wire or that clients use it.

The host runner checks that `candidate.set` exactly matches the candidate
embedded in `probe.py`. The guest requires one `eth0` with the expected
synthetic QEMU MAC, no default route, and a clean baseline. It exports only
fixed progress markers and a mask indicating CLI quote style for each
expected readback command. Raw console output and full configuration are
filtered.

Run the focused offline checks with:

```sh
.venv/bin/python lab/vyos/pref64/validate.py lab/vyos/pref64/candidate.set
.venv/bin/python -m pytest tests/opennv/test_vyos_pref64_runner.py
```

Run the guest probe with `sh lab/vyos/run.sh pref64` after reviewing the
offline result. The run uses the existing isolated one-CPU, one-NIC VyOS live
ISO harness. It should be run with no other guest active.

Native syntax and prefix/lifetime limits follow the [VyOS Router Advertisements guide](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html).
The [first run](../../../fixtures/captures/vyos/pref64/trial-1/trial.json)
stopped at the readback check. The guest exported no matched command set.
The original comparison required a bare boot-time Ethernet parent to survive
the addition of an address. The revised check permits just that empty line
to disappear. The original failure code cannot identify which row differed.
The [paired Ethernet probe](../pref64_wire/README.md) uses the same candidate
and checks received option fields after the readback gate.
