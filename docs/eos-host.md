# Arista EOS zero-touch provisioning

EOS can request a configuration on its first boot. A saved configuration, a flash setting and a USB provisioning file have different roles. Rosetta reads the flash setting and USB file offline. It never contacts a bootstrap server or changes a switch.

## Convert a flash setting

A factory cEOSarm-lab 4.35.8M image contained this line in `/mnt/flash/zerotouch-config`.

```text
DISABLE=True
```

To try it without a switch, use [the example file](../examples/eos-zerotouch-config.txt).

```sh
.venv/bin/rosetta parse-eos-ztp examples/eos-zerotouch-config.txt > provisioning.json
cat provisioning.json
.venv/bin/rosetta translate-eos-ztp provisioning.json
```

```json
{
  "opennv-eos-ztp:provisioning": {
    "flash": {
      "config": {
        "disable": true
      }
    }
  }
}
```

Translation recreates `DISABLE=True`. The [OpenNV YANG model](../opennv_rosetta/yang/opennv-eos-ztp.yang) represents exactly one file. The [true](../fixtures/host/eos/flash-ztp-disabled.json) and [false](../fixtures/host/eos/flash-ztp-false.json) settings preserve the explicit value. A missing file has no value. Rosetta rejects an empty flash file, duplicate assignments, shell commands and extra settings.

Use these dedicated commands for provisioning files. The regular `parse eos` command reads the running configuration. `show zerotouch` reports current status. `zerotouch cancel` can reboot the switch.

[Arista’s initial access guide](https://www.arista.com/en/um-eos/eos-initial-switch-access) describes startup when both files are absent. The [data transfer guide](https://www.arista.com/en/um-eos/eos-data-transfer) describes `DISABLE=True` and spells the flash filename without a hyphen. The virtual image used the hyphenated filename. Check the actual path and release before interpreting a file.

## Compare the file with a switch report

Save the output from `show zerotouch` without a prompt. Check an authorized copy locally, or try the [factory status captured in the lab](../fixtures/captures/eos/ztp-boot/trial-2/factory.txt).

```sh
.venv/bin/rosetta check-eos-ztp examples/eos-zerotouch-config.txt \
  --status fixtures/captures/eos/ztp-boot/trial-2/factory.txt
```

The check compares the explicit disable flag with the reported mode. It returns exit code 0 for a match, 1 for a difference and 2 for an unreadable or unrecognized file. It accepts the two-line mode and script timeout report from this cEOS release. A matching mode does not establish that the switch sent a DHCP request or downloaded a configuration.

## What the virtual switch did

We [booted one isolated cEOSarm-lab 4.35.8M switch four times](../lab/eos/ztp/README.md). The [first attempt](../fixtures/captures/eos/ztp-boot/trial-1/provenance.json) lost its temporary packet log. These [measurements](../fixtures/captures/eos/ztp-boot/trial-2/boots.json) come from a fresh switch with a working observer.

| Flash setting | Saved configuration | Reported mode | DHCP Discover messages seen on management |
|---|---|---|---:|
| Factory `DISABLE=True` | None | [Disabled](../fixtures/captures/eos/ztp-boot/trial-2/factory.txt) | 0 |
| Explicit `DISABLE=False` | None | [Enabled](../fixtures/captures/eos/ztp-boot/trial-2/false.txt) | 0 |
| No file | None | [Enabled](../fixtures/captures/eos/ztp-boot/trial-2/absent.txt) | 0 |
| No file | `hostname ROSETTA-ZTP-SAVED` | [Disabled](../fixtures/captures/eos/ztp-boot/trial-2/saved.txt) | 0 |

EOS loaded the saved hostname on the fourth boot. The runner used the standard cEOS startup option `SKIP_ZEROTOUCH_BARRIER_IN_SYSDBINIT=1`. We counted management port requests only through the first status check. There was no DHCP or provisioning server. These observations cannot establish behavior on physical hardware or prove that a device would retrieve a configuration.

An [Arista community discussion of an older cEOS build](https://arista.my.site.com/AristaCommunity/s/article/ztp-set-up-guide) suggests vEOS-lab for provisioning tests. A follow-up needs an isolated DHCP service with a known boot file, a verified download and a second boot using the saved configuration. Check failure and retry behavior with an unavailable file as well.

## USB provisioning

Use the same two commands with `ztpConfig.yaml` and its resulting JSON. The `usb` section contains the file references and overrides in place of `flash`.

[Arista’s EOS 4.37.1F recovery guide](https://www.arista.com/en/um-eos/eos-recovery-procedures) describes an optional provisioning file at `<USB-ROOT>/ztp/ztpConfig.yaml`. A supplied bootstrap location replaces DHCP option 67. Trust and enrollment references are relative to the USB drive’s `ztp/` directory. The [first-boot guide](https://www.arista.com/en/um-eos/eos-initial-switch-access) covers the startup conditions for network provisioning.

| Synthetic input | What the example checks |
|---|---|
| [Bootstrap and trust reference](../fixtures/host/eos/usb-ztp.json) | Supply an HTTPS location and a certificate filename without an enrollment token. |
| [Enrollment reference](../fixtures/host/eos/usb-ztp-enrollment.json) | Preserve both filenames as references alongside the bootstrap URL and version. |
| [No USB settings](../fixtures/host/eos/usb-ztp-dhcp.json) | Omit all fields. The empty YAML mapping represents the documented no-override case. Its acceptance at boot still needs verification. |

The [parser and renderer](../opennv_rosetta/eos_ztp_host.py) handle a bounded YAML subset. They accept one field per line with an optional double-quoted key, double-quoted scalar values and explicit version `"1.0"` when present. They support plain HTTPS file URLs and restrict local references to basenames. These restrictions describe Rosetta’s supported input. General YAML, credentials in URLs, query parameters, links to parent directories, blank documents, aliases and tags are outside this subset.

```python
from opennv_rosetta.eos_ztp_host import parse_usb_ztp, render_usb_ztp

profile = parse_usb_ztp(
    'bootstrapUrl: "https://ztp.example.invalid/lab/config.py"\n'
    'serverCaCertificate: "ca.crt"\n'
    'version: "1.0"\n'
)
canonical_text = render_usb_ztp(profile)
```

The [offline tests](../tests/opennv/test_eos_ztp_host.py) exercise USB text conversion and validation only. No scripts, certificates or enrollment secrets are bundled or fetched. Verify USB recognition, DHCP fallback, certificate verification failure, token handling, file selection and persistence on the exact switch and release in an isolated first-boot lab. A configuration readback from a running container cannot establish these outcomes.
