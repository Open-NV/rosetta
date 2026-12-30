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
observed `pbrd` present and disabled by default; this worker is the first
runtime check and may expose a missing capability or unsupported kernel hook.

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
