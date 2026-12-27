# Nexus 9300v Lite 10.7.1 local CLI trial

This folder prepares an isolated, disposable CLI smoke test for the verified
Nexus 9300v Lite disk. The runner copies the disk into its owned container,
checks its SHA-512 there, and marks the copy read-only. QEMU uses snapshot
mode, so writes go to an ephemeral overlay and disappear when the container is
removed. The runner uses no host bind mounts.

## Support boundary

Cisco's [Nexus 9300v and 9500v Lite image guide for NX-OS 10.7(x)](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9300v-and-n9500v-lite-nx-os-image/n9300v-and-n9500v-lite-nx-os-image.html)
lists 4.5 GB minimum and 8 GB recommended memory, 2 minimum and 4 recommended
vCPUs. The [KVM deployment workflow](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/n9000v-9300v-9500v/cisco-n9000v-n9300v-n9500v-configuration-guide-release-10-7-x/n9000v-deployment/n9000v-deployment-workflow-for-kvm-qemu.html)
requires KVM, EFI, and OVMF. This runner is a trial outside that support
boundary: Docker is ARM64, QEMU emulates x86_64 with TCG because x86 KVM is
unavailable on this host, and the guest receives 5 GB and 2 virtual CPUs while
the container is capped at 6 GB and 1 CPU. Slow startup or failure is expected.

The ARM64 runner installs Debian Bookworm's architecture-independent `ovmf`
package; no foreign architecture is needed. It uses
`/usr/share/OVMF/OVMF_CODE.fd` read-only. It copies the matching variables
template to an 8 MB container tmpfs for the run. Q35 uses SATA storage. Two e1000 NICs are
attached to independent QEMU socket listeners on container loopback with no
peer. Docker networking is disabled. No host socket or device is passed in.

## Prepare and run

The expected image path is `$HOME/Downloads/nexus9300v64-lite.10.7.1.qcow2`.
Set `NXOS_IMAGE_PATH` to choose another absolute path without commas. Its SHA-512 must match the value
embedded in the runner:

```sh
./run.sh verify
./run.sh build
./run.sh run
```

`run` is the one-command guest test after the runner image has been built. It
uses the exclusive container name `opennv-rosetta-lab`, owner label
`opennv.lab=nxos`, and a per-run label. It has no Docker network or published
ports, one container CPU, a 6 GB memory and swap cap, a 256 process cap, an
8 MB `/run/nxos` tmpfs, drops all Linux capabilities, enables
`no-new-privileges`, and has no host mounts. The disk is streamed in as a root
owned mode-0400 file before start; `NXOS_COPY_TIMEOUT` controls the bounded
copy deadline (default 1800 seconds).
After a successful run, the runner copies only the sanitized capture back to
the private host cache. The runner checks the ARM64 image label and container
settings before starting the guest. Its overall deadline is 45 minutes and
the console startup deadline is 40 minutes. Cleanup verifies the recorded
container ID, exact name, owner label, and run label before removal.
`./run.sh cleanup` removes only containers with the exact lab name and owner
label.

The console handler never writes raw console output or generated passwords to
the terminal or a file. It answers only the normal POAP choice and basic setup
questions, generates a disposable admin password if the setup flow asks for
one, and stops on license or terms prompts. On successful readback, it emits
only the synthetic CLI input and matched running configuration lines to a
mode-0600 capture under `$HOME/Library/Caches/opennv-rosetta/nxos` (or
`NXOS_CAPTURE_DIR`).
Failed run output is discarded. The password exists only in the short-lived
Expect process. The guest capture is stored at
`/opt/nxos-lab/nxos-capture.txt` and is copied out only after the guest exits.

The 8 MB tmpfs holds only the copied OVMF variable store and small status
markers. QEMU snapshot writes use a temporary file under the container's
`/tmp`, which is part of the container writable layer rather than that tmpfs or
the 6 GB memory limit. The temporary disk overlay is removed with the
container; its space comes from the Docker engine's backing store and is not
pre-capped by this runner. QEMU documents snapshot writes as temporary files
under `/tmp`. [QEMU disk image documentation](https://www.qemu.org/docs/master/system/images.html)

The private guest status file contains only fixed milestone labels and generic
failure reasons. The runner saves this allowlisted file on failure so boot
progress such as OVMF output, NX-OS loader output, Linux startup, and reaching
the CLI prompt can be distinguished. It never copies raw serial console data
from a failed run.

The synthetic configuration covers VLAN 101, SVI addressing, a trunk on
Ethernet1/1, and BGP AS 64512 with a documentation-only peer and network.
Each CLI command must return the expected NX-OS mode prompt; success requires
the relevant lines to appear in actual `show running-config` output.

## Limits

The ARM64 runner image was built, and the local disk passed the expected
SHA-512 check. A separate transfer probe copied the disk to a stopped,
network-none container with all capabilities dropped, copied it back as a
stream, and confirmed the mode-0400 tar metadata and matching SHA-512.

An actual bounded guest trial reached OVMF output and Linux startup, then the
QEMU serial process exited normally before the NX-OS prompt appeared. The
allowlisted status contained no kernel panic, root filesystem error, explicit
power-off, or bootloader fallback marker. This identifies the observed stop
point and process outcome, but does not establish why the guest ended. No
configuration commands ran and no CLI capture was produced. The owned
container was removed after the trial.

The runner now records a sanitized QEMU process outcome on console EOF and
recognizes common Linux startup failures and guest power-off messages. Offline
fake-console tests cover those outcomes, the loader fallback, the NX-OS prompt,
interactive terms, and firmware menu text. For another trial, first compare the
guest's 5 GB and 2 virtual CPUs with Cisco's listed 8 GB and 4 vCPU
recommendation, then test a supported KVM host or adjust TCG guest resources
within the host's limits. The existing Apple Silicon one-CPU TCG run is outside
Cisco's documented KVM support boundary. A successful CLI smoke test would not
establish forwarding, interface behavior, scale, or Cisco supportability.

## Bounded restart diagnostic

The initial test used QEMU's `-no-reboot` option, under which a guest restart can end the process. The next diagnostic allows a warm restart inside the same guest with the same disposable disk overlay. A second observed return to firmware after Linux starts causes an early stop. The original 40-minute startup deadline and CPU and memory bounds still apply. The previous exit alone cannot distinguish restart from shutdown.
