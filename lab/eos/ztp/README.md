# Check zero-touch provisioning on a private cEOS switch

Follow the [cEOS prerequisites](../README.md). Use a fresh cache and stop any previous network OS first.

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh ztp-boot
```

The [probe](probe.py) uses one cEOSarm-lab 4.35.8M guest, one CPU, 3 GiB of memory, no host directories and Docker networking set to `none`. Only the private endpoints inside the container are connected. The lab uses the standard cEOS launch setting `SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1`. There is no DHCP server, bootstrap server, credential or enrollment service.

The [file helper](files.py) checks the guest and the exact lab inputs before each transition. It refuses unknown content, preexisting startup configurations, links and unexpected order. Never apply these file changes to a deployed device.

| Boot | Flash flag | Saved configuration |
|---|---|---|
| Factory | `DISABLE=True` from the image | Absent |
| Explicit false | `DISABLE=False` | Absent |
| No file | Absent | Absent |
| Saved | Absent | Synthetic hostname |

At each boot the runner reads the two flash paths, queries `show zerotouch`, looks for the synthetic hostname in the running configuration and reads both flash paths again. The container ID stays fixed. A new Docker start time must be observed after each restart.

A private observer on `labmgmt0` samples at most eight DHCP client packets, starting before EOS initialization. The report counts IPv4 DHCP Discover messages in this sample. A missing or stopped observer gives a null count unless it reached its packet limit. The window ends at the status check. A zero count says nothing about other interfaces, protocols or later retries.

Review `captures/ztp-boot/boots.json` in the external cache. The historical `active_status` field only checks for the words `active` or `in progress`. Use the [captured CLI replies](../../../fixtures/captures/eos/ztp-boot/trial-2) for the reported mode. Keep the session log private. The wrapper removes the switch when it exits. The [offline conversion guide](../../../docs/eos-host.md) explains what the settings mean and how to replay the examples.
