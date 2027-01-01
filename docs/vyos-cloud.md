# VyOS cloud-init command payloads

`opennv_rosetta.vyos_cloud` reads the supported `vyos_config_commands` subset
from a cloud-config user-data payload. It treats the input as text and passes
the ordered commands through OpenNV's existing typed VyOS parser. It never
invokes cloud-init, a shell, or a VyOS device.

```python
from opennv_rosetta.vyos_cloud import parse, to_candidate

profile = parse("""#cloud-config
vyos_config_commands:
  - set system host-name 'vyos-lab'
  - set service ntp server '192.0.2.123'
""")
candidate = to_candidate(profile)
```

The first two lines must be `#cloud-config` and `vyos_config_commands:`.
Each command follows a two-space indent, a hyphen and a space. Values may
contain quoted CLI arguments. The parser accepts only a plain YAML scalar
starting with `set` or `delete`. It rejects duplicate blocks, other
keys including `write_files`, directives, aliases, tags, flow collections,
tabs, comments and multi-line scalars. Errors omit the supplied values.

The [fixtures](../fixtures/host/vyos/) cover a simple bootstrap, a dual-stack
interface and a time server replacement. The interface examples assume
`eth0` exists. The replacement assumes a configured time server at
`192.0.2.124` and adds its successor first. The parser checks command
paths and argument counts against the pinned VyOS model, then checks the
`set` statements against the typed profile. These tests do not exercise
a metadata service or prove that the guest will boot or commit.

`render()` preserves command order. `to_candidate()` accepts only lists of
`set` statements. A deletion depends on the starting configuration, so
the parser keeps it in the ordered list and rejects conversion to a final
YANG candidate.

The [VyOS 1.5 cloud-init guide](https://docs.vyos.io/en/1.5/automation/cloud-init.html)
documents automatic commit and save when these commands are supplied to a
guest. Treat the files as offline examples and review every change before
using a provisioning system.

## Which image can test first boot?

We verified the signature and SHA-256 of the lab’s generic VyOS rolling ISO
(`2026.12.24-0014`). The [package summary](../fixtures/captures/vyos/cloud/manifest.json)
records 791 entries in `live/filesystem.packages`. It lists no `cloud-init`
package. An ordinary configuration test on this image cannot confirm that
first boot will apply the provisioning file.

After [verifying the image](../lab/vyos/run-container.sh), reproduce the
summary with Python 3.11 or later and `bsdtar`. The helper checks the pinned
digest before reading the manifest.

```sh
python3 lab/vyos/cloud/manifest.py /path/to/image.iso
```

The [VyOS NoCloud guide](https://docs.vyos.io/en/1.5/automation/cloud-init.html#nocloud)
describes building an image with `cloud_init=true` and `cloud_init_ds=NoCloud`,
then attaching seed media. [VyOS also offers subscriber images](https://docs.vyos.io/en/1.5/installation/virtual/proxmox.html).
A live test still needs to read back the settings after first boot and again
after a restart without the seed attached.
