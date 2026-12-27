# Arista cEOS isolated lab

This directory prepares an ARM-native cEOS-lab 4.35.8M Docker runner. It uses `~/Downloads/cEOSarm-lab-4.35.8M.tar.xz` by default. Set `EOS_ARCHIVE_PATH` to use another local path. The runner verifies the adjacent `.sha512sum` file and expected SHA-512 before importing it as `opennv-rosetta-eos:4.35.8M` when the explicit `load` command runs.

The runner creates the container with `--network none`, one CPU, a 3 GiB memory limit with no swap, a private cgroup namespace, and Docker's default isolation. It requests `NET_ADMIN`, `SYS_ADMIN`, `SYS_NICE`, and `SYS_RESOURCE`. The container is not privileged. A container-local tmpfs at `/sys/fs/cgroup` is used to mount cgroup2 inside the private namespace. No device, Docker socket, host network, host directory, or host cgroup path is mounted. Raw serial and process diagnostics stay in private files outside the repository. After verification, the repository capture contains candidate commands, filtered actual running-config lines, and a separate `no shutdown` note.

Containerlab documents launching cEOS with `/sbin/init` and the following environment variables, including `INTFTYPE=eth`, `ETBA=1`, `SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1`, `CEOS=1`, `EOS_PLATFORM=ceoslab`, `container=docker`, `MAPETH0=1`, and `MGMT_INTF=eth0`. Its startup command also passes the values to systemd as `systemd.setenv` arguments. The runner follows that startup pattern. [Containerlab cEOS kind](https://containerlab.dev/manual/kinds/ceos/)

The cEOS guide says releases from 4.32.0F determine cgroup v1 versus v2 automatically, so 4.35.8M is within that documented range. The initial systemd and agent startup hit child-process permission errors. The isolated runner then added `SYS_NICE` and `SYS_RESOURCE`, after which the CLI became available. Docker Desktop or another runtime may still restrict nested systemd and cgroup operations. If init cannot initialize within this boundary, the runner stops and preserves private diagnostics. No host cgroup namespace, host socket, device access, or privileged retry is used.

## Synthetic CLI readback

The runner starts an interactive `Cli -p 15` session through a PTY and checks the prompt after each command. The verified candidate applies a synthetic hostname, loopback address, and NTP server from the documentation range. It reads back `show running-config`. The assertion checks actual output after removing command echo. Readback retains EOS line order and hierarchy indentation. Candidate input and matched running-config lines are stored separately. The candidate includes `no shutdown`, which EOS omitted from running-config output. A separate capture records the actual rejection of `router bgp 64512` on this cEOS 4.35.8M guest as unavailable on the hardware platform. BGP is not part of the verified candidate. Only relevant synthetic lines are captured. With Docker's `none` network, the container has no external peer and the NTP server remains unreachable. The checks cover CLI acceptance and configuration readback. Protocol operation remains untested. The configuration is not saved and disappears when the container is removed.

The cEOS kind documentation identifies `Cli -p 15` as the privileged CLI form. Its node implementation uses `Cli -p 15 -c wr` for saving configuration. The runner never invokes `wr`. [Containerlab cEOS management](https://containerlab.dev/manual/kinds/ceos/) · [Containerlab cEOS save command](https://containerlab.dev/cmd/save/)

## Commands

```sh
lab/eos/run.sh help
lab/eos/run.sh verify
lab/eos/run.sh load
lab/eos/run.sh start
lab/eos/run.sh status
lab/eos/run.sh cleanup
```

`verify` reads the local archive and checksum only. `load` imports the archive into Docker with a 20 minute deadline. `start` refuses any existing container named `opennv-rosetta-lab`, verifies that the imported image reports ARM64 architecture, records the created container ID outside the repository, starts cEOS with a private cgroup2 mount, and waits up to six minutes for the CLI. It applies the synthetic configuration, verifies actual running-config output, and saves sanitized readback outside the repository. The container is automatically removed by verified ID on success, command errors, timeouts, and handled signals. `status` and manual `cleanup` require the recorded ID to match both the `lab-eos` ownership label and exact container name.

This runner is prepared only. The archive was checksum-verified without import, extraction, or execution. No Docker image has been imported or loaded, and no container has been created or started.
