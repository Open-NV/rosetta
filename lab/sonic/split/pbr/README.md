# Packaged FRR PBR forwarding worker

`guest.py` is a bounded worker for a disposable SONiC VS container. The external
launcher must pin the SONiC VS image, run with network mode `none`, a read-only
root, a private `/run` and `/tmp`, no host mounts or published ports, and the
same narrowly scoped capabilities used by `lab/sonic/split/interior/run.py`.
The worker starts only zebra, mgmtd and packaged `pbrd` in its private FRR
pathspace. The image's `pbrd=no` startup selection is not edited.

The worker creates a client namespace, a router namespace (the container's
initial namespace), and two isolated nexthop peer namespaces. It uses SONiC
interface IDs Ethernet0, Ethernet4 and Ethernet8. A matched source and a
nonmatching control source send real IPv4 ICMP probes to one synthetic
endpoint. Before PBR, both sources must use peer A. With the PBR map installed,
only the matched source must use peer B; the control stays on peer A. After
detaching the map, both sources must use peer A again. Each source is probed
separately, and AF_PACKET sockets on the router verify exactly three distinct,
checksum-valid outgoing ICMP echo requests on the expected Ethernet interface
and none on the other one. Both sources must receive all replies. The worker
prints a fixed JSON result or a failure record with a phase and step code. It
does not persist files or emit command output.

This tests the packaged FRR PBR daemon and Linux namespace dataplane only. It
does not exercise SONiC CONFIG_DB, service orchestration, persistence, ASIC
programming, IPv6, next-hop failover, multiple policies or hardware forwarding.
The worker requires `pbrd`, zebra and mgmtd 10.7.1, plus Linux `ip`, `unshare`,
`nsenter`, `sysctl`, and ping in the pinned image. The launcher must provide
`net.ipv4.ip_forward=1` and `net.ipv4.conf.{all,default}.rp_filter=0`; the
worker checks these settings, including interface values, without modifying
`/proc/sys`. The existing syntax probe
showed that the package includes `pbrd` and disables it by default. The
worker launches a private instance without editing startup settings.

## Replay and run

The [fixed input](policy.cfg) round-trips through the FRR split model before
the worker is started. Run the offline tests from the repository root with
`python -m pytest -q tests/opennv/test_sonic_split_pbr*.py`. If the pinned
SONiC routing image is already installed and the network OS lab slot is free,
use `python -m lab.sonic.split.pbr.run`. The launcher checks the image ID,
namespace, read-only root, forwarding settings, memory and CPU limits before
starting. It removes only its own container and saves a private result
under the cache location. A failed stage earns no forwarding credit.

The [SONiC FRR PBR syntax](https://github.com/sonic-net/sonic-frr/blob/master/doc/user/pbr.rst) and
[FRR PBR documentation](https://docs.frrouting.org/en/latest/pbr.html) describe the policy commands.

## Observations on master.1318746-cbd805516

The first four [trial records](../../../../fixtures/captures/sonic/split/pbr/)
stop at withdrawal. Trial one used interactive commands. Trials two through
four used the same [removal file](withdraw.cfg). Trial three retained a
combined error category, which included diagnostic output as well as
nonzero exits. Trial four distinguished them. The combined CLI returned
zero and the policy was detached, but a management daemon message stopped
the trial before the rollback traffic check. None counts as a complete test.

[Trial five](../../../../fixtures/captures/sonic/split/pbr/trial-5/provenance.json)
selected `pbrd` for the removal file and read back the combined configuration.
The map and next-hop group remained after removal of the ingress binding.
All three requests per source and phase received replies. The two egress
captures verified that each outgoing sequence appeared only on the expected
link. The [replay test](../../../../tests/opennv/test_sonic_split_pbr_capture.py)
checks both readbacks, every sequence, the source addresses, the ingress
binding and the identities of the original runners.

| Source to 198.18.0.100 | Baseline | Policy attached | Binding removed |
| --- | --- | --- | --- |
| 198.51.100.10 | Ethernet4 | Ethernet8 | Ethernet4 |
| 198.51.100.20 | Ethernet4 | Ethernet4 | Ethernet4 |
