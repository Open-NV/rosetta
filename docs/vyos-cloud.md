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
