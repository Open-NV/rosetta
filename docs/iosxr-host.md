# IOS XR host-side ZTP initialization file

`opennv_rosetta.iosxr_ztp_host` parses the documented `ztp.ini` host-side file. This profile is separate from device-native CLI parsing and does not enable ZTP, copy files, contact a provisioning service, or invoke provisioning.

The NCS 540 IOS XR 25.1.x–25.4.x example covers the `[Startup]` and `[Fetcher Priority]` sections. This subset accepts explicit booleans and at least one of `USB`, `Mgmt4`, `Mgmt6`, `DPort4` or `DPort6`. Priority 0 is highest and 10 is lowest. The example deliberately puts management IPv4 first and USB last. The model preserves ties. Actual tie-breaking and absent fetcher behavior need a release-specific check.

```ini
[Startup]
start: True
retry_forever: False

[Fetcher Priority]
USB: 10
Mgmt4: 0
Mgmt6: 2
DPort4: 3
DPort6: 4
```

```python
from opennv_rosetta.iosxr_ztp_host import parse_ztp_ini, render_ztp_ini

ztp = parse_ztp_ini(text)
canonical_text = render_ztp_ini(ztp)
```

Rosetta rejects unknown or repeated fields, duplicate sections and out-of-range priorities. The file example is synthetic. Rendering canonicalizes spacing and omits comments. Keep the original for review.

Cisco describes an override copy under `/disk0:/ztp/` and warns against editing the packaged default. The separate `ztp enable` and `ztp disable` examples are EXEC operations. This offline tool performs no device or file operations. Check the exact release before relying on the disabled state across reimaging, particularly across 7.5.1.

## Source

- [Cisco NCS 540 IOS XR 25.x System Setup and Software Installation Guide, ZTP initialization file](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-setup/25xx/b-system-setup-cg-25xx-ncs540/configure-ztp.html)
