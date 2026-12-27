# Arista cEOS isolated lab

This directory prepares an ARM-native cEOS-lab 4.35.8M Docker runner. It uses `~/Downloads/cEOSarm-lab-4.35.8M.tar.xz` by default. Set `EOS_ARCHIVE_PATH` to use another local path. The runner verifies the adjacent `.sha512sum` file and expected SHA-512 before importing it as `opennv-rosetta-eos:4.35.8M` when the explicit `load` command runs.

The runner creates the container with `--network none`, one CPU, a 3 GiB memory limit with no swap, a private cgroup namespace, and an isolated network namespace. It requests `NET_ADMIN`, `SYS_ADMIN`, `SYS_NICE`, and `SYS_RESOURCE`. The container is not privileged. A container-local tmpfs at `/sys/fs/cgroup` is used to mount cgroup2 inside the private namespace. No Docker socket, host network, host directory or host cgroup path is mounted. Routing mode also needs local TUN/TAP support. Raw serial and process diagnostics stay in private files outside the repository. After verification, the repository capture contains candidate commands, filtered actual running-config lines, and a separate `no shutdown` note.

Containerlab documents launching cEOS with `/sbin/init` and the following environment variables, including `INTFTYPE=eth`, `ETBA=1`, `SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1`, `CEOS=1`, `EOS_PLATFORM=ceoslab`, `container=docker`, `MAPETH0=1`, and `MGMT_INTF=eth0`. Its startup command also passes the values to systemd as `systemd.setenv` arguments. The runner follows that startup pattern. [Containerlab cEOS kind](https://containerlab.dev/manual/kinds/ceos/)

The cEOS guide says releases from 4.32.0F determine cgroup v1 versus v2 automatically, so 4.35.8M is within that documented range. The initial systemd and agent startup hit child-process permission errors. The isolated runner then added `SYS_NICE` and `SYS_RESOURCE`, after which the CLI became available. Docker Desktop or another runtime may still restrict nested systemd and cgroup operations. If init cannot initialize within this boundary, the runner stops and preserves private diagnostics. No host cgroup namespace, host socket or privileged retry is used.

## Synthetic CLI readback

The baseline runner starts an interactive `Cli -p 15` session through a PTY and checks the prompt after each command. The verified candidate applies a synthetic hostname, loopback address, and NTP server from the documentation range. It reads back `show running-config`. The assertion checks actual output after removing command echo. Readback retains EOS line order and hierarchy indentation. Candidate input and matched running-config lines are stored separately. The candidate includes `no shutdown`, which EOS omitted from running-config output. A separate capture records the actual rejection of `router bgp 64512` on this cEOS 4.35.8M guest as unavailable on the hardware platform. Only relevant synthetic lines are captured. With Docker's `none` network, external peer services remain unreachable. The checks cover CLI acceptance and configuration readback. Protocol operation remains untested. The configuration is not saved and disappears when the container is removed.

## Optional routing mode

`lab/eos/run.sh routing` runs a separate routing trial. The routing trial passes only the TUN character device for TAP support and allows writes to IPv4 and IPv6 parameters inside the private network namespace. The enclosing /proc/sys remains read-only. The container still uses Docker's `none` network. Before `/sbin/init`, its private network namespace receives two veth pairs: `eth0` is paired with `labmgmt0`, and `eth1` is paired with `labdata0`. Both peers are created inside the container namespace; neither connects to a host interface or external network. The data peer uses only the documentation prefix `192.0.2.100/30`.

The session configures a loopback, `ip routing`, an IPv4 route, and BGP AS 64512 with router ID `192.0.2.101` and synthetic neighbor `192.0.2.102` in AS 64513. It captures only allowlisted candidate and actual running-config lines under the external cache's `captures/routing/` directory. The peer has no BGP process, so this checks command acceptance and configuration readback only. It does not claim an established BGP session or exchanged routes. Readback confirmed all 16 selected statements on Ethernet1 and Loopback101 and in global and BGP configuration. See [the trial record](../../fixtures/captures/eos/routing/) for the earlier startup failures and limitations.

The routing-mode investigation is motivated by an [EOS zero-interface BGP report](https://blog.ipspace.net/2025/09/eos-no-interfaces/), which describes routing commands being unavailable when the virtual device has no dataplane interfaces. That report is a hypothesis for this cEOS image, not evidence that this runner will resolve the limitation.

The cEOS kind documentation identifies `Cli -p 15` as the privileged CLI form. Its node implementation uses `Cli -p 15 -c wr` for saving configuration. The runner never invokes `wr`. [Containerlab cEOS management](https://containerlab.dev/manual/kinds/ceos/) · [Containerlab cEOS save command](https://containerlab.dev/cmd/save/)

## Commands

```sh
lab/eos/run.sh help
lab/eos/run.sh verify
lab/eos/run.sh load
lab/eos/run.sh start
lab/eos/run.sh routing
lab/eos/run.sh status
lab/eos/run.sh cleanup
```

`verify` reads the local archive and checksum only. `load` imports the archive into Docker with a 20 minute deadline. `start` and `routing` refuse any existing container named `opennv-rosetta-lab`, verify that the imported image reports ARM64 architecture, record the created container ID outside the repository, start cEOS with a private cgroup2 mount, and wait up to six minutes for the CLI. `start` runs the baseline synthetic configuration. `routing` runs the separate veth-backed routing candidate. Each saves its capture outside the repository. The container is automatically removed by verified ID on success, command errors, timeouts, and handled signals. `status` and manual `cleanup` require the recorded ID to match both the `lab-eos` ownership label and exact container name.
