# VyOS bridge MAC filter and sFlow readback

Run this command after the previous network OS has stopped.

```sh
bash lab/vyos/run.sh access
```

The runner boots the already verified rolling ISO in the existing single,
resource-limited container. It gives the live guest two virtio Ethernet ports
on separate isolated QEMU hubs with no host uplink or inter-hub link. The
candidate joins those ports to `br10`,
assigns the bridge `192.0.2.10/29`, installs two synthetic MAC-match rules in
the bridge forward filter, and configures sFlow on the two Ethernet ports with
the bridge as agent interface. The example collector is `192.0.2.11:6343`. No
collector process is present, and Docker networking remains disabled.

The capture checks a fresh commit and exact scoped `show configuration
commands` readback. It excludes unchanged boot interface hardware IDs and
stores only the candidate, sanitized readback, ISO provenance, and limited
status data in the private `.lab-cache/vyos-access/<run-id>/` directory. Raw
console output remains in the private external cache and is removed after a
successful sanitization.

This checks configuration acceptance and persistence in the running live
guest only. It does not send bridge traffic, prove MAC filtering, test sFlow
export, or establish collector reachability. The live image is not installed,
so settings do not persist across reboot.

Commands follow the [VyOS bridge firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html),
[bridge interface guide](https://docs.vyos.io/en/rolling/configuration/interfaces/bridge.html),
and [sFlow guide](https://docs.vyos.io/en/rolling/configuration/system/sflow.html).

[Live ISO result](../../../fixtures/captures/vyos/access/provenance.json)
and [filtered readback](../../../fixtures/captures/vyos/access/running-readback.set)
retain all 14 statements from the isolated guest. The initial sanitizer
rejected two bare Ethernet declarations. Replaying the same bounded
transcript after verifying those two exact declarations in the initial
and final output produced the saved capture. New, changed, missing or
duplicate declarations fail the capture tests.
