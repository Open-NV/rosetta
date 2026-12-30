# EOS NFS file-system target declarations

This model covers only the EOS `management file-systems` configuration profile with documented NFS targets for crash files, regular files, or flash files. It does not mount or unmount filesystems, create exports, test connectivity, or represent NFS service state.

## Supported declarations

The EOS 4.37.1F manual documents the command family `management file-systems nfs [crash: directory] [file: directory] [flash: directory]`. Its example enters `management file-systems` mode and configures `nfs crash:`. Because the example leaves the destination directory unstated, the typed model records it as an explicit unresolved directory reference and leaves the path unspecified.

```text
management file-systems
 nfs crash:
```

The model also accepts explicit absolute directory paths on the documented `crash:`, `file:`, and `flash:` targets. It rejects ambiguous relative paths, traversal components, duplicate target kinds, and commands outside this declaration subset.

## Typed shape

```json
{
  "profile": "eos",
  "nfs": {
    "crash": {"directory-reference": "unresolved"},
    "file": {"directory": "/exports/files"}
  }
}
```

The `directory-reference` marker is exactly `unresolved`. A resolved path is carried only when it appears explicitly in native configuration. Both forms require platform and target-specific validation before use. The model does not infer an NFS server, export, mount, or path semantics.

## Vendor reference

Arista EOS 4.37.1F User Manual, [Session Management Commands: management file-systems](https://www.arista.com/en/um-eos/eos-session-management-commands#management-file-systems). The manual identifies NFS and the `crash:`, `file:`, and `flash:` directory targets, and includes the incomplete `nfs crash:` example.

## What persisted on cEOSarm 4.35.8M

| Target tried under `management file-systems` | Result |
|---|---|
| `nfs crash: /exports/crash` | A diagnostic and no saved line in [two guests](eos-roles.md#what-the-guest-returned). |
| `nfs crash:` | The [short example from the manual](../fixtures/captures/eos/telemetry/observations.json) also produced a diagnostic. |
| `nfs file: /exports/files`, `nfs file:` and `nfs flash: /exports/flash` | Each produced a diagnostic and no saved target in the [target comparison](../fixtures/captures/eos/hierarchy/observations.json). |
| `nfs flash:` | Opened a new command level. Both reads included the [bare declaration](../fixtures/captures/eos/hierarchy/flash-short.cfg). |

A [second guest](../fixtures/captures/eos/repo-update/observations.json) retained the same flash declaration. The help output included `remote` and `options`. Neither was configured. The directory remains unresolved. No server, export, mount, file read or write was tested. Treat the explicit directory examples as documentation-based inputs on this release.
