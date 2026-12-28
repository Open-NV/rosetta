# VyOS DHCP and RPKI readback mode

The opt-in phase is `dhcp-rpki`. The fixed candidate is `lab/vyos/dhcp-rpki/candidate.set`. Run its offline preflight as follows.

```sh
PYTHONPATH=. .venv/bin/python lab/vyos/dhcp-rpki/validate.py lab/vyos/dhcp-rpki/candidate.set
```

When a lab slot is assigned, launch exactly one isolated trial from the repository root as follows.

```sh
./lab/vyos/run.sh dhcp-rpki
```

The runner uses the existing signed VyOS rolling ISO, a Docker guest with `--network none`, one vCPU and 3 GiB memory/swap, and the existing single guest-only QEMU hub on `eth0`. It never starts a DHCP client or RPKI cache peer and does not connect a host uplink. The DHCP pool and RPKI endpoints use documentation ranges. The DNS option points to an unconfigured synthetic address. No lease service, DNS service, cache session, or route-origin validation behavior is asserted.

The candidate follows the official [VyOS DHCP server guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html), which documents shared networks, subnet IDs, address ranges, router/DNS options, and requires each DHCP subnet to exist on an interface. The interface candidate address is inside `192.0.2.0/24`. The RPKI entries follow the official [VyOS RPKI guide](https://docs.vyos.io/en/rolling/configuration/protocols/rpki.html), including per-cache port and unique preference and polling-period limits. The deployment remains a syntax/readback trial only. No cache endpoint is reachable in this isolated guest.

Successful sanitized outputs are written under `.lab-cache/vyos-dhcp-rpki/<UTC timestamp>-<pid>/` with mode 0600 in a mode 0700 directory. The private console transcript stays in the temporary cache scratch directory and is removed after a successful allowlisted capture. Failures retain private raw diagnostics in scratch and produce no passing capture.

The sanitizer requires the expected VyOS release, a fresh candidate copy, bounded initial and final `show configuration commands` markers, all 14 expected statements exactly once, and no unexpected `set` commands. It compares factory defaults in memory and omits them from evidence, including the Ethernet hardware identity. The output preserves guest quoting in candidate order.

Run the focused offline tests.

```sh
.venv/bin/pytest -q tests/opennv/test_vyos_dhcp_rpki_campaign.py
```

## Live ISO trial

[The signed ISO readback](../../../fixtures/captures/vyos/dhcp-rpki/) returned all
14 expected statements. The guest committed and powered off. The first host-side
sanitizer invocation used an interpreter without Yangson. Replaying the same
private transcript in the project environment passed all allowlist checks.
The launcher now uses that interpreter throughout both DHCP phases.
