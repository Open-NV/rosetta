# EOS USB provisioning inputs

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

The [offline tests](../tests/opennv/test_eos_ztp_host.py) exercise text conversion and validation only. No scripts, certificates or enrollment secrets are bundled or fetched. Verify USB recognition, DHCP fallback, certificate verification failure, token handling, file selection and persistence on the exact switch and release in an isolated first-boot lab. A configuration readback from a running container cannot establish these outcomes.
