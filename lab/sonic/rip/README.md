# SONiC VS packaged FRR syntax check

[Fourteen fixed examples](cases.json) exercise the CLI parser supplied with
`docker-sonic-vs` build `master.1318746-cbd805516`. The [sanitized result](../../../fixtures/captures/sonic/rip/vtysh.json)
records the immutable image ID, local archive fingerprint, input hash and
three outcome fields per case. No diagnostic text is stored.

| Cases for each family | Expected and observed |
|---|---|
| Ethernet interface, prefix selector, passive second port with timers | Three clean exits |
| Two opposite partner filter policies | Two clean exits |
| Unknown child statement, zero update timer | Two exits with code 2 and an unknown command diagnostic |

The guides for [FRR RIP](https://docs.frrouting.org/en/latest/ripd.html)
and [RIPng](https://docs.frrouting.org/en/latest/ripngd.html) describe the
daemon commands. The [vtysh manual](https://manpages.debian.org/trixie/frr/vtysh.1.en.html)
documents the syntax-only mode. The synthetic partner filters select
opposite documentation prefixes. The examples omit addressing and key
provisioning. They never exchange routes.

## Replay

Run `python -m pytest -q tests/opennv/test_sonic_rip_syntax.py` without
Docker. The test also verifies that native SONiC parsing rejects direct
FRR text and that every guest exit path respects container ownership.

For the isolated check, first load the [pinned VS image](../README.md).
With the lab slot free, run `python lab/sonic/rip/probe.py` from the
repository root on Python 3.11 or later. The runner refuses another
container with the lab name or changed input. It uses the packaged
`frr` account and CLI group, no network, a read-only root, temporary
in-memory files, no Linux capabilities, half a CPU and 512 MiB RAM.
It starts only Python and `vtysh -C -f`, then removes its own container.
The report goes to the private cache. A mismatch exits unsuccessfully.

On the local build both daemon executables were present and the packaged
`/etc/frr/daemons` file selected `no` for each. This check bypasses
normal startup. A distribution can generate a different file at boot.
The [separate partner trials](partner/) started the packaged daemons
directly and measured route filtering and withdrawal over virtual Ethernet.
Native CONFIG_DB support, persistence and forwarding remain open.
