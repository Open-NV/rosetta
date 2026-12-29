# VyOS isolated IPoE readback

This config-only trial stages a local-authenticated IPoE server on the synthetic, unconnected `eth0` interface. It declares one IPv4 pool, one gateway, one fixed-MAC subscriber, and paired bandwidth limits. It generates no DHCP or client traffic; the runner's QEMU network has no host uplink. The full candidate is in [candidate.set](candidate.set).

VyOS documents local authentication, pool-based addressing, gateway prefixes, per-interface session-start settings, and paired download/upload limits in its [IPoE server guide](https://docs.vyos.io/en/rolling/configuration/service/ipoe-server.html). The known default settings are explicit in the candidate for typed-model comparison. The live readback sanitizer accepts their omission from the running configuration because VyOS documents `local`, `l2`, `shared`, and `dhcp` as defaults. It also permits the parent interface list key if the CLI displays it by itself. It requires all non-default candidate settings and rejects every other `ipoe-server` or `eth0` statement.

Run offline preflight and tests:

```sh
.venv/bin/python lab/vyos/validate-extra.py lab/vyos/ipoe/candidate.set
.venv/bin/python -m pytest -q tests/opennv/test_vyos_ipoe_lab.py
```

With all previous guests removed, run `./lab/vyos/run.sh ipoe`. The
runner captures the initial configuration, commits the fixed candidate,
then checks the scoped running configuration. It writes sanitized evidence
under `.lab-cache/vyos-ipoe/`. It generates no DHCP traffic or subscriber
sessions.

## Observations on 2026.12.24-0014

[Trial 1](../../../fixtures/captures/vyos/ipoe/trial-1.json) stopped in
the readback check. Its boot-interface diagnostic also depended on every
required line being present. The raw transcript was discarded and the
cause remains unresolved.

[Trial 2](../../../fixtures/captures/vyos/ipoe/provenance.json) committed the
same [12 inputs](candidate.set). The [11 observed commands](../../../fixtures/captures/vyos/ipoe/running-readback.set)
contained the MAC key in the fixed-address command and in each rate-limit
command. The standalone parent was absent. No configured default was
omitted. The sanitizer requires all three children of that exact synthetic
key and publishes only observed lines. The candidate and readback yielded
the same typed model. Packet-level assignment, accounting and shaping
remain open.
